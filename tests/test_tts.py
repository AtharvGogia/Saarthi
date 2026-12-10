import base64
import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import security
import tts


@pytest.fixture(autouse=True)
def fresh_state():
    def reset():
        security._tts_minute.events.clear()
        security._tts_hour.events.clear()
        tts._cache.clear()
        tts._day, tts._chars_today = date.today(), 0
        tts._ip_chars_today.clear()
        tts._usage_loaded_day = None
        tts._credentials = None
        tts._gcs_warned = False
        tts._gcs_client = None
        tts._gcs_client_key = None

    reset()
    yield
    reset()


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def fake_google(text, code):
        seen.append((text, code))
        return b"ID3-mp3"

    monkeypatch.setattr(tts, "_call_google", fake_google)
    return seen


@pytest.fixture
def client(main_module):
    return TestClient(main_module.app)


def test_returns_mp3_in_the_requested_language(client, calls):
    r = client.post("/tts", json={"text": "  नमस्ते   दुनिया ", "language": "hindi"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "audio/mpeg"
    assert r.content == b"ID3-mp3"
    assert calls == [("नमस्ते दुनिया", "hi-IN")]


def test_unknown_language_falls_back_to_english(client, calls):
    client.post("/tts", json={"text": "hello", "language": "Klingon"})
    assert calls == [("hello", "en-IN")]


def test_repeat_requests_are_served_from_cache(client, calls):
    for _ in range(3):
        assert client.post("/tts", json={"text": "hello", "language": "English"}).status_code == 200
    assert len(calls) == 1


def test_rejects_empty_and_too_long_text(client, calls):
    assert client.post("/tts", json={"text": "   "}).status_code == 400
    assert client.post("/tts", json={"text": "a" * (tts.MAX_TTS_CHARS + 1)}).status_code == 413
    assert calls == []


def test_rejects_utf8_over_byte_limit(client, calls):
    # 1300 4-byte emoji is 1300 chars (<= MAX_TTS_CHARS) but 5200 UTF-8 bytes (> MAX_TTS_BYTES).
    r = client.post("/tts", json={"text": "😀" * 1300})
    assert r.status_code == 413
    assert calls == []


def test_zero_width_stripping_shares_cache_and_keeps_indic_joiners(client, calls):
    r1 = client.post("/tts", json={"text": "hello\u200b world", "language": "English"})
    r2 = client.post("/tts", json={"text": "\ufeffhello   world\u200b", "language": "English"})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert calls == [("hello world", "en-IN")]

    # U+200C (ZWNJ) and U+200D (ZWJ) must NOT be stripped.
    indic = "नम\u200dस्ते\u200c"
    r3 = client.post("/tts", json={"text": indic, "language": "Hindi"})
    assert r3.status_code == 200
    assert calls[-1] == (indic, "hi-IN")


def test_daily_budget_turns_reading_off(client, calls, monkeypatch):
    monkeypatch.setattr(tts, "TTS_DAILY_CHARS", 10)
    assert client.post("/tts", json={"text": "12345"}).status_code == 200
    r = client.post("/tts", json={"text": "123456"})
    assert r.status_code == 503
    assert len(calls) == 1


def test_upstream_failure_is_a_503(client, monkeypatch):
    def broken(text, code):
        raise tts.TTSUnavailable("HTTP 403")

    monkeypatch.setattr(tts, "_call_google", broken)
    assert client.post("/tts", json={"text": "hello"}).status_code == 503


def test_budget_refunded_on_upstream_failure(client, monkeypatch):
    monkeypatch.setattr(tts, "TTS_DAILY_CHARS", 10)
    monkeypatch.setattr(tts, "TTS_PER_IP_DAILY_CHARS", 10)

    attempts = {"n": 0}

    def flaky(text, code):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise tts.TTSUnavailable("transient error")
        return b"ID3-ok"

    monkeypatch.setattr(tts, "_call_google", flaky)
    assert client.post("/tts", json={"text": "12345678"}).status_code == 503
    assert tts._chars_today == 0
    assert tts._ip_chars_today.get("testclient", 0) == 0

    r = client.post("/tts", json={"text": "12345678"})
    assert r.status_code == 200
    assert r.content == b"ID3-ok"
    assert tts._chars_today == 8


def test_per_ip_daily_cap(client, calls, monkeypatch):
    monkeypatch.setattr(tts, "TTS_DAILY_CHARS", 100)
    monkeypatch.setattr(tts, "TTS_PER_IP_DAILY_CHARS", 10)
    monkeypatch.setattr(security, "PROXY_MODE", "cloudflare")

    r1 = client.post("/tts", json={"text": "123456"}, headers={"cf-connecting-ip": "1.1.1.1"})
    r2 = client.post("/tts", json={"text": "78901"}, headers={"cf-connecting-ip": "1.1.1.1"})
    r3 = client.post("/tts", json={"text": "78901"}, headers={"cf-connecting-ip": "2.2.2.2"})

    assert r1.status_code == 200
    assert r2.status_code == 503
    assert r3.status_code == 200
    assert len(calls) == 2


def test_busy_503_when_semaphore_full(client, calls, monkeypatch):
    # Acquire all TTS slots so the next request sees the semaphore full.
    acquired = 0
    while security.acquire_tts_slot():
        acquired += 1
    try:
        r = client.post("/tts", json={"text": "hello"})
        assert r.status_code == 503
        assert r.json()["detail"] == security.BUSY_MESSAGE
        assert calls == []
    finally:
        for _ in range(acquired):
            security.release_tts_slot()


def test_service_account_credentials_skip_quota_project(monkeypatch):
    import google.auth
    import requests

    class FakeServiceAccountCreds:
        def __init__(self):
            self.valid = False
            self.token = None
            self.quota_project_id = None
            self.quota_called = False
            self.refreshes = 0

        def with_quota_project(self, project):
            self.quota_called = True
            raise AssertionError("with_quota_project must not be called for service-account credentials")

        def refresh(self, request):
            self.refreshes += 1
            self.valid = True
            self.token = "sa-token-123"

    fake_creds = FakeServiceAccountCreds()
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (fake_creds, "my-gcp-project"))

    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        return SimpleNamespace(
            status_code=200,
            text="ok",
            json=lambda: {"audioContent": base64.b64encode(b"ID3-audio").decode()},
        )

    monkeypatch.setattr(requests, "post", fake_post)

    audio = tts._call_google("hello", "en-IN")
    assert audio == b"ID3-audio"
    assert not fake_creds.quota_called
    assert fake_creds.refreshes == 1
    assert captured["headers"] == {"Authorization": "Bearer sa-token-123"}
    assert "x-goog-user-project" not in captured["headers"]


def test_malformed_upstream_response_is_tts_unavailable(monkeypatch):
    import requests

    monkeypatch.setattr(tts, "_auth_headers", lambda: {"Authorization": "Bearer tok"})

    # Missing audioContent key
    monkeypatch.setattr(
        requests, "post",
        lambda *a, **kw: SimpleNamespace(status_code=200, text="{}", json=lambda: {}),
    )
    with pytest.raises(tts.TTSUnavailable):
        tts._call_google("hello", "en-IN")

    # Invalid base64
    monkeypatch.setattr(
        requests, "post",
        lambda *a, **kw: SimpleNamespace(
            status_code=200, text="bad", json=lambda: {"audioContent": "!!!not-base64!!!"},
        ),
    )
    with pytest.raises(tts.TTSUnavailable):
        tts._call_google("hello", "en-IN")


def test_gcs_persistence_load_and_save(client, calls, monkeypatch):
    today = date.today().isoformat()

    class FakeBlob:
        def __init__(self, initial=None):
            self.data = initial
            self.reads = 0
            self.writes = 0

        def exists(self):
            return self.data is not None

        def download_as_text(self):
            self.reads += 1
            return self.data

        def upload_from_string(self, content, content_type=None):
            self.writes += 1
            self.data = content

    blob = FakeBlob(json.dumps({"day": today, "chars": 95}))
    monkeypatch.setattr(tts, "_get_usage_blob", lambda: blob)
    monkeypatch.setattr(tts, "TTS_DAILY_CHARS", 105)

    # First request loads 95 from GCS once, adds 5 -> 100, and saves 100.
    r1 = client.post("/tts", json={"text": "12345"})
    assert r1.status_code == 200
    assert blob.reads == 1
    assert blob.writes == 1
    assert json.loads(blob.data) == {"day": today, "chars": 100}

    # Second request does NOT re-read GCS, adds 5 -> 105, and saves 105.
    r2 = client.post("/tts", json={"text": "67890"})
    assert r2.status_code == 200
    assert blob.reads == 1
    assert blob.writes == 2
    assert json.loads(blob.data) == {"day": today, "chars": 105}

    # Third request exceeds 105 -> 503, no extra GCS write.
    r3 = client.post("/tts", json={"text": "a"})
    assert r3.status_code == 503
    assert blob.reads == 1
    assert blob.writes == 2

    # Stale day in GCS resets to 0 on fresh process load.
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    stale_blob = FakeBlob(json.dumps({"day": yesterday, "chars": 99999}))
    monkeypatch.setattr(tts, "_get_usage_blob", lambda: stale_blob)
    tts._chars_today = 0
    tts._usage_loaded_day = None
    tts._ip_chars_today.clear()
    tts._cache.clear()

    r4 = client.post("/tts", json={"text": "abc"})
    assert r4.status_code == 200
    assert stale_blob.reads == 1
    assert json.loads(stale_blob.data) == {"day": today, "chars": 3}


def test_per_ip_rate_limit(client, calls):
    codes = [client.post("/tts", json={"text": f"t{i}"}).status_code for i in range(security.TTS_PER_MINUTE + 1)]
    assert codes[:-1] == [200] * security.TTS_PER_MINUTE
    assert codes[-1] == 429
