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


#: Prefix for a "denial" fact: ``"no:paypal"`` means "some sentence says no
#: about PayPal". Plain negation words alone are too loose for yes/no
#: questions: almost any answer contains "not" somewhere.
NEGATION_PREFIX = "no:"
_NEGATION = re.compile(r"\b(?:no|not|never|cannot|unavailable|unsupported)\b|n't\b")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")


def negates(text: str, topic: str) -> bool:
    """True if a sentence of ``text`` mentions ``topic`` and negates it.

    An answer that opens with "yes" never counts as a denial, so "Yes, you can
    pay with PayPal, it's not a problem" fails even though it says "not". One
    that opens with a plain "no" ("No, you don't need one.") always does.
    """
    t = normalize(text)
    if re.match(r"\W*yes\b", t):
        return False
    if re.match(r"\W*(?:unfortunately,? )?no\b", t):
        return True
    return any(contains_phrase(sent, topic) and _NEGATION.search(sent)
               for sent in _SENTENCE_END.split(t))


def matches_fact(text: str, alternative: str) -> bool:
    """One alternative: a plain phrase, or ``no:<topic>`` for a denial."""
    if alternative.startswith(NEGATION_PREFIX):
        return negates(text, alternative[len(NEGATION_PREFIX):])
    return contains_phrase(text, alternative)


def matches_any(text: str, alternatives: list[str]) -> bool:
    """True if any alternative phrasing of a fact appears in ``text``."""
    return any(matches_fact(text, alt) for alt in alternatives)


# --- content-word tokenization ------------------------------------------

_STOPWORDS = frozenset(
    """a an the and or of to in on for with by at from is are was be been do does
    did can could i we you my our your it its this that what which who how when
    where why if there any much many get have has will would should me us their
    they them per about as up so not no""".split()
)


def _stem(word: str) -> str:
    """A deliberately tiny stemmer: plurals and -ing/-ed on longer words."""
    if len(word) <= 4 or word.isdigit():
        return word
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    if re.search(r"(ss|x|z|ch|sh)es$", word):  # classes, taxes, searches
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):  # notes -> note
        return word[:-1]
    return word


def content_tokens(text: str) -> list[str]:
    """Content words of ``text`` in order (with repeats): lowercased,
    stopwords removed, lightly stemmed. Used for retrieval and by the mock."""
    words = re.findall(r"[a-z0-9]+", normalize(text))
    return [_stem(w) for w in words if w not in _STOPWORDS and len(w) > 1]


def keywords(text: str) -> set[str]:
    """Distinct content words of ``text``."""
    return set(content_tokens(text))
