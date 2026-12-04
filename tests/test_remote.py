"""Real-model backends, tested offline with a fake HTTP transport.

The last test makes one real API call, and only runs when a key is set.
"""

import os
import urllib.error

import pytest

from evalharness.models import ModelBackend, get_backend
from evalharness.remote import (AnthropicBackend, HTTPError, MissingAPIKey, cost_usd,
                                local_backend, openai_backend)


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers, payload, timeout_s):
        self.calls.append({"url": url, "headers": headers, "payload": payload})
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


ANTHROPIC_OK = {"content": [{"type": "text", "text": "Pro costs $8."}],
                "usage": {"input_tokens": 120, "output_tokens": 9}}
OPENAI_OK = {"choices": [{"message": {"role": "assistant", "content": "Pro costs $8."}}],
             "usage": {"prompt_tokens": 110, "completion_tokens": 7}}


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-a")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-o")
    monkeypatch.delenv("EVAL_PRICE_PER_MTOK", raising=False)


def test_missing_keys_raise_clear_error(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKey, match="ANTHROPIC_API_KEY"):
        get_backend("anthropic")
    with pytest.raises(MissingAPIKey, match="OPENAI_API_KEY"):
        get_backend("openai")


def test_anthropic_request_and_parsing(keys):
    t = FakeTransport([ANTHROPIC_OK])
    b = AnthropicBackend(model="claude-test", transport=t)
    assert isinstance(b, ModelBackend)
    c = b.complete("SYSTEM", "USER", max_tokens=50)
    assert (c.text, c.input_tokens, c.output_tokens) == ("Pro costs $8.", 120, 9)
    assert (c.backend, c.model) == ("anthropic", "claude-test")
    call = t.calls[0]
    assert call["url"].endswith("/v1/messages")
    assert call["headers"]["x-api-key"] == "test-key-a"
    assert call["payload"]["system"] == "SYSTEM" and call["payload"]["temperature"] == 0.0
    assert call["payload"]["messages"] == [{"role": "user", "content": "USER"}]


def test_openai_request_and_parsing(keys):
    t = FakeTransport([OPENAI_OK])
    b = openai_backend(transport=t)
    c = b.complete("SYSTEM", "USER")
    assert (c.text, c.input_tokens, c.output_tokens, c.model) == ("Pro costs $8.", 110, 7, "gpt-4o-mini")
    call = t.calls[0]
    assert call["url"] == "https://api.openai.com/v1/chat/completions"
    assert call["headers"]["authorization"] == "Bearer test-key-o"
    assert [m["role"] for m in call["payload"]["messages"]] == ["system", "user"]


def test_local_backend_needs_no_key(monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_BASE_URL", "http://127.0.0.1:8080/v1/")
    t = FakeTransport([OPENAI_OK])
    b = local_backend(model="tiny", transport=t)
    b.complete("s", "u")
    assert t.calls[0]["url"] == "http://127.0.0.1:8080/v1/chat/completions"
    assert "authorization" not in t.calls[0]["headers"]


def test_retries_rate_limits_and_network_errors_with_backoff(keys):
    sleeps = []
    t = FakeTransport([HTTPError(429, "slow down"), urllib.error.URLError("reset"),
                       HTTPError(529, "overloaded"), ANTHROPIC_OK])
    b = AnthropicBackend(transport=t, sleep=sleeps.append, backoff_s=0.5)
    assert b.complete("s", "u").text == "Pro costs $8."
    assert sleeps == [0.5, 1.0, 2.0] and b.retries_used == 3


def test_does_not_retry_client_errors(keys):
    t = FakeTransport([HTTPError(401, "invalid x-api-key"), ANTHROPIC_OK])
    b = AnthropicBackend(transport=t, sleep=lambda s: None)
    with pytest.raises(HTTPError, match="401"):
        b.complete("s", "u")
    assert len(t.calls) == 1


def test_gives_up_after_max_retries(keys):
    t = FakeTransport([HTTPError(503, "down")] * 3)
    b = AnthropicBackend(transport=t, sleep=lambda s: None, max_retries=2)
    with pytest.raises(HTTPError, match="503"):
        b.complete("s", "u")
    assert len(t.calls) == 3


def test_api_key_never_appears_in_results(keys, tmp_path):
    from evalharness.agent import Agent
    from evalharness.golden import load_golden
    from evalharness.kb import load_kb
    from evalharness.prompts import get_prompt
    from evalharness.runner import run_eval, save_run
    from evalharness.scoring import Scorer
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))[:3]
    agent = Agent(AnthropicBackend(transport=FakeTransport([ANTHROPIC_OK] * 3)), get_prompt("v2"))
    run_dir = save_run(run_eval(agent, cases, Scorer(docs)), tmp_path)
    for f in run_dir.iterdir():
        assert "test-key-a" not in f.read_text()


def test_cost(monkeypatch):
    monkeypatch.delenv("EVAL_PRICE_PER_MTOK", raising=False)
    assert cost_usd("gpt-4o-mini", 1_000_000, 1_000_000) == pytest.approx(0.75)
    assert cost_usd("some-unknown-model", 100, 100) is None
    monkeypatch.setenv("EVAL_PRICE_PER_MTOK", "2,10")
    assert cost_usd("some-unknown-model", 500_000, 100_000) == pytest.approx(2.0)


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY not set")
def test_live_anthropic_call():
    c = get_backend("anthropic").complete("Answer in one word.", "What color is the sky on a clear day?",
                                          max_tokens=10)
    assert c.text and c.input_tokens > 0 and c.latency_s > 0
