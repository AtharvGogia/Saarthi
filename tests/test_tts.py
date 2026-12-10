from datetime import date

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


def test_per_ip_rate_limit(client, calls):
    codes = [client.post("/tts", json={"text": f"t{i}"}).status_code for i in range(security.TTS_PER_MINUTE + 1)]
    assert codes[:-1] == [200] * security.TTS_PER_MINUTE
    assert codes[-1] == 429
