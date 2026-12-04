"""The golden test set: questions with known answers.

Each line of ``data/golden_set.jsonl`` is one test case:

``id``               stable id, e.g. ``s001`` (s=single_doc, m=multi_doc, u=unanswerable)
``category``         ``single_doc`` | ``multi_doc`` | ``unanswerable``
``question``         what the customer asks
``expected_answer``  a reference answer written by a human (for reading, not matching)
``required_facts``   list of facts; each fact is a list of acceptable phrasings.
                     An answer is correct when *every* fact appears in it.
``source_docs``      knowledge-base document ids that support the answer
``should_refuse``    True when the knowledge base does not contain the answer
``derived``          True when a fact must be computed (e.g. 10 seats x $12)
                     and therefore does not appear verbatim in any document
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import DATA_DIR

CATEGORIES = ("single_doc", "multi_doc", "unanswerable")
GOLDEN_PATH = DATA_DIR / "golden_set.jsonl"


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    question: str
    expected_answer: str
    required_facts: tuple[tuple[str, ...], ...]
    source_docs: tuple[str, ...]
    should_refuse: bool
    derived: bool = False


def _case_from_dict(raw: dict, where: str) -> Case:
    missing = {"id", "category", "question", "expected_answer", "required_facts",
               "source_docs", "should_refuse"} - raw.keys()
    if missing:
        raise ValueError(f"{where}: missing fields {sorted(missing)}")
    return Case(
        id=raw["id"],
        category=raw["category"],
        question=raw["question"],
        expected_answer=raw["expected_answer"],
        required_facts=tuple(tuple(f) for f in raw["required_facts"]),
        source_docs=tuple(raw["source_docs"]),
        should_refuse=bool(raw["should_refuse"]),
        derived=bool(raw.get("derived", False)),
    )


def validate_cases(cases: list[Case], kb_ids: set[str] | None = None) -> None:
    """Raise ValueError on any structural problem in the test set."""
    seen: set[str] = set()
    for c in cases:
        if c.id in seen:
            raise ValueError(f"duplicate case id {c.id}")
        seen.add(c.id)
        if c.category not in CATEGORIES:
            raise ValueError(f"{c.id}: unknown category {c.category!r}")
        if not c.question.strip():
            raise ValueError(f"{c.id}: empty question")
        if c.should_refuse != (c.category == "unanswerable"):
            raise ValueError(f"{c.id}: should_refuse must be True exactly for unanswerable cases")
        if c.should_refuse:
            if c.required_facts or c.source_docs:
                raise ValueError(f"{c.id}: unanswerable cases have no facts or sources")
        else:
            if not c.required_facts or any(not alts for alts in c.required_facts):
                raise ValueError(f"{c.id}: answerable cases need non-empty required_facts")
            if not c.source_docs:
                raise ValueError(f"{c.id}: answerable cases need source_docs")
        if kb_ids is not None:
            unknown = set(c.source_docs) - kb_ids
            if unknown:
                raise ValueError(f"{c.id}: unknown source docs {sorted(unknown)}")


def load_golden(path: Path | str = GOLDEN_PATH, kb_ids: set[str] | None = None) -> list[Case]:
    cases = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                cases.append(_case_from_dict(json.loads(line), f"{path}:{n}"))
    validate_cases(cases, kb_ids)
    return cases
