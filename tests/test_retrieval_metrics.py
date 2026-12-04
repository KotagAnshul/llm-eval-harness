import pytest

from evalharness.__main__ import build_agent
from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.retrieval_metrics import (GENERATION_MISS, NO_RETRIEVAL, RETRIEVAL_MISS,
                                           SHOULD_HAVE_REFUSED, annotate_records,
                                           case_retrieval_scores, retrieval_summary)
from evalharness.runner import run_eval
from evalharness.scoring import Scorer


def test_case_scores_single_doc():
    assert case_retrieval_scores(["a", "b", "c"], ["b"]) == {
        "retrieval_hit": True, "retrieval_recall": 1.0, "reciprocal_rank": 0.5}
    assert case_retrieval_scores(["a", "c"], ["b"]) == {
        "retrieval_hit": False, "retrieval_recall": 0.0, "reciprocal_rank": 0.0}
    assert case_retrieval_scores([], ["b"])["retrieval_hit"] is False


def test_case_scores_multi_doc_partial_recall():
    s = case_retrieval_scores(["x", "p", "q"], ["p", "z"])
    assert s == {"retrieval_hit": True, "retrieval_recall": 0.5, "reciprocal_rank": 0.5}


def _rec(correct, should_refuse=False, retrieved=(), gold=("a",)):
    return {"correct": correct, "should_refuse": should_refuse,
            "retrieved_docs": list(retrieved), "source_docs": [] if should_refuse else list(gold)}


def test_failure_stage_attribution():
    recs = [_rec(True, retrieved=["a"]),
            _rec(False, retrieved=["b"]),             # right doc never retrieved
            _rec(False, retrieved=["a"]),             # had the doc, still wrong
            _rec(False, should_refuse=True)]          # answered an unanswerable question
    annotate_records(recs, used_retrieval=True)
    assert [r["failure_stage"] for r in recs] == [None, RETRIEVAL_MISS, GENERATION_MISS,
                                                  SHOULD_HAVE_REFUSED]
    assert recs[3]["retrieval_hit"] is None  # unanswerable cases have no gold docs
    s = retrieval_summary(recs)
    assert s["retrieval_hit_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert s["failure_stages"] == {GENERATION_MISS: 1, RETRIEVAL_MISS: 1, SHOULD_HAVE_REFUSED: 1}


def test_no_rag_runs_have_no_retrieval_metrics():
    recs = [_rec(False), _rec(True)]
    annotate_records(recs, used_retrieval=False)
    assert recs[0]["failure_stage"] == NO_RETRIEVAL
    s = retrieval_summary(recs)
    assert s["retrieval_hit_rate"] is None and s["retrieval_mrr"] is None


def test_rag_run_summary_includes_retrieval_metrics():
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    result = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases, Scorer(docs))
    s = result.summary
    assert s["retrieval_hit_rate"] >= 0.85 and 0 < s["retrieval_mrr"] <= 1
    n_wrong = sum(not r["correct"] for r in result.records)
    assert sum(s["failure_stages"].values()) == n_wrong
