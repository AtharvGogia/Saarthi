"""Read answers aloud with Google Cloud Text-to-Speech.

Used only when the visitor's browser has no voice for the language (desktop
browsers usually ship English voices only). Standard voices are free for the
first 4 million characters a month; TTS_DAILY_CHARS keeps usage well below that.
"""
import base64
import os
import threading
from collections import OrderedDict
from datetime import date

API_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
MAX_TTS_CHARS = int(os.getenv("MAX_TTS_CHARS", "1500"))  # Google accepts at most 5000 bytes per call
TTS_DAILY_CHARS = int(os.getenv("TTS_DAILY_CHARS", "100000"))  # ~3M a month, under the free 4M
CACHE_SIZE = 64

LANGUAGE_CODES = {
    "English": "en-IN", "Hindi": "hi-IN", "Bengali": "bn-IN", "Telugu": "te-IN",
    "Marathi": "mr-IN", "Tamil": "ta-IN", "Gujarati": "gu-IN", "Kannada": "kn-IN",
    "Malayalam": "ml-IN", "Punjabi": "pa-IN",
}


class TTSUnavailable(Exception):
    """Synthesis is switched off, over its daily budget, or failed upstream."""


_lock = threading.Lock()
_cache: "OrderedDict[tuple[str, str], bytes]" = OrderedDict()
_day, _chars_today = date.today(), 0
_session = None


def _take_budget(chars: int) -> bool:
    global _day, _chars_today
    with _lock:
        today = date.today()
        if today != _day:
            _day, _chars_today = today, 0
        if _chars_today + chars > TTS_DAILY_CHARS:
            return False
        _chars_today += chars
        return True


def _authorized_session():
    global _session
    if _session is None:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        credentials, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        if hasattr(credentials, "with_quota_project") and project:
            credentials = credentials.with_quota_project(project)
        _session = AuthorizedSession(credentials)
    return _session


def _call_google(text: str, language_code: str) -> bytes:
    body = {
        "input": {"text": text},
        "voice": {"languageCode": language_code, "name": f"{language_code}-Standard-A"},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": 0.95},
    }
    try:
        r = _authorized_session().post(API_URL, json=body, timeout=20)
    except Exception as e:  # no credentials locally, network trouble
        raise TTSUnavailable(str(e)) from e
    if r.status_code != 200:
        raise TTSUnavailable(f"HTTP {r.status_code}: {r.text[:200]}")
    return base64.b64decode(r.json()["audioContent"])


def synthesize(text: str, language: str) -> bytes:
    """MP3 audio for `text` (already length-checked) in a supported language."""
    if TTS_DAILY_CHARS <= 0:
        raise TTSUnavailable("disabled")
    code = LANGUAGE_CODES.get(language, "en-IN")
    key = (code, text)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    if not _take_budget(len(text)):
        raise TTSUnavailable("daily budget used")
    audio = _call_google(text, code)
    with _lock:
        _cache[key] = audio
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return audio
