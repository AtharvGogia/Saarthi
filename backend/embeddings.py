"""Embedding model used for document search.

EMBED_PROVIDER=openrouter (default) calls an OpenAI-compatible /embeddings API.
EMBED_PROVIDER=local runs a sentence-transformers model on this machine.

The index and the questions must be embedded by the same model, so the index
records which model built it and is rebuilt when that changes.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from langchain_core.embeddings import Embeddings

EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "openrouter").lower()
EMBED_MODEL = os.getenv("EMBED_MODEL", "google/gemini-embedding-2")
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
EMBED_API_KEY = os.getenv("EMBED_API_KEY") or os.getenv("OPENROUTER_API_KEY")

BATCH_SIZE = 64
PARALLEL_REQUESTS = 4


def _normalise(vectors) -> list[list[float]]:
    arr = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (arr / norms).tolist()


class ApiEmbeddings(Embeddings):
    """Embeddings from an OpenAI-compatible endpoint (OpenRouter by default)."""

    def __init__(self, model: str = EMBED_MODEL, base_url: str = EMBED_BASE_URL, api_key: str | None = EMBED_API_KEY):
        if not api_key:
            raise RuntimeError("Set OPENROUTER_API_KEY (or EMBED_API_KEY) to use API embeddings.")
        self.model, self.url, self.api_key = model, f"{base_url}/embeddings", api_key
        self.session = requests.Session()

    def _post(self, texts: list[str]) -> list[list[float]]:
        last_error = None
        for attempt in range(5):
            try:
                r = self.session.post(
                    self.url,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model, "input": texts},
                    timeout=60,
                )
                if r.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
                r.raise_for_status()
                data = sorted(r.json()["data"], key=lambda d: d["index"])
                return [d["embedding"] for d in data]
            except (requests.RequestException, KeyError, ValueError) as e:
                last_error = e
                time.sleep(2 ** attempt)
        raise RuntimeError(f"Embedding request failed: {last_error}")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        batches = [texts[i:i + BATCH_SIZE] for i in range(0, len(texts), BATCH_SIZE)]
        with ThreadPoolExecutor(PARALLEL_REQUESTS) as pool:
            results = list(pool.map(self._post, batches))
        return _normalise([v for batch in results for v in batch])

    def embed_query(self, text: str) -> list[float]:
        return _normalise(self._post([text]))[0]


class LocalEmbeddings(Embeddings):
    """sentence-transformers model on this machine (CPU or CUDA)."""

    def __init__(self, model: str = EMBED_MODEL):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, batch_size=32, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.model.encode([text], normalize_embeddings=True)[0].tolist()


def make_embeddings() -> Embeddings:
    if EMBED_PROVIDER == "local":
        return LocalEmbeddings()
    return ApiEmbeddings()


def model_slug() -> str:
    return f"{EMBED_PROVIDER}-{EMBED_MODEL}".replace("/", "_").replace(":", "_")
