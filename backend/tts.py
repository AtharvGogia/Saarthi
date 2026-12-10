"""Read answers aloud with Google Cloud Text-to-Speech.

Used only when the visitor's browser has no voice for the language (desktop
browsers usually ship English voices only). Standard voices are free for the
first 4 million characters a month; TTS_DAILY_CHARS keeps usage well below that.
"""
import base64
import json
import os
import threading
from collections import OrderedDict
from datetime import date

API_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
MAX_TTS_CHARS = int(os.getenv("MAX_TTS_CHARS", "1500"))  # Google accepts at most 5000 bytes per call
MAX_TTS_BYTES = int(os.getenv("MAX_TTS_BYTES", "4800"))  # UTF-8 byte ceiling, just under Google's 5000-byte limit
TTS_DAILY_CHARS = int(os.getenv("TTS_DAILY_CHARS", "100000"))  # ~3M a month, under the free 4M
TTS_PER_IP_DAILY_CHARS = int(os.getenv("TTS_PER_IP_DAILY_CHARS", "15000"))
USAGE_OBJECT = "state/tts-usage.json"
CACHE_SIZE = 64

LANGUAGE_CODES = {
    "English": "en-IN", "Hindi": "hi-IN", "Bengali": "bn-IN", "Telugu": "te-IN",
    "Marathi": "mr-IN", "Tamil": "ta-IN", "Gujarati": "gu-IN", "Kannada": "kn-IN",
    "Malayalam": "ml-IN", "Punjabi": "pa-IN",
}


class TTSUnavailable(Exception):
    """Synthesis is switched off, over its daily budget, or failed upstream."""


_lock = threading.Lock()
_auth_lock = threading.Lock()
_usage_io_lock = threading.Lock()
_cache: "OrderedDict[tuple[str, str], bytes]" = OrderedDict()
_day, _chars_today = date.today(), 0
_ip_chars_today: dict[str, int] = {}
_usage_loaded_day: date | None = None
_credentials = None
_gcs_warned = False
_gcs_client = None
_gcs_client_key = None


def normalize_text(text: str) -> str:
    """Strip zero-width space / BOM and collapse whitespace.
    Keeps U+200C (ZWNJ) and U+200D (ZWJ), which are meaningful in Indic scripts."""
    return " ".join((text or "").replace("\u200b", "").replace("\ufeff", "").split())


def _warn_gcs_once(reason: str) -> None:
    global _gcs_warned
    if not _gcs_warned:
        _gcs_warned = True
        print(f"TTS usage persistence unavailable (using memory only): {reason}")


def _get_usage_blob():
    global _gcs_client, _gcs_client_key
    bucket_name = os.getenv("DATA_BUCKET", "").strip()
    if not bucket_name:
        return None
    project = os.getenv("GCP_PROJECT", "").strip() or None
    key = (bucket_name, project)
    if _gcs_client is None or _gcs_client_key != key:
        from google.cloud import storage

        _gcs_client = storage.Client(project=project)
        _gcs_client_key = key
    return _gcs_client.bucket(bucket_name).blob(USAGE_OBJECT)


def _load_usage_from_gcs(today: date) -> int | None:
    try:
        blob = _get_usage_blob()
        if blob is None:
            _warn_gcs_once("DATA_BUCKET not set")
            return None
        if not blob.exists():
            return 0
        data = json.loads(blob.download_as_text())
        if isinstance(data, dict) and data.get("day") == today.isoformat() and isinstance(data.get("chars"), int):
            return max(0, data["chars"])
        return 0
    except Exception as e:
        _warn_gcs_once(str(e))
        return None


def _save_usage_to_gcs(day: date, chars: int) -> None:
    try:
        blob = _get_usage_blob()
        if blob is None:
            _warn_gcs_once("DATA_BUCKET not set")
            return
        payload = json.dumps({"day": day.isoformat(), "chars": chars})
        blob.upload_from_string(payload, content_type="application/json")
    except Exception as e:
        _warn_gcs_once(str(e))


def _ensure_usage_loaded(today: date) -> None:
    global _day, _chars_today, _usage_loaded_day
    with _lock:
        if _usage_loaded_day == today and _day == today:
            return
    with _usage_io_lock:
        with _lock:
            if _usage_loaded_day == today and _day == today:
                return
            if _day != today:
                _day, _chars_today = today, 0
                _ip_chars_today.clear()
        loaded = _load_usage_from_gcs(today)
        with _lock:
            if _day != today:
                _day, _chars_today = today, 0
                _ip_chars_today.clear()
            if loaded is not None:
                _chars_today = max(_chars_today, loaded)
            _usage_loaded_day = today


def _persist_usage() -> None:
    with _usage_io_lock:
        with _lock:
            day, chars = _day, _chars_today
        _save_usage_to_gcs(day, chars)


def _reserve_budget(chars: int, client_ip: str | None = None) -> tuple[bool, date]:
    global _day, _chars_today
    today = date.today()
    _ensure_usage_loaded(today)
    with _lock:
        if today != _day:
            _day, _chars_today = today, 0
            _ip_chars_today.clear()
        if _chars_today + chars > TTS_DAILY_CHARS:
            return False, today
        if client_ip is not None:
            if TTS_PER_IP_DAILY_CHARS <= 0:
                return False, today
            if _ip_chars_today.get(client_ip, 0) + chars > TTS_PER_IP_DAILY_CHARS:
                return False, today
        _chars_today += chars
        if client_ip is not None:
            if len(_ip_chars_today) > 50_000 and client_ip not in _ip_chars_today:
                _ip_chars_today.clear()
            _ip_chars_today[client_ip] = _ip_chars_today.get(client_ip, 0) + chars
        return True, today


def _refund_budget(chars: int, reserved_day: date, client_ip: str | None = None) -> None:
    global _chars_today
    with _lock:
        if _day != reserved_day:
            return
        _chars_today = max(0, _chars_today - chars)
        if client_ip is not None and client_ip in _ip_chars_today:
            _ip_chars_today[client_ip] = max(0, _ip_chars_today[client_ip] - chars)


def _auth_headers() -> dict[str, str]:
    global _credentials
    from google.oauth2.credentials import Credentials as UserCredentials

    with _auth_lock:
        if _credentials is None:
            import google.auth

            creds, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            # Quota project is only for user (gcloud ADC) credentials; on Cloud Run the
            # service account does not have serviceUsageConsumer and x-goog-user-project -> 403.
            if isinstance(creds, UserCredentials) and project and not getattr(creds, "quota_project_id", None):
                creds = creds.with_quota_project(project)
            _credentials = creds
        if not _credentials.valid or not _credentials.token:
            from google.auth.transport.requests import Request

            _credentials.refresh(Request())
        headers = {"Authorization": f"Bearer {_credentials.token}"}
        if isinstance(_credentials, UserCredentials) and getattr(_credentials, "quota_project_id", None):
            headers["x-goog-user-project"] = _credentials.quota_project_id
        return headers


def _call_google(text: str, language_code: str) -> bytes:
    import requests

    body = {
        "input": {"text": text},
        "voice": {"languageCode": language_code, "name": f"{language_code}-Standard-A"},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": 0.95},
    }
    try:
        headers = _auth_headers()
        r = requests.post(API_URL, json=body, headers=headers, timeout=20)
    except Exception as e:  # no credentials locally, network trouble
        raise TTSUnavailable(str(e)) from e
    if r.status_code != 200:
        raise TTSUnavailable(f"HTTP {r.status_code}: {r.text[:200]}")
    try:
        audio_b64 = r.json()["audioContent"]
        if not isinstance(audio_b64, str) or not audio_b64.strip():
            raise ValueError("missing audioContent")
        audio = base64.b64decode("".join(audio_b64.split()), validate=True)
        if not audio:
            raise ValueError("empty audio")
        return audio
    except Exception as e:
        raise TTSUnavailable(f"invalid upstream response: {e}") from e


def synthesize(text: str, language: str, client_ip: str | None = None) -> bytes:
    """MP3 audio for `text` (already length-checked) in a supported language."""
    if TTS_DAILY_CHARS <= 0:
        raise TTSUnavailable("disabled")
    code = LANGUAGE_CODES.get(language, "en-IN")
    key = (code, text)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    ok, reserved_day = _reserve_budget(len(text), client_ip=client_ip)
    if not ok:
        raise TTSUnavailable("daily budget used")
    try:
        audio = _call_google(text, code)
    except Exception:
        _refund_budget(len(text), reserved_day, client_ip=client_ip)
        raise
    with _lock:
        _cache[key] = audio
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    _persist_usage()
    return audio
