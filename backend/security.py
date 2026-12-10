"""Abuse protection for the public API.

Chat calls paid models, so every chat request goes through `chat_guard`:
- per-client rate limits (sliding windows, per minute and per hour),
- a global daily cap on chat answers (a hard ceiling on model spend),
- a cap on concurrent model calls (protects upstream rate limits).
Messages are length-capped and oversized request bodies are rejected.

State is in memory, so limits apply per server instance. Set PROXY_MODE so the real
client IP is used: "cloudrun" (Google's front end appends the client IP to
X-Forwarded-For; earlier entries are client-supplied and ignored), "cloudflare"
(CF-Connecting-IP; only when the origin can be reached through Cloudflare alone),
"proxy" (the frontend's Cloudflare proxy: X-Client-IP, trusted only when
X-Proxy-Secret matches PROXY_SECRET), or "none" (the socket address; the default).
With PROXY_SECRET set, requests without the matching secret are refused, so the
backend can only be used through the proxy.
Also set a monthly spend limit on the OpenRouter key itself (openrouter.ai, Keys).
"""
from __future__ import annotations

import hmac
import os
import threading
import time
from collections import defaultdict, deque
from datetime import date

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


MAX_MESSAGE_CHARS = _int("MAX_MESSAGE_CHARS", 1000)
MAX_BODY_BYTES = _int("MAX_BODY_BYTES", 32_000)
CHAT_PER_MINUTE = _int("CHAT_PER_MINUTE", 8)
CHAT_PER_HOUR = _int("CHAT_PER_HOUR", 60)
RECOMMEND_PER_MINUTE = _int("RECOMMEND_PER_MINUTE", 30)
TTS_PER_MINUTE = _int("TTS_PER_MINUTE", 12)
TTS_PER_HOUR = _int("TTS_PER_HOUR", 120)
DAILY_CHAT_LIMIT = _int("DAILY_CHAT_LIMIT", 3000)
MAX_CONCURRENT_CHATS = _int("MAX_CONCURRENT_CHATS", 8)
MAX_CONCURRENT_TTS = _int("MAX_CONCURRENT_TTS", 3)
PROXY_MODE = os.getenv("PROXY_MODE") or ("cloudflare" if os.getenv("TRUST_PROXY_HEADERS") == "1" else "none")
# Entries Google's infrastructure adds after the client IP (counted from the right).
PROXY_TRAILING_HOPS = _int("PROXY_TRAILING_HOPS", 0)
LOG_CLIENT_IP = os.getenv("LOG_CLIENT_IP") == "1"  # temporary diagnostics when setting up a proxy
PROXY_SECRET = os.getenv("PROXY_SECRET", "")
OPEN_PATHS = {"/", "/health"}  # reachable without the proxy secret (health checks)

BUSY_MESSAGE = "Saarthi is very busy right now. Please try again in a little while."
SLOW_DOWN_MESSAGE = "You are sending messages too quickly. Please wait a minute and try again."


def client_ip(request: Request) -> str:
    ip = None
    if PROXY_MODE == "cloudrun":
        hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
        if len(hops) > PROXY_TRAILING_HOPS:
            ip = hops[-1 - PROXY_TRAILING_HOPS]
    elif PROXY_MODE == "proxy":
        if has_proxy_secret(request):
            ip = (request.headers.get("x-client-ip") or "").strip() or None
    elif PROXY_MODE == "cloudflare":
        ip = (request.headers.get("cf-connecting-ip") or "").strip() or None
    ip = ip or (request.client.host if request.client else "unknown")
    if LOG_CLIENT_IP:
        print(f"client_ip={ip} xff={request.headers.get('x-forwarded-for')!r} peer={request.client.host if request.client else None}")
    return ip


def has_proxy_secret(request: Request) -> bool:
    return bool(PROXY_SECRET) and hmac.compare_digest(
        request.headers.get("x-proxy-secret", "").encode(), PROXY_SECRET.encode())


class SlidingWindowLimiter:
    """At most `limit` events per `window` seconds for each key."""

    def __init__(self, limit: int, window: float, max_keys: int = 50_000):
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self.events: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            if len(self.events) > self.max_keys:  # drop idle clients so memory stays bounded
                for k in [k for k, q in self.events.items() if not q or now - q[-1] > self.window]:
                    del self.events[k]
            q = self.events[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


class DailyCounter:
    def __init__(self, limit: int):
        self.limit, self.day, self.count = limit, date.today(), 0
        self.lock = threading.Lock()

    def take(self) -> bool:
        with self.lock:
            today = date.today()
            if today != self.day:
                self.day, self.count = today, 0
            if self.count >= self.limit:
                return False
            self.count += 1
            return True


_chat_minute = SlidingWindowLimiter(CHAT_PER_MINUTE, 60)
_chat_hour = SlidingWindowLimiter(CHAT_PER_HOUR, 3600)
_recommend_minute = SlidingWindowLimiter(RECOMMEND_PER_MINUTE, 60)
_daily_chats = DailyCounter(DAILY_CHAT_LIMIT)
_tts_minute = SlidingWindowLimiter(TTS_PER_MINUTE, 60)
_tts_hour = SlidingWindowLimiter(TTS_PER_HOUR, 3600)
chat_slots = threading.BoundedSemaphore(MAX_CONCURRENT_CHATS)
tts_slots = threading.BoundedSemaphore(MAX_CONCURRENT_TTS)


async def chat_guard(request: Request) -> None:
    """FastAPI dependency for every endpoint that calls a language model."""
    ip = client_ip(request)
    if not (_chat_minute.allow(ip) and _chat_hour.allow(ip)):
        raise HTTPException(status_code=429, detail=SLOW_DOWN_MESSAGE)
    if not _daily_chats.take():
        raise HTTPException(status_code=503, detail=BUSY_MESSAGE)


async def recommend_guard(request: Request) -> None:
    if not _recommend_minute.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail=SLOW_DOWN_MESSAGE)


async def tts_guard(request: Request) -> None:
    ip = client_ip(request)
    if not (_tts_minute.allow(ip) and _tts_hour.allow(ip)):
        raise HTTPException(status_code=429, detail=SLOW_DOWN_MESSAGE)


def check_message(message: str) -> str:
    """Trim and validate a chat message; raises 400 for empty or overlong input."""
    message = (message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Please type a question.")
    if len(message) > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=400, detail=f"Please keep your question under {MAX_MESSAGE_CHARS} characters.")
    return message


def acquire_chat_slot() -> bool:
    """Non-blocking: False when MAX_CONCURRENT_CHATS answers are already running."""
    return chat_slots.acquire(blocking=False)


def release_chat_slot() -> None:
    chat_slots.release()


def acquire_tts_slot() -> bool:
    """Non-blocking: False when MAX_CONCURRENT_TTS syntheses are already running."""
    return tts_slots.acquire(blocking=False)


def release_tts_slot() -> None:
    tts_slots.release()


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Refuse requests that bypass the proxy (when PROXY_SECRET is set), write requests
    without a Content-Length, and bodies larger than MAX_BODY_BYTES."""

    async def dispatch(self, request: Request, call_next):
        if PROXY_SECRET and request.method != "OPTIONS" and request.url.path not in OPEN_PATHS                 and not has_proxy_secret(request):
            return JSONResponse({"detail": "Forbidden."}, status_code=403)
        length = request.headers.get("content-length")
        if request.method in ("POST", "PUT", "PATCH"):
            # Bodies without a declared length (chunked uploads) could bypass the limit.
            if not (length and length.isdigit()):
                return JSONResponse({"detail": "Content-Length required."}, status_code=411)
            if int(length) > MAX_BODY_BYTES:
                return JSONResponse({"detail": "Request too large."}, status_code=413)
        return await call_next(request)


SUPPORTED_LANGUAGES = (
    "English", "Hindi", "Bengali", "Telugu", "Marathi", "Tamil",
    "Gujarati", "Kannada", "Malayalam", "Punjabi",
)


def check_language(language: str) -> str:
    """The language name is placed into prompts, so only known values are accepted."""
    match = next((l for l in SUPPORTED_LANGUAGES if l.lower() == (language or "").strip().lower()), None)
    return match or "English"


def clean_session_id(session_id: str) -> str:
    return "".join(ch for ch in (session_id or "")[:64] if ch.isalnum() or ch in "-_") or "anonymous"
