"""
Language model client.

Saarthi talks to any OpenAI-compatible chat endpoint, configured by environment
variables (see backend/.env.example):

    LLM_BASE_URL  NVIDIA NIM by default; also works with Ollama
                  (http://localhost:11434/v1), vLLM or a self-hosted NIM
    LLM_API_KEY   API key (NVIDIA_API_KEY is accepted as a fallback)
    LLM_MODEL     model id, e.g. nvidia/nemotron-3.5-bolt-e4b
"""
from __future__ import annotations

import os
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from openai import OpenAI

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://integrate.api.nvidia.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "nvidia/nemotron-3.5-bolt-e4b")
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("NVIDIA_API_KEY")

# Optional separate model for chat answers (the step that must reason over
# eligibility rules). Unset = use the LLM_* model above for everything.
ANSWER_LLM_BASE_URL = os.getenv("ANSWER_LLM_BASE_URL", "https://openrouter.ai/api/v1")
ANSWER_LLM_MODEL = os.getenv("ANSWER_LLM_MODEL")
ANSWER_LLM_API_KEY = os.getenv("ANSWER_LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY")
# OpenRouter reasoning effort (minimal | low | medium | high); empty = provider default.
# "low" kept eligibility answers correct in testing while cutting latency ~25%.
ANSWER_LLM_REASONING_EFFORT = os.getenv("ANSWER_LLM_REASONING_EFFORT", "low")

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


@dataclass
class LLMReply:
    content: str


class ChatModel:
    """Minimal chat client: `make_llm().invoke(prompt).content`.

    Uses the openai package directly. langchain_openai pulls in transformers and
    torch at import time, which added ~25 s to every server start.
    """

    def __init__(self, temperature: float, max_tokens: int,
                 base_url: str = LLM_BASE_URL, api_key: str | None = LLM_API_KEY, model: str = LLM_MODEL,
                 reasoning_effort: str | None = None):
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=90, max_retries=2)
        self.model, self.temperature, self.max_tokens = model, temperature, max_tokens
        self.extra_body = {"reasoning": {"effort": reasoning_effort}} if reasoning_effort else None

    def invoke(self, prompt: str) -> LLMReply:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            extra_body=self.extra_body,
        )
        return LLMReply(response.choices[0].message.content or "")

    def stream(self, prompt: str) -> Iterator[str]:
        """Answer text as it is generated. Reasoning is never yielded."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            extra_body=self.extra_body,
            stream=True,
        )
        try:
            yield from strip_think_stream(_content_deltas(response))
        finally:
            response.close()  # also ends the upstream call if the caller stops early


def _content_deltas(chunks) -> Iterator[str]:
    # Reasoning arrives in separate delta fields, so reading `content` alone skips it.
    for chunk in chunks:
        if not chunk.choices:
            continue
        choice = chunk.choices[0]
        if choice.finish_reason == "error":
            raise RuntimeError("The model stream ended with an error.")
        if choice.delta and choice.delta.content:
            yield choice.delta.content


def _partial_tag(text: str, tag: str) -> int:
    """Length of the longest end of `text` that could be the start of `tag`."""
    for size in range(min(len(tag) - 1, len(text)), 0, -1):
        if tag.startswith(text[-size:].lower()):
            return size
    return 0


def strip_think_stream(deltas: Iterable[str]) -> Iterator[str]:
    """Streaming form of clean_output: drop <think>...</think>, even when the tags
    are split across deltas."""
    buffer, thinking = "", False
    for delta in deltas:
        buffer += delta
        while True:
            tag = "</think>" if thinking else "<think>"
            found = re.search(tag, buffer, re.IGNORECASE)
            if not found:
                break
            if not thinking and found.start():
                yield buffer[:found.start()]
            buffer, thinking = buffer[found.end():], not thinking
        keep = _partial_tag(buffer, tag)
        ready, buffer = buffer[:len(buffer) - keep], buffer[len(buffer) - keep:]
        if ready and not thinking:
            yield ready
    if buffer and not thinking:
        yield buffer


def make_answer_llm(max_tokens: int = 8000) -> ChatModel:
    """Model for chat answers. Reasoning models spend tokens thinking first, so the
    limit is generous; an answer that hits it comes back empty."""
    if ANSWER_LLM_MODEL:
        if not ANSWER_LLM_API_KEY:
            raise RuntimeError("ANSWER_LLM_MODEL is set but ANSWER_LLM_API_KEY / OPENROUTER_API_KEY is not.")
        return ChatModel(0.0, max_tokens, ANSWER_LLM_BASE_URL, ANSWER_LLM_API_KEY, ANSWER_LLM_MODEL,
                         ANSWER_LLM_REASONING_EFFORT or None)
    return make_llm(temperature=0.0, max_tokens=1024)


def make_llm(temperature: float = 0.0, max_tokens: int = 1024) -> ChatModel:
    if not LLM_API_KEY:
        raise RuntimeError(
            "LLM_API_KEY is not set. Put it in backend/.env "
            "(for a local Ollama server any placeholder value works)."
        )
    return ChatModel(temperature, max_tokens)


def clean_output(text: str) -> str:
    """Drop any <think>...</think> block a reasoning model may emit."""
    return _THINK_BLOCK.sub("", text or "").strip()
