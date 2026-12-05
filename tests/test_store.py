"""The SQL results store must reproduce the Python scorer's numbers exactly.

If a SQL query and the Python summary ever disagree, one of them has a bug,
and a report built on the wrong one would mislead. These tests run the full
mock grid, load it into an in-memory SQLite database and compare.
"""

import dataclasses
import json
import sqlite3

import pytest

from evalharness import store
from evalharness.__main__ import GRID, build_agent, main
from evalharness.analysis import category_matrix, failure_matrix, format_rates, scorecard, to_markdown
from evalharness.compare import compare_runs
from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.runner import load_run, run_eval, save_run
from evalharness.scoring import Scorer

HEADLINE_RATES = ["accuracy", "hallucination_rate", "refusal_correctness",
                  "correct_refusal_rate", "false_refusal_rate"]


@pytest.fixture(scope="module")
def grid_results():
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    scorer = Scorer(docs)
    return {f"{agent}-{prompt}-mock": run_eval(build_agent(agent, prompt, "mock", 4, docs),
                                               cases, scorer)
            for agent, prompt in GRID}


@pytest.fixture()
def db(grid_results):
    conn = store.connect(":memory:")
    for result in grid_results.values():
        store.save_run_to_db(conn, result)
    yield conn
    conn.close()


def test_schema_and_row_counts(db, grid_results):
    assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 4
    n_cases = sum(len(r.records) for r in grid_results.values())
    assert db.execute("SELECT COUNT(*) FROM case_results").fetchone()[0] == n_cases


def test_scorecard_sql_matches_python_summary(db, grid_results):
    df = store.query_df(db, "scorecard").set_index("name")
    assert set(df.index) == set(grid_results)
    for name, result in grid_results.items():
        s = result.summary
        for metric in HEADLINE_RATES:
            assert df.loc[name, metric] == pytest.approx(s[metric], abs=5e-5), (name, metric)
        if s["retrieval_recall"] is None:
            assert df.loc[name, "retrieval_recall"] != df.loc[name, "retrieval_recall"]  # NaN
        else:
            assert df.loc[name, "retrieval_recall"] == pytest.approx(s["retrieval_recall"], abs=5e-5)
        assert df.loc[name, "input_tokens"] == s["input_tokens"]
        assert df.loc[name, "latency_p50_s"] == s["latency_p50_s"]


def test_by_category_and_failure_stages_match(db, grid_results):
    cats = store.query_df(db, "by_category")
    for row in cats.itertuples():
        expected = grid_results[row.name].summary["by_category"][row.category]
        assert row.n_cases == expected["n"]
        assert row.correct == pytest.approx(expected["correct"], abs=5e-5)
        assert row.hallucination_rate == pytest.approx(expected["hallucination_rate"], abs=5e-5)
    stages = store.query_df(db, "failure_stages")
    for name, result in grid_results.items():
        got = dict(stages[stages.name == name][["failure_stage", "n_cases"]].values)
        assert got == result.summary["failure_stages"]


def test_case_flips_match_python_comparison(db, grid_results):
    a, b = "rag-v1-mock", "rag-v2-mock"
    cmp_ = compare_runs(grid_results[a], grid_results[b])
    flips = store.query_df(db, "case_flips", run_a=a, run_b=b)
    assert sorted(flips[flips.change == "fixed"].case_id) == sorted(r["id"] for r in cmp_.fixes)
    assert sorted(flips[flips.change == "broken"].case_id) == sorted(r["id"] for r in cmp_.regressions)


def test_hardest_cases_counts_wrong_configs(db, grid_results):
    df = store.query_df(db, "hardest_cases").set_index("case_id")
    for case_id, row in df.iterrows():
        wrong = [n for n, r in grid_results.items()
                 if not next(x for x in r.records if x["id"] == case_id)["correct"]]
        assert row.n_configs_wrong == len(wrong)
        assert set(row.wrong_in.split(", ")) == set(wrong)
    assert list(df.n_configs_wrong) == sorted(df.n_configs_wrong, reverse=True)


def test_json_columns_round_trip(db, grid_results):
    record = grid_results["rag-v1-mock"].records[0]
    row = db.execute(
        "SELECT retrieved_docs, source_docs, missing_facts FROM case_results c "
        "JOIN runs r USING (run_id) WHERE r.name = 'rag-v1-mock' AND c.case_id = ?",
        (record["id"],)).fetchone()
    assert [json.loads(v) for v in row] == [record["retrieved_docs"], record["source_docs"],
                                            record["missing_facts"]]


def test_reimport_is_idempotent_and_latest_run_wins(db, grid_results):
    original = grid_results["rag-v2-mock"]
    store.save_run_to_db(db, original)  # same name + timestamp: no duplicate
    assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 4

    # A newer run of the same configuration where every answer is a refusal.
    newer = dataclasses.replace(
        original, config=dataclasses.replace(original.config, created_at="2999-01-01T00:00:00+00:00"),
        records=[{**r, "refused": True, "correct": r["should_refuse"], "hallucinated": False}
                 for r in original.records])
    store.save_run_to_db(db, newer)
    assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 5
    card = store.query_df(db, "scorecard").set_index("name")
    assert len(card) == 4 and card.loc["rag-v2-mock", "hallucination_rate"] == 0
    history = store.query_df(db, "run_history")
    assert list(history[history.name == "rag-v2-mock"].created_at)[-1].startswith("2999")


def test_import_results_dir_and_cli_query(tmp_path, grid_results, capsys):
    for result in grid_results.values():
        save_run(result, tmp_path / "results")
    db_path = tmp_path / "evals.sqlite"
    assert main(["db", "import", str(tmp_path / "results"), "--db", str(db_path)]) == 0
    assert main(["db", "import", str(tmp_path / "results"), "--db", str(db_path)]) == 0
    with store.opened(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 4
    capsys.readouterr()
    assert main(["query", "scorecard", "--db", str(db_path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("| name |") and "rag-v2-mock" in out and "%" in out
    assert main(["query", "case_flips", "--db", str(db_path), "--csv",
                 "--param", "run_a=rag-v1-mock", "--param", "run_b=rag-v2-mock"]) == 0
    assert capsys.readouterr().out.startswith("case_id,category,question,change")


def test_run_command_writes_to_database(tmp_path):
    db_path = tmp_path / "evals.sqlite"
    assert main(["run", "--agent", "rag", "--prompt", "v1", "--limit", "5",
                 "--out", str(tmp_path), "--db", str(db_path)]) == 0
    with store.opened(db_path) as conn:
        assert conn.execute("SELECT name, n_cases FROM runs").fetchall() == [("rag-v1-mock", 5)]
        assert conn.execute("SELECT COUNT(*) FROM case_results").fetchone()[0] == 5
    assert load_run(tmp_path / "rag-v1-mock").config.n_cases == 5


def test_unknown_query_name():
    with pytest.raises(KeyError, match="available"):
        store.load_sql("nope")
    assert "scorecard" in store.named_queries() and "schema" not in store.named_queries()


def test_pandas_tables(db):
    card = scorecard(db)
    assert list(card.columns)[:2] == ["name", "accuracy"]
    shown = format_rates(card)
    assert shown.loc[shown.name == "rag-v1-mock", "accuracy"].item() == "83.6%"
    assert shown.loc[shown.name == "no_rag-v1-mock", "retrieval_recall"].item() == "n/a"
    assert set(category_matrix(db).columns) == {"name", "multi_doc", "single_doc", "unanswerable"}
    fm = failure_matrix(db)
    assert "should_have_refused" in fm.columns and fm.select_dtypes("number").ge(0).all().all()
    md = to_markdown(shown)
    assert md.splitlines()[1].count("---") == len(shown.columns)


def test_foreign_keys_enforced():
    conn = store.connect(":memory:")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO case_results (run_id, case_id, category, question, answer, "
                     "expected_answer, should_refuse, refused, correct, hallucinated, "
                     "fact_coverage, latency_s) VALUES (999, 'x', 'c', 'q', 'a', 'e', 0, 0, 0, 0, 0, 0)")


def test_database_defaults_to_out_dir(tmp_path):
    """A run with a custom --out must not write into the repo's results/ database."""
    assert main(["run", "--limit", "2", "--out", str(tmp_path)]) == 0
    with store.opened(tmp_path / "evals.sqlite") as conn:
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1
