"""Keyword retrieval with BM25.

BM25 is the classic search-engine ranking formula: a chunk scores higher when
it contains the query's words, especially *rare* words (a match on "HIPAA"
counts for more than a match on "plan"), with diminishing returns for
repeating a word and a penalty for very long chunks. It is pure Python, fast,
and fully explainable, which makes it a good, honest baseline before trying
embeddings.
"""

from __future__ import annotations

import math
from collections import Counter

from .kb import Chunk, Document, all_chunks
from .textmatch import content_tokens as tokenize


class BM25Retriever:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        if not chunks:
            raise ValueError("BM25Retriever needs at least one chunk")
        self.chunks = chunks
        self.k1, self.b = k1, b
        self._tf = [Counter(tokenize(c.text)) for c in chunks]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg_len = sum(self._len) / len(self._len)
        df = Counter(term for tf in self._tf for term in tf)
        n = len(chunks)
        # BM25+ style idf that is always positive.
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    @classmethod
    def from_kb(cls, docs: dict[str, Document], **kwargs) -> "BM25Retriever":
        return cls(all_chunks(docs), **kwargs)

    def scores(self, query: str) -> list[float]:
        terms = set(tokenize(query))
        out = []
        for tf, length in zip(self._tf, self._len):
            s = 0.0
            for t in terms:
                f = tf.get(t)
                if f:
                    norm = self.k1 * (1 - self.b + self.b * length / self._avg_len)
                    s += self._idf[t] * f * (self.k1 + 1) / (f + norm)
            out.append(s)
        return out

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        """Top-k chunks with a positive score, best first (ties keep KB order)."""
        scored = [(s, i) for i, s in enumerate(self.scores(query)) if s > 0]
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [self.chunks[i] for _, i in scored[:k]]
