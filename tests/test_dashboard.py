"""The dashboard's numbers come from SQL and must match the Python comparison
exactly; the Streamlit app itself must render every tab without errors."""

import importlib.util
from pathlib import Path

import pytest

from evalharness import dashboard_data as dd
from evalharness import store
from evalharness.__main__ import GRID, build_agent, dashboard_command
from evalharness.compare import compare_runs
from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.runner import run_eval, save_run
from evalharness.scoring import Scorer

APP = Path(__file__).resolve().parents[1] / "src" / "evalharness" / "dashboard_app.py"


@pytest.fixture(scope="module")
def grid(tmp_path_factory):
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    results = {f"{a}-{p}-mock": run_eval(build_agent(a, p, "mock", 4, docs), cases, Scorer(docs))
               for a, p in GRID}
    out = tmp_path_factory.mktemp("results")
    for r in results.values():
        save_run(r, out)
    db_path = out / "evals.sqlite"
    assert sorted(dd.load_database(db_path, out)) == sorted(results)
    db = store.connect(db_path)
    yield db, results, out
    db.close()


def test_paired_tests_from_sql_match_python_comparison(grid):
    db, results, _ = grid
    for a, b in [("no_rag-v1-mock", "rag-v1-mock"), ("rag-v1-mock", "rag-v2-mock")]:
        expected = compare_runs(results[a], results[b]).significance
        got = dd.paired_tests(db, a, b).set_index("key")
        assert set(got.index) == set(expected)
        for key, r in expected.items():
            row = got.loc[key]
            assert row["n"] == r.n
            assert (row["only_a"], row["only_b"]) == (r.a_only, r.b_only)
            assert row["change"] == pytest.approx(r.diff)
            assert (row["ci_lo"], row["ci_hi"]) == pytest.approx(r.ci)
            assert row["p_value"] == pytest.approx(r.p_value)


def test_retrieval_is_a_real_improvement_in_the_mock_grid(grid):
    db, _, _ = grid
    tests = dd.paired_tests(db, "no_rag-v1-mock", "rag-v1-mock").set_index("key")
    assert tests.loc["accuracy", "verdict"] == "real improvement"
    assert tests.loc["hallucination_rate", "verdict"] == "real improvement"


def test_verdict_respects_metric_direction():
    assert dd.verdict(0.2, 0.01, higher_better=True) == "real improvement"
    assert dd.verdict(0.2, 0.01, higher_better=False) == "real regression"
    assert dd.verdict(-0.2, 0.01, higher_better=False) == "real improvement"
    assert dd.verdict(0.2, 0.30, higher_better=True) == "could be noise"


def test_paired_tests_refuse_different_case_sets(grid, tmp_path):
    db, _, _ = grid
    docs = load_kb()
    short = run_eval(build_agent("rag", "v2", "mock", 4, docs),
                     load_golden(kb_ids=set(docs))[:10], Scorer(docs), name="rag-v2-short")
    store.save_run_to_db(db, short)
    try:
        with pytest.raises(ValueError, match="different test cases"):
            dd.paired_tests(db, "rag-v1-mock", "rag-v2-short")
        with pytest.raises(ValueError, match="unknown configuration"):
            dd.paired_tests(db, "rag-v1-mock", "nope")
    finally:
        with db:
            db.execute("DELETE FROM runs WHERE name = 'rag-v2-short'")


def test_case_flips_match_comparison(grid):
    db, results, _ = grid
    c = compare_runs(results["rag-v1-mock"], results["rag-v2-mock"])
    flips = dd.case_flips(db, "rag-v1-mock", "rag-v2-mock")
    assert sorted(flips.loc[flips["change"] == "fixed", "case_id"]) == sorted(r["id"] for r in c.fixes)
    assert sorted(flips.loc[flips["change"] == "broken", "case_id"]) == \
        sorted(r["id"] for r in c.regressions)


def test_case_table_filters(grid):
    db, results, _ = grid
    records = results["rag-v2-mock"].records
    every = dd.case_table(db, "rag-v2-mock")
    assert len(every) == len(records)
    assert isinstance(every.loc[0, "source_docs"], list)        # JSON decoded
    wrong = dd.case_table(db, "rag-v2-mock", only="wrong")
    assert len(wrong) == sum(not r["correct"] for r in records)
    hall = dd.case_table(db, "rag-v2-mock", only="hallucinated")
    assert len(hall) == sum(bool(r["hallucinated"]) for r in records)
    refuse = dd.case_table(db, "rag-v2-mock", categories=["unanswerable"])
    assert set(refuse["category"]) == {"unanswerable"}
    hit = dd.case_table(db, "rag-v2-mock", search=records[0]["id"].upper())
    assert list(hit["case_id"]) == [records[0]["id"]]
    with pytest.raises(ValueError):
        dd.case_table(db, "rag-v2-mock", only="sideways")


def test_scorecard_and_categories_cover_every_configuration(grid):
    db, results, _ = grid
    card = dd.scorecard_table(db)
    assert sorted(card["name"]) == sorted(results)
    assert dd.scorecard_table(db, ["openai"]).empty
    cats = dd.category_table(db)
    assert set(cats["category"]) == {"single_doc", "multi_doc", "unanswerable"}
    assert len(cats) == 3 * len(results)


def test_load_database_is_idempotent(grid):
    db, results, out = grid
    before = db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    dd.load_database(out / "evals.sqlite", out)
    assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == before


def test_dashboard_command_points_at_the_app():
    cmd = dashboard_command("results/evals.sqlite", "results")
    assert cmd[1:4] == ["-m", "streamlit", "run"]
    assert Path(cmd[4]) == APP and APP.exists()
    assert cmd[cmd.index("--db") + 1] == "results/evals.sqlite"


needs_streamlit = pytest.mark.skipif(
    importlib.util.find_spec("streamlit") is None or importlib.util.find_spec("plotly") is None,
    reason="dashboard extras not installed (pip install -e '.[dashboard]')")


@needs_streamlit
def test_app_renders_every_tab_without_errors(grid, monkeypatch):
    from streamlit.testing.v1 import AppTest
    _, _, out = grid
    monkeypatch.setenv("EVALHARNESS_DB", str(out / "evals.sqlite"))
    monkeypatch.setenv("EVALHARNESS_RESULTS", str(out))
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception, at.exception
    assert [t.label for t in at.tabs] == ["Scorecard", "Compare", "By question type", "Case browser"]
    assert any("mock" in i.value.lower() for i in at.info)        # mock results are labelled
    assert len(at.metric) == 4                                     # compare tab headline metrics

    # Case browser: only wrong answers of the first configuration.
    at.selectbox(key="case_run").set_value("no_rag-v1-mock")
    show = [s for s in at.selectbox if s.label == "Show"][0]
    show.set_value("wrong").run()
    assert not at.exception, at.exception


@needs_streamlit
def test_app_warns_on_empty_database(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("EVALHARNESS_DB", str(tmp_path / "empty.sqlite"))
    monkeypatch.setenv("EVALHARNESS_RESULTS", "")
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert any("No runs" in w.value for w in at.warning)
