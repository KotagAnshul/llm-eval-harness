"""Versioned prompt templates.

Prompts are data, not code scattered through the agent, so a "prompt change"
is a new version here and every result records which version produced it.

* ``v1`` - a typical first draft: friendly, helpful, no rules about sources.
* ``v2`` - grounded: answer only from the sources, cite them, and say you
  don't know (and offer a human) when the sources don't contain the answer.
"""

from __future__ import annotations

from dataclasses import dataclass

from .kb import Chunk
from .models import STRICT_MARKER


@dataclass(frozen=True)
class PromptTemplate:
    version: str
    system: str

    def render_user(self, question: str, sources: list[Chunk] | None = None) -> str:
        parts = []
        if sources:
            parts.append("SOURCES:")
            for i, chunk in enumerate(sources, 1):
                head, _, body = chunk.text.partition("\n")
                parts.append(f"[{i}] {head}\n{body.strip()}")
            parts.append("")
        parts.append(f"QUESTION: {question}")
        return "\n".join(parts)


PROMPTS: dict[str, PromptTemplate] = {
    "v1": PromptTemplate(
        version="v1",
        system=(
            "You are a friendly customer support and sales assistant for Quillbase, "
            "a note-taking app. Answer the customer's question helpfully and concisely."
        ),
    ),
    "v2": PromptTemplate(
        version="v2",
        system=(
            "You are a customer support and sales assistant for Quillbase, a note-taking "
            "app. Answer ONLY using facts stated in the SOURCES provided. Be concise and "
            "include exact numbers, prices and plan names from the sources. If the sources "
            f"do not contain the answer, {STRICT_MARKER}: reply \"I don't know based on the "
            "information I have\" and offer to connect the customer with a human. Never "
            "guess prices, limits or policies."
        ),
    ),
}

assert STRICT_MARKER in PROMPTS["v2"].system


def get_prompt(version: str) -> PromptTemplate:
    try:
        return PROMPTS[version]
    except KeyError:
        raise ValueError(f"unknown prompt version {version!r}; available: {sorted(PROMPTS)}")
