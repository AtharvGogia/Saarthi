"""Offline test setup: no API keys, no network, no model calls, no search index."""
import os
import socket
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

# Pinned before any backend import. load_dotenv() never overrides variables that
# already exist, so the real keys and limits in backend/.env stay out of the tests.
os.environ.update({
    "LLM_API_KEY": "test-dummy-key",
    "NVIDIA_API_KEY": "",
    "ANSWER_LLM_MODEL": "",
    "ANSWER_LLM_API_KEY": "",
    "OPENROUTER_API_KEY": "",
    "EMBED_API_KEY": "",
    "EMBED_PROVIDER": "openrouter",
    "ALLOWED_ORIGINS": "*",
    "PROXY_MODE": "none",
    "MAX_MESSAGE_CHARS": "1000",
    "MAX_BODY_BYTES": "32000",
    "CHAT_PER_MINUTE": "8",
    "CHAT_PER_HOUR": "60",
    "RECOMMEND_PER_MINUTE": "30",
    "DAILY_CHAT_LIMIT": "3000",
    "MAX_CONCURRENT_CHATS": "8",
    "MAX_CONCURRENT_TTS": "3",
    "DATA_BUCKET": "",
})

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_real_connect = socket.socket.connect


def _offline_connect(sock, address):
    # asyncio on Windows connects to itself over loopback; everything else is refused.
    if isinstance(address, tuple) and address[0] not in _LOOPBACK:
        raise RuntimeError(f"Tests must not use the network (tried {address[0]}).")
    return _real_connect(sock, address)


socket.socket.connect = _offline_connect


def _fake_rag_module() -> types.ModuleType:
    module = types.ModuleType("rag_engine")
    engine = MagicMock(name="rag_engine")
    engine.vector_db = None
    engine.records = {}
    module.rag_engine = engine
    # main.py may start importing other names from rag_engine.
    module.__getattr__ = lambda name: MagicMock(name=f"rag_engine.{name}")
    return module


@pytest.fixture(scope="session")
def main_module():
    """backend/main.py imported with a fake rag_engine (the real one builds model clients)."""
    saved = {name: sys.modules.pop(name, None) for name in ("rag_engine", "main")}
    sys.modules["rag_engine"] = _fake_rag_module()
    try:
        import main
    finally:
        for name, module in saved.items():
            if module is not None:
                sys.modules[name] = module
            elif name == "rag_engine":
                sys.modules.pop(name, None)  # so test_rag_engine.py gets the real one
    return main
