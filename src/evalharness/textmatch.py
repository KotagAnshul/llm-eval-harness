"""Small, transparent text-matching helpers shared by the golden-set checks
and the scorers.

Matching is deliberately simple (normalized, whole-phrase, case-insensitive)
so that anyone reading a failed case can see exactly why it failed.
"""

from __future__ import annotations

import re
import unicodedata

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_QUOTES = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"'}


def normalize(text: str) -> str:
    """Lowercase, unify dashes/quotes, drop thousands separators, collapse spaces."""
    text = unicodedata.normalize("NFKC", text).translate(_DASHES).translate(_QUOTES)
    text = text.lower()
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 1,000 -> 1000
    return re.sub(r"\s+", " ", text).strip()


def contains_phrase(text: str, phrase: str) -> bool:
    """True if ``phrase`` appears in ``text`` as a whole phrase.

    Word boundaries are enforced only where the phrase starts/ends with a word
    character, so "3" does not match "30" and "no" does not match "notes",
    while "$8" and "99.9%" still match naturally.
    """
    t, p = normalize(text), normalize(phrase)
    if not p:
        return False
    left = r"(?<![\w.])" if p[0].isalnum() else ""
    right = r"(?![\w]|\.\d)" if p[-1].isalnum() else ""
    return re.search(left + re.escape(p) + right, t) is not None


def matches_any(text: str, alternatives: list[str]) -> bool:
    """True if any alternative phrasing of a fact appears in ``text``."""
    return any(contains_phrase(text, alt) for alt in alternatives)
