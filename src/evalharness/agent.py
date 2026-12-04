"""The assistant under test.

An :class:`Agent` is (model backend + prompt version + optional retriever).
Without a retriever it is the *no-RAG baseline*: the model sees only the
question. With a retriever it is the *RAG* variant: the top-k knowledge-base
chunks are pasted into the prompt as numbered SOURCES.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .kb import Chunk
from .models import Completion, ModelBackend
from .prompts import PromptTemplate


class Retriever(Protocol):
    def search(self, query: str, k: int) -> list[Chunk]: ...


@dataclass(frozen=True)
class AgentResponse:
    question: str
    answer: str
    completion: Completion
    retrieved: tuple[Chunk, ...] = field(default_factory=tuple)

    @property
    def retrieved_doc_ids(self) -> list[str]:
        """Distinct source documents, in rank order."""
        seen: list[str] = []
        for c in self.retrieved:
            if c.doc_id not in seen:
                seen.append(c.doc_id)
        return seen


class Agent:
    def __init__(self, backend: ModelBackend, prompt: PromptTemplate,
                 retriever: Retriever | None = None, k: int = 4):
        self.backend = backend
        self.prompt = prompt
        self.retriever = retriever
        self.k = k

    @property
    def kind(self) -> str:
        return "rag" if self.retriever is not None else "no_rag"

    def answer(self, question: str) -> AgentResponse:
        retrieved = self.retriever.search(question, self.k) if self.retriever else []
        user = self.prompt.render_user(question, retrieved)
        completion = self.backend.complete(self.prompt.system, user)
        return AgentResponse(question=question, answer=completion.text.strip(),
                             completion=completion, retrieved=tuple(retrieved))
