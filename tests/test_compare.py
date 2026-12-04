import copy

import pytest

from evalharness.__main__ import main
from evalharness.compare import compare_runs, render_comparison_md
from evalharness.runner import RunConfig, RunResult


def _run(name, outcomes):
    """outcomes: {case_id: (correct, hallucinated)}"""
    records = [{"id": cid, "category": "single_doc", "question": f"q {cid}", "answer": f"a {cid}",
                "correct": c, "hallucinated": h} for cid, (c, h) in outcomes.items()]
    n = len(records)
    acc = sum(r["correct"] for r in records) / n
    hal = sum(r["hallucinated"] for r in records) / n
    summary = {"accuracy": acc, "hallucination_rate": hal, "refusal_correctness": 1.0,
               "false_refusal_rate": 0.0, "latency_p50_s": 1.0, "latency_p95_s": 2.0,
               "by_category": {"single_doc": {"n": n, "correct": acc, "hallucination_rate": hal}}}
    cfg = RunConfig(name, "rag", "v1", "mock", "m", 4, n)
    return RunResult(cfg, records, summary)


def test_compare_finds_regressions_fixes_and_new_hallucinations():
    a = _run("A", {"c1": (True, False), "c2": (False, False), "c3": (True, False), "c4": (False, True)})
    b = _run("B", {"c1": (False, True), "c2": (True, False), "c3": (True, False), "c4": (False, True)})
    c = compare_runs(a, b)
    assert [x["id"] for x in c.regressions] == ["c1"]
    assert [x["id"] for x in c.fixes] == ["c2"]
    assert [x["id"] for x in c.new_hallucinations] == ["c1"]  # c4 hallucinated in both
    assert c.deltas["accuracy"] == (0.5, 0.5, 0.0)  # flat headline hides a swap
    md = render_comparison_md(c)
    assert "Regressions (right → wrong): 1" in md and "`c1`" in md


def test_compare_marks_direction_of_change():
    a = _run("A", {"c1": (False, True), "c2": (False, False)})
    b = _run("B", {"c1": (True, False), "c2": (True, False)})
    md = render_comparison_md(compare_runs(a, b))
    assert "| Accuracy (answerable) | 0.0% | 100.0% | +100.0 pts ✅ |" in md
    assert "| Hallucination rate | 50.0% | 0.0% | -50.0 pts ✅ |" in md


def test_compare_rejects_different_case_sets():
    with pytest.raises(ValueError, match="different test cases"):
        compare_runs(_run("A", {"c1": (True, False)}), _run("B", {"c2": (True, False)}))


def test_grid_and_compare_cli(tmp_path, capsys):
    assert main(["grid", "--out", str(tmp_path)]) == 0
    for name in ("no_rag-v1-mock", "no_rag-v2-mock", "rag-v1-mock", "rag-v2-mock"):
        assert (tmp_path / name / "summary.json").exists()
    report = (tmp_path / "grid-mock.md").read_text()
    assert "Effect of adding retrieval (RAG)" in report and "mock" in report
    capsys.readouterr()
    assert main(["compare", str(tmp_path / "rag-v1-mock"), str(tmp_path / "rag-v2-mock")]) == 0
    assert "`rag-v1-mock` → `rag-v2-mock`" in capsys.readouterr().out
