import json

import pytest

from evalharness.__main__ import build_agent, main
from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.runner import MOCK_NOTICE, load_run, run_eval, save_run
from evalharness.scoring import Scorer


@pytest.fixture(scope="module")
def setup():
    docs = load_kb()
    return docs, load_golden(kb_ids=set(docs)), Scorer(docs)


def test_run_eval_produces_record_per_case(setup):
    docs, cases, scorer = setup
    result = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases[:10], scorer)
    assert result.config.name == "rag-v2-mock"
    assert result.config.k == 4 and result.config.n_cases == 10
    assert [r["id"] for r in result.records] == [c.id for c in cases[:10]]
    first = result.records[0]
    assert {"answer", "retrieved_docs", "correct", "hallucinated", "latency_s"} <= first.keys()
    assert result.summary["n_cases"] == 10


def test_no_rag_config_has_no_k(setup):
    docs, cases, scorer = setup
    result = run_eval(build_agent("no_rag", "v1", "mock", 4, docs), cases[:3], scorer)
    assert result.config.k is None
    assert all(r["retrieved_docs"] == [] for r in result.records)


def test_runs_are_deterministic_on_mock(setup):
    docs, cases, scorer = setup
    a = run_eval(build_agent("rag", "v1", "mock", 4, docs), cases, scorer)
    b = run_eval(build_agent("rag", "v1", "mock", 4, docs), cases, scorer)
    assert a.records == b.records and a.summary == b.summary


def test_save_and_load_roundtrip(setup, tmp_path):
    docs, cases, scorer = setup
    result = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases, scorer, name="t")
    run_dir = save_run(result, tmp_path)
    assert {p.name for p in run_dir.iterdir()} == {"config.json", "cases.jsonl", "summary.json", "summary.md"}
    loaded = load_run(run_dir)
    assert loaded.records == result.records
    assert loaded.summary == json.loads(json.dumps(result.summary))
    md = (run_dir / "summary.md").read_text()
    assert MOCK_NOTICE in md and "| Accuracy (answerable cases) |" in md and "## Failures" in md


def test_cli_run(tmp_path, capsys):
    assert main(["run", "--agent", "no_rag", "--prompt", "v2", "--out", str(tmp_path), "--limit", "5"]) == 0
    out = capsys.readouterr().out
    assert "no_rag-v2-mock: accuracy" in out
    assert (tmp_path / "no_rag-v2-mock" / "summary.json").exists()


def test_cli_rejects_unknown_backend(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["run", "--backend", "nope", "--out", str(tmp_path)])
    assert "invalid choice" in capsys.readouterr().err


def test_cli_missing_key_is_a_clean_error(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["run", "--backend", "anthropic", "--out", str(tmp_path), "--limit", "1"]) == 2
    err = capsys.readouterr().err
    assert "ANTHROPIC_API_KEY" in err and "--backend mock" in err
    assert not any(tmp_path.iterdir())          # nothing half-written


def test_summary_reports_tokens_and_cost(setup):
    docs, cases, scorer = setup
    s = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases[:5], scorer).summary
    assert s["input_tokens"] > 0 and s["output_tokens"] > 0
    assert s["cost_usd"] == 0.0                   # the mock is free


def test_summary_has_intervals_around_point_estimates(setup):
    docs, cases, scorer = setup
    s = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases, scorer).summary
    for key in ("accuracy", "hallucination_rate", "refusal_correctness", "false_refusal_rate",
                "latency_p50_s"):
        lo, hi = s["ci"][key]
        assert lo <= s[key] <= hi, key
    # 61 answerable cases: a 95% interval on accuracy is roughly +/- 10 points wide
    lo, hi = s["ci"]["accuracy"]
    assert 0.12 < hi - lo < 0.25


def test_scorecard_shows_intervals_and_tolerates_old_runs(setup):
    from evalharness.runner import render_summary_md
    docs, cases, scorer = setup
    result = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases, scorer)
    assert "95% interval" in render_summary_md(result)
    del result.summary["ci"]                      # a run saved before intervals existed
    assert "| Accuracy (answerable cases) |" in render_summary_md(result)


def test_scorecard_shows_tokens_and_cost(setup):
    from evalharness.runner import render_summary_md
    docs, cases, scorer = setup
    md = render_summary_md(run_eval(build_agent("rag", "v2", "mock", 4, docs), cases[:5], scorer))
    assert "| Tokens in / out |" in md and "| Estimated cost | $0.0000" in md


def test_quality_gate_thresholds():
    from evalharness.__main__ import quality_gate
    s = {"accuracy": 0.80, "hallucination_rate": 0.10}
    assert quality_gate(s, None, None) == []
    assert quality_gate(s, 0.75, 0.15) == []
    fails = quality_gate(s, 0.85, 0.05)
    assert len(fails) == 2 and "accuracy 80.0%" in fails[0] and "hallucination rate 10.0%" in fails[1]


def test_run_exits_nonzero_when_quality_gate_fails(tmp_path):
    common = ["run", "--agent", "rag", "--prompt", "v2", "--out", str(tmp_path)]
    assert main(common + ["--min-accuracy", "0.0", "--max-hallucination", "1.0"]) == 0
    assert main(common + ["--min-accuracy", "1.01"]) == 1


def test_rescore_reproduces_a_fresh_run_and_replaces_it_in_sql(tmp_path):
    from evalharness import store
    from evalharness.__main__ import build_agent
    from evalharness.golden import load_golden
    from evalharness.kb import load_kb
    from evalharness.runner import rescore_run, run_eval
    from evalharness.scoring import Scorer
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    scorer = Scorer(docs)
    for agent in ("rag", "no_rag"):
        fresh = run_eval(build_agent(agent, "v1", "mock", 4, docs), cases, scorer)
        again = rescore_run(fresh, cases, scorer)
        assert again.records == fresh.records                  # same answers, same scores
        assert {k: v for k, v in again.summary.items() if k != "rescored_at"} == fresh.summary
        assert "rescored_at" in again.summary
    with store.opened(tmp_path / "e.sqlite") as db:
        store.save_run_to_db(db, fresh)
        store.replace_run(db, again)
        assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM case_results").fetchone()[0] == len(cases)


def test_rescore_rejects_unknown_cases():
    from evalharness.runner import RunConfig, RunResult, rescore_run
    from evalharness.kb import load_kb
    from evalharness.scoring import Scorer
    run = RunResult(RunConfig("x", "rag", "v1", "mock", "m", 4, 1, "0", "t"),
                    [{"id": "zzz", "answer": "a", "latency_s": 0.1}], {})
    with pytest.raises(ValueError, match="zzz"):
        rescore_run(run, [], Scorer(load_kb()))


def test_grid_report_from_saved_runs_matches_a_fresh_grid(tmp_path):
    fresh = tmp_path / "fresh.md"
    assert main(["grid", "--out", str(tmp_path)]) == 0
    fresh.write_text((tmp_path / "grid-mock.md").read_text())
    assert main(["grid", "--from-saved", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "grid-mock.md").read_text() == fresh.read_text()
    with pytest.raises(FileNotFoundError):
        main(["grid", "--from-saved", "--backend", "local", "--out", str(tmp_path)])
