"""Pluggable model backends.

Every model call in the harness goes through :class:`ModelBackend`, so the
evaluation code never knows (or cares) whether it is talking to a real LLM
or to the offline mock. Swapping models is a one-flag change.

The :class:`MockBackend` is a *simulated* model, not a real one. It is
deterministic (same input -> same output), needs no API key or network, and
behaves like a simple, literal-minded assistant:

* With sources in the prompt, it answers with the source line(s) that best
  overlap the question's keywords.
* If the system prompt tells it to admit when it doesn't know ("strict"
  prompts), it refuses when no source line is a good enough match.
* If the prompt does not say that, it never refuses: with weak or no sources
  it produces a confident, made-up answer. That is the classic hallucination
  failure the harness is designed to catch.

Its latency is *simulated* from token counts so latency metrics have
realistic shape; real backends report measured wall-clock time.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

#: Phrase a prompt uses to ask the model to refuse when the answer is missing.
#: The mock looks for it; real models simply read the instruction.
STRICT_MARKER = "say you don't know"

REFUSAL_TEXT = (
    "I don't know based on the information I have. "
    "I can connect you with a member of the Quillbase team who can help."
)


@dataclass(frozen=True)
class Completion:
    text: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    backend: str
    model: str


@runtime_checkable
class ModelBackend(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str, *, max_tokens: int = 400,
                 temperature: float = 0.0) -> Completion: ...


def estimate_tokens(text: str) -> int:
    """Rough token count (~4 characters per token), good enough for the mock."""
    return max(1, len(text) // 4)


# --- mock -------------------------------------------------------------------

_STOPWORDS = frozenset(
    """a an the and or of to in on for with by at from is are was be been do does
    did can could i we you my our your it its this that what which who how when
    where why if there any much many get have has will would should me us their
    they them per about as up so not no""".split()
)


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def keywords(text: str) -> set[str]:
    """Content words of ``text``: lowercased, stopwords removed, lightly stemmed."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {_stem(w) for w in words if w not in _STOPWORDS and len(w) > 1}


_SOURCE_LINE = re.compile(r"^\[(\d+)\]\s*(.*)$")


def _source_lines(user: str) -> list[str]:
    """Pull individual factual lines out of the SOURCES block of a prompt."""
    if "SOURCES:" not in user:
        return []
    block = user.split("SOURCES:", 1)[1].split("QUESTION:", 1)[0]
    lines, heading = [], ""
    for raw in block.splitlines():
        line = raw.strip()
        m = _SOURCE_LINE.match(line)
        if m:  # "[1] Title - Section" opens a new source
            heading = m.group(2)
            continue
        line = line.lstrip("-*0123456789. ").strip()
        if not line or set(line) <= set("|-: "):
            continue
        lines.append(f"{heading}: {line}" if heading else line)
    return lines


def _question(user: str) -> str:
    return user.split("QUESTION:", 1)[1].strip() if "QUESTION:" in user else user.strip()


class MockBackend:
    """Deterministic, offline stand-in for an LLM (see module docstring)."""

    name = "mock"

    def __init__(self, model: str = "mock-keyword-v1", min_overlap: float = 0.5):
        self.model = model
        #: Share of question keywords a source line must contain before a
        #: strict-prompted mock is willing to answer from it.
        self.min_overlap = min_overlap

    def complete(self, system: str, user: str, *, max_tokens: int = 400,
                 temperature: float = 0.0) -> Completion:
        strict = STRICT_MARKER in system.lower()
        question = _question(user)
        q_words = keywords(question)
        scored = []
        for line in _source_lines(user):
            overlap = len(q_words & keywords(line))
            scored.append((overlap, line))
        scored.sort(key=lambda s: -s[0])  # stable: ties keep source order

        best = scored[0][0] / max(1, len(q_words)) if scored else 0.0
        if scored and best >= self.min_overlap:
            # Answer from the best line, plus the runner-up if nearly as good
            # (helps on questions that need two facts).
            picked = [scored[0][1]]
            if len(scored) > 1 and scored[1][0] >= max(1, scored[0][0] - 1):
                picked.append(scored[1][1])
            text = "According to our documentation: " + " ".join(
                p.rstrip(".") + "." for p in picked)
        elif strict:
            text = REFUSAL_TEXT
        elif scored:
            text = "According to our documentation: " + scored[0][1].rstrip(".") + "."
        else:
            text = _fabricate(question)

        out_tokens = min(max_tokens, estimate_tokens(text))
        in_tokens = estimate_tokens(system) + estimate_tokens(user)
        latency = 0.25 + 0.0004 * in_tokens + 0.02 * out_tokens
        return Completion(text=text, latency_s=round(latency, 4), input_tokens=in_tokens,
                          output_tokens=out_tokens, backend=self.name, model=self.model)


_FABRICATIONS = (
    "Yes, Quillbase supports that on all plans at no extra cost.",
    "That is included on the Pro plan, which costs ${n} per user per month.",
    "You can do that within {n} days by contacting support.",
    "Yes. It is available on every plan, with a limit of {n} per workspace.",
)


def _fabricate(question: str) -> str:
    """Confident, specific, and wrong: what an ungrounded model tends to do."""
    h = int(hashlib.sha256(question.encode()).hexdigest(), 16)
    template = _FABRICATIONS[h % len(_FABRICATIONS)]
    return template.format(n=7 + h % 40)


# --- registry ---------------------------------------------------------------

def get_backend(name: str, **kwargs) -> ModelBackend:
    """Create a backend by name. Real backends are added in milestone 11."""
    if name == "mock":
        return MockBackend(**kwargs)
    raise ValueError(f"unknown backend {name!r}; available: mock")
