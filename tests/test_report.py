"""The results report and README tables are generated from SQL and must
match the Python scorer, intervals included."""

import pytest

from evalharness import store
from evalharness.__main__ import GRID, build_agent, main
from evalharness.golden import load_golden
from evalharness.kb import load_kb
from evalharness.report import build_report, build_sections, headline, update_readme
from evalharness.runner import run_eval
from evalharness.scoring import Scorer


@pytest.fixture(scope="module")
def grid():
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    results = {f"{a}-{p}-mock": run_eval(build_agent(a, p, "mock", 4, docs), cases, Scorer(docs))
               for a, p in GRID}
    db = store.connect(":memory:")
    for r in results.values():
        store.save_run_to_db(db, r)
    yield db, results
    db.close()


def test_headline_rates_and_intervals_match_python(grid):
    db, results = grid
    df = headline(db).set_index("name")
    for name, result in results.items():
        s = result.summary
        for metric in ("accuracy", "hallucination_rate", "refusal_correctness", "false_refusal_rate"):
            assert df.loc[name, metric] == pytest.approx(s[metric], abs=5e-5)
            lo, hi = s["ci"][metric]
            assert df.loc[name, metric + "_lo"] == pytest.approx(lo, abs=5e-5)
            assert df.loc[name, metric + "_hi"] == pytest.approx(hi, abs=5e-5)
    assert list(df["configuration"]) == ["No retrieval, prompt v1", "No retrieval, prompt v2",
                                         "RAG, prompt v1", "RAG, prompt v2"]


def test_sections(grid):
    db, _ = grid
    sec = build_sections(db)
    assert "| RAG, prompt v2 | 82.0% [71-90] | 9.5% [5-18] |" in sec["headline"]
    assert "Retrieval recall@4" in sec["headline"]
    assert sec["categories"].splitlines()[0] == (
        "| Configuration | Single-document | Multi-document | Unanswerable (refused) |")
    assert "fail in every configuration" in sec["hardest"]
    assert "judge" not in sec  # no judge verdicts stored


def test_update_readme_only_touches_marked_blocks(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("intro\n<!-- report:headline -->\nold table\n<!-- /report:headline -->\n"
                      "middle\n<!-- report:other -->\nkeep me\n<!-- /report:other -->\nend\n")
    assert update_readme(readme, {"headline": "| new |", "missing": "x"}) == ["headline"]
    text = readme.read_text()
    assert "| new |" in text and "old table" not in text
    assert "keep me" in text and text.startswith("intro\n") and text.endswith("end\n")
    update_readme(readme, {"headline": "| new |"})  # idempotent
    assert readme.read_text() == text


def test_build_report_writes_markdown_and_charts(grid, tmp_path):
    pytest.importorskip("matplotlib")
    db, _ = grid
    report, _ = build_report(db, tmp_path)
    assert (tmp_path / "report.md").read_text() == report
    assert "mock" in report and "## Hardest questions" in report
    for chart in ("headline.png", "categories.png"):
        assert (tmp_path / "charts" / chart).stat().st_size > 10_000


def test_report_cli_imports_runs_when_db_is_empty(tmp_path, capsys):
    assert main(["run", "--out", str(tmp_path), "--limit", "8"]) == 0
    (tmp_path / "evals.sqlite").unlink()
    readme = tmp_path / "README.md"
    readme.write_text("<!-- report:headline -->\n<!-- /report:headline -->\n")
    assert main(["report", "--out", str(tmp_path), "--update-readme", str(readme)]) == 0
    assert "RAG, prompt v2" in readme.read_text()
    assert "updated" in capsys.readouterr().out
