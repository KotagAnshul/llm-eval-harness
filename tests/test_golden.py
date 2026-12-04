import json
from collections import Counter

import pytest

from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.textmatch import matches_any


@pytest.fixture(scope="module")
def kb():
    return load_kb()


@pytest.fixture(scope="module")
def cases(kb):
    return load_golden(kb_ids=set(kb))


def test_meets_spec_size_and_mix(cases):
    # README acceptance criteria: >= 60 cases, >= 15% unanswerable.
    assert len(cases) >= 60
    counts = Counter(c.category for c in cases)
    assert counts["unanswerable"] / len(cases) >= 0.15
    assert counts["multi_doc"] >= 5


def test_every_kb_document_is_tested(cases, kb):
    covered = {d for c in cases for d in c.source_docs}
    assert covered == set(kb), f"untested docs: {set(kb) - covered}"


def test_facts_are_supported_by_source_docs(cases, kb):
    """Guard against typos in the test set: every required fact (unless it is
    computed) must actually appear in the documents the case cites."""
    for c in cases:
        if c.should_refuse or c.derived:
            continue
        source_text = "\n".join(kb[d].text for d in c.source_docs)
        for alts in c.required_facts:
            assert matches_any(source_text, list(alts)), f"{c.id}: {alts} not in {c.source_docs}"


def test_reference_answers_pass_their_own_facts(cases):
    """The human-written expected answer must satisfy the scorer's facts."""
    for c in cases:
        for alts in c.required_facts:
            assert matches_any(c.expected_answer, list(alts)), f"{c.id}: {alts}"


def _write(tmp_path, rows):
    p = tmp_path / "g.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows))
    return p


BASE = dict(id="s001", category="single_doc", question="q?", expected_answer="a",
            required_facts=[["a"]], source_docs=["refund-policy"], should_refuse=False)


def test_rejects_duplicate_ids(tmp_path):
    with pytest.raises(ValueError, match="duplicate"):
        load_golden(_write(tmp_path, [BASE, BASE]))


def test_rejects_unknown_source_doc(tmp_path):
    with pytest.raises(ValueError, match="unknown source"):
        load_golden(_write(tmp_path, [{**BASE, "source_docs": ["nope"]}]), kb_ids={"refund-policy"})


def test_rejects_unanswerable_with_facts(tmp_path):
    bad = {**BASE, "category": "unanswerable", "should_refuse": True}
    with pytest.raises(ValueError, match="no facts"):
        load_golden(_write(tmp_path, [bad]))


def test_rejects_answerable_without_facts(tmp_path):
    with pytest.raises(ValueError, match="required_facts"):
        load_golden(_write(tmp_path, [{**BASE, "required_facts": []}]))


def test_rejects_missing_field(tmp_path):
    row = dict(BASE)
    del row["question"]
    with pytest.raises(ValueError, match="missing"):
        load_golden(_write(tmp_path, [row]))
