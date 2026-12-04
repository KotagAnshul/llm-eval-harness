"""Real-model backends: Anthropic, OpenAI and OpenAI-compatible local servers.

Design choices:

* **Keys come from environment variables only** (``ANTHROPIC_API_KEY``,
  ``OPENAI_API_KEY``). Nothing is read from files and nothing is written to
  results except the model name. A missing key raises :class:`MissingAPIKey`
  with a clear message instead of failing halfway through a run.
* **No SDK dependency.** Calls use the public HTTP APIs through the standard
  library, so the harness stays dependency-free. The HTTP call is an
  injectable ``transport`` function, which lets the tests exercise request
  building, response parsing and retries with no network.
* **Retries with exponential backoff** on rate limits (429), overload/server
  errors (5xx) and network errors. Client errors such as a bad key (401) fail
  immediately, because retrying them only wastes time.
* **Latency is measured** wall-clock around the whole call, retries included,
  because that is what a customer waits for. Token counts come from the API's
  own usage report.
* **Temperature 0** by default, to keep runs as repeatable as the provider
  allows (real models are still not perfectly deterministic, which is one
  more reason results carry confidence intervals).
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Callable

from .models import Completion

#: transport(url, headers, payload, timeout_s) -> parsed JSON response.
#: Raises :class:`HTTPError` for non-2xx responses.
Transport = Callable[[str, dict, dict, float], dict]

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


class MissingAPIKey(RuntimeError):
    pass


class HTTPError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body


def urllib_transport(url: str, headers: dict, payload: dict, timeout_s: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise HTTPError(e.code, e.read().decode(errors="replace")) from None


def _require_env(var: str, backend: str) -> str:
    value = os.environ.get(var, "").strip()
    if not value:
        raise MissingAPIKey(f"the {backend} backend needs the {var} environment variable; "
                            f"set it, or run with --backend mock")
    return value


class _HTTPBackend:
    name = "http"
    model = ""

    def __init__(self, transport: Transport | None = None, max_retries: int = 4,
                 backoff_s: float = 1.0, timeout_s: float = 60.0,
                 sleep: Callable[[float], None] = time.sleep):
        self.transport = transport or urllib_transport
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self.timeout_s = timeout_s
        self.sleep = sleep
        self.retries_used = 0

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        for attempt in range(self.max_retries + 1):
            try:
                return self.transport(url, headers, payload, self.timeout_s)
            except HTTPError as e:
                if e.status not in RETRYABLE_STATUS or attempt == self.max_retries:
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == self.max_retries:
                    raise
            self.retries_used += 1
            self.sleep(self.backoff_s * 2 ** attempt)
        raise AssertionError("unreachable")

    def _timed(self, url: str, headers: dict, payload: dict) -> tuple[dict, float]:
        start = time.perf_counter()
        data = self._post(url, headers, payload)
        return data, round(time.perf_counter() - start, 4)


class AnthropicBackend(_HTTPBackend):
    """Claude via the Anthropic Messages API (``ANTHROPIC_API_KEY``)."""

    name = "anthropic"
    URL = "https://api.anthropic.com/v1/messages"
    DEFAULT_MODEL = "claude-haiku-4-5"

    def __init__(self, model: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.model = model or os.environ.get("EVAL_ANTHROPIC_MODEL") or self.DEFAULT_MODEL
        self._key = _require_env("ANTHROPIC_API_KEY", self.name)

    def complete(self, system: str, user: str, *, max_tokens: int = 400,
                 temperature: float = 0.0) -> Completion:
        payload = {"model": self.model, "max_tokens": max_tokens, "temperature": temperature,
                   "system": system, "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": self._key, "anthropic-version": "2023-06-01"}
        data, latency = self._timed(self.URL, headers, payload)
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage", {})
        return Completion(text=text, latency_s=latency,
                          input_tokens=int(usage.get("input_tokens", 0)),
                          output_tokens=int(usage.get("output_tokens", 0)),
                          backend=self.name, model=self.model)


class OpenAICompatibleBackend(_HTTPBackend):
    """Any server speaking the OpenAI Chat Completions API.

    ``openai``: api.openai.com with ``OPENAI_API_KEY``.
    ``local``:  a local server such as Ollama or llama.cpp at
    ``LOCAL_LLM_BASE_URL`` (default ``http://localhost:11434/v1``, Ollama's
    address); no key needed, ``LOCAL_LLM_MODEL`` picks the model.
    """

    def __init__(self, name: str, base_url: str, model: str, api_key: str | None, **kwargs):
        super().__init__(**kwargs)
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._key = api_key

    def complete(self, system: str, user: str, *, max_tokens: int = 400,
                 temperature: float = 0.0) -> Completion:
        payload = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": user}]}
        headers = {"authorization": f"Bearer {self._key}"} if self._key else {}
        data, latency = self._timed(f"{self.base_url}/chat/completions", headers, payload)
        choices = data.get("choices") or [{}]
        text = (choices[0].get("message") or {}).get("content") or ""
        usage = data.get("usage") or {}
        return Completion(text=text, latency_s=latency,
                          input_tokens=int(usage.get("prompt_tokens", 0)),
                          output_tokens=int(usage.get("completion_tokens", 0)),
                          backend=self.name, model=self.model)


def openai_backend(model: str | None = None, **kwargs) -> OpenAICompatibleBackend:
    key = _require_env("OPENAI_API_KEY", "openai")
    return OpenAICompatibleBackend(
        "openai", os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        model or os.environ.get("EVAL_OPENAI_MODEL") or "gpt-4o-mini", key, **kwargs)


def local_backend(model: str | None = None, **kwargs) -> OpenAICompatibleBackend:
    return OpenAICompatibleBackend(
        "local", os.environ.get("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1"),
        model or os.environ.get("LOCAL_LLM_MODEL") or "llama3.2", None, **kwargs)


# --- cost -------------------------------------------------------------------

#: USD per million (input, output) tokens. Provider prices change: verify
#: against the provider's pricing page before quoting a cost, or override
#: with EVAL_PRICE_PER_MTOK="<input>,<output>". Unknown models report no cost
#: rather than a guess.
PRICES_PER_MTOK = {
    "gpt-4o-mini": (0.15, 0.60),
    "claude-haiku-4-5": (1.00, 5.00),
    "mock-keyword-v1": (0.0, 0.0),
}


def price_for(model: str) -> tuple[float, float] | None:
    override = os.environ.get("EVAL_PRICE_PER_MTOK", "").strip()
    if override:
        inp, out = (float(x) for x in override.split(","))
        return (inp, out)
    return PRICES_PER_MTOK.get(model)


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    price = price_for(model)
    if price is None:
        return None
    return round((input_tokens * price[0] + output_tokens * price[1]) / 1_000_000, 6)
