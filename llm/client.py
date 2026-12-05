"""One chat-completion call for every compared model (Section 3a).

Groq, OpenRouter and Ollama all serve the OpenAI-compatible /chat/completions format, so a single HTTP
call covers them. Keys come from .env (GROQ_API_KEY, OPENROUTER_API_KEY) and are never logged or returned.

    reply = call_llm(messages, "gpt-oss-120b")   # {"text", "latency_s", "input_tokens", "output_tokens"}

Any failure (no key, network, HTTP error, empty reply) raises LLMError; llm/answer.py turns that into
"API connection error" plus a direct reading of the retrieved rows.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Dict, List

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

PROVIDERS = {
    "groq": {"url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY"},
    "openrouter": {"url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY"},
    "ollama": {"url": os.getenv("OLLAMA_URL", "http://localhost:11434/v1"), "key_env": None},
}

# The compared models: two families, three sizes, hosted and local. "extra" is sent with the request.
MODELS: Dict[str, dict] = {
    "gpt-oss-120b": {"provider": "groq", "id": "openai/gpt-oss-120b", "extra": {"reasoning_effort": "low"}},
    "gpt-oss-20b": {"provider": "groq", "id": "openai/gpt-oss-20b", "extra": {"reasoning_effort": "low"}},
    "qwen3.8-27b": {"provider": "groq", "id": "qwen/qwen3.8-27b", "extra": {"reasoning_effort": "none"}},
    "qwen2.5-3b-local": {"provider": "ollama", "id": "qwen2.5:3b", "extra": {}},
}
DEFAULT_MODELS = ["gpt-oss-120b", "qwen3.8-27b"]   # the two columns of the chat view

TEMPERATURE = 0.0
MAX_TOKENS = 1500          # reasoning models spend part of this before the answer
TIMEOUT_S = 90.0
MAX_RETRY_WAIT_S = 30.0    # longest wait on a rate limit (HTTP 429) before giving up


class LLMError(RuntimeError):
    """A failed model call. The message is for logs and debugging; the UI only says "API connection error"."""


def call_llm(messages: List[dict], model: str, retries: int = 1) -> dict:
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}; choose from {list(MODELS)}")
    spec = MODELS[model]
    provider = PROVIDERS[spec["provider"]]
    headers = {}
    if provider["key_env"]:
        key = os.getenv(provider["key_env"])
        if not key:
            raise LLMError(f"{provider['key_env']} is not set in .env")
        headers["Authorization"] = f"Bearer {key}"
    body = {"model": spec["id"], "messages": messages, "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS, **spec["extra"]}

    started = time.perf_counter()
    try:
        for attempt in range(retries + 1):
            response = httpx.post(f"{provider['url']}/chat/completions", headers=headers, json=body, timeout=TIMEOUT_S)
            wait = float(response.headers.get("retry-after") or 5)
            if response.status_code != 429 or attempt == retries or wait > MAX_RETRY_WAIT_S:
                break
            time.sleep(wait)
            started = time.perf_counter()          # latency is the successful call, not the rate-limit wait
        if response.status_code != 200:
            raise LLMError(f"HTTP {response.status_code}: {response.text[:300]}")
        data = response.json()
        text = data["choices"][0]["message"].get("content") or ""
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
        raise LLMError(f"{type(error).__name__}: {error}") from error
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    if not text:
        raise LLMError("the model returned an empty answer")
    usage = data.get("usage") or {}
    return {"text": text, "latency_s": round(time.perf_counter() - started, 3),
            "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens")}
