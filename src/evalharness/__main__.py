"""Command-line entry point.

    python -m evalharness run --agent rag --prompt v2 --backend mock
    python -m evalharness compare results/no_rag-v1-mock results/rag-v2-mock
    python -m evalharness grid --backend mock      # all 4 configs + grid.md
    python -m evalharness db import results        # load saved runs into SQLite
    python -m evalharness query scorecard          # run a named SQL query
    python -m evalharness judge results/rag-v2-mock --backend mock   # optional LLM judge
    python -m evalharness report --update-readme README.md   # report + charts from SQL
    python -m evalharness rescore                  # re-score saved answers after a scoring change
    python -m evalharness dashboard                # Streamlit dashboard on the same SQL

Every run is also saved to the SQLite database <out>/evals.sqlite, i.e.
results/evals.sqlite by default (--db to change it), which the SQL queries in src/evalharness/sql/ read.

Real models: --backend anthropic (ANTHROPIC_API_KEY), --backend openai
(OPENAI_API_KEY) or --backend local (an OpenAI-compatible server such as
Ollama at LOCAL_LLM_BASE_URL). Keys are read from the environment only.
"""

from __future__ import annotations

import argparse
import os
import sys

from pathlib import Path

from .agent import Agent
from .compare import compare_runs, render_comparison_md
from .golden import load_golden
from .kb import load_kb
from .models import BACKENDS, get_backend
from .remote import MissingAPIKey
from .prompts import PROMPTS, get_prompt
from .retrieval import BM25Retriever
from .runner import MOCK_NOTICE, load_run, rescore_run, run_eval, save_run
from .scoring import Scorer
from . import store


def build_agent(agent: str, prompt: str, backend: str, k: int, docs,
                model: str | None = None) -> Agent:
    retriever = BM25Retriever.from_kb(docs) if agent == "rag" else None
    return Agent(get_backend(backend, model=model), get_prompt(prompt), retriever=retriever, k=k)


def cmd_run(args: argparse.Namespace) -> int:
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    if args.limit:
        cases = cases[: args.limit]
    agent = build_agent(args.agent, args.prompt, args.backend, args.k, docs, args.model)
    result = run_eval(agent, cases, Scorer(docs), name=args.name)
    run_dir = save_run(result, args.out)
    db_path = args.db or Path(args.out) / "evals.sqlite"
    with store.opened(db_path) as db:
        run_id = store.save_run_to_db(db, result)
    s = result.summary
    print(f"{result.config.name}: accuracy {s['accuracy']:.1%}, hallucination "
          f"{s['hallucination_rate']:.1%}, refusal correctness {s['refusal_correctness']:.1%}, "
          f"latency p50 {s['latency_p50_s']:.2f}s / p95 {s['latency_p95_s']:.2f}s")
    print(f"saved to {run_dir} and {db_path} (run_id {run_id})")
    failures = quality_gate(s, args.min_accuracy, args.max_hallucination)
    for f in failures:
        print(f"QUALITY GATE FAILED: {f}", file=sys.stderr)
    return 1 if failures else 0


def quality_gate(summary: dict, min_accuracy: float | None,
                 max_hallucination: float | None) -> list[str]:
    """Release thresholds: an empty list means the run may ship."""
    failures = []
    if min_accuracy is not None and summary["accuracy"] < min_accuracy:
        failures.append(f"accuracy {summary['accuracy']:.1%} is below the minimum {min_accuracy:.1%}")
    if max_hallucination is not None and summary["hallucination_rate"] > max_hallucination:
        failures.append(f"hallucination rate {summary['hallucination_rate']:.1%} is above the "
                        f"maximum {max_hallucination:.1%}")
    return failures


def cmd_compare(args: argparse.Namespace) -> int:
    print(render_comparison_md(compare_runs(load_run(args.run_a), load_run(args.run_b))))
    return 0


#: The experiment grid: does retrieval help, does the grounded prompt help,
#: and what do they do together?
GRID = [("no_rag", "v1"), ("no_rag", "v2"), ("rag", "v1"), ("rag", "v2")]
GRID_COMPARISONS = [
    (("no_rag", "v1"), ("rag", "v1"), "Effect of adding retrieval (RAG)"),
    (("rag", "v1"), ("rag", "v2"), "Effect of the grounded prompt, with RAG"),
    (("no_rag", "v1"), ("rag", "v2"), "Baseline vs best configuration"),
]


def _with_ci(summary: dict, key: str) -> str:
    lo, hi = summary["ci"][key]
    return f"{summary[key]:.1%} [{lo:.0%}-{hi:.0%}]"


def run_grid(backend: str, k: int, out: Path | str, model: str | None = None,
             db_path: Path | str | None = None) -> str:
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    scorer = Scorer(docs)
    results = {}
    for agent_kind, prompt in GRID:
        result = run_eval(build_agent(agent_kind, prompt, backend, k, docs, model), cases, scorer)
        save_run(result, out)
        if db_path is not None:
            with store.opened(db_path) as db:
                store.save_run_to_db(db, result)
        results[(agent_kind, prompt)] = result
    return write_grid_report(results, backend, out)


def load_saved_grid(backend: str, out: Path | str) -> dict:
    """The four saved grid runs for a backend, e.g. results/rag-v2-local."""
    results = {}
    for agent_kind, prompt in GRID:
        run_dir = Path(out) / f"{agent_kind}-{prompt}-{backend}"
        if not (run_dir / "config.json").exists():
            raise FileNotFoundError(f"missing saved run {run_dir}; run the grid first")
        results[(agent_kind, prompt)] = load_run(run_dir)
    return results


def write_grid_report(results: dict, backend: str, out: Path | str) -> str:
    """Write grid-<backend>.md from the four runs of the grid; return the report."""
    first = next(iter(results.values()))
    k = next((r.config.k for r in results.values() if r.config.k is not None), None)
    models = sorted({r.config.model for r in results.values()})
    lines = ["# Experiment grid", ""]
    if backend == "mock":
        lines += [f"> {MOCK_NOTICE}", ""]
    lines += [f"{first.config.n_cases} golden cases, backend `{backend}` "
              f"(model {', '.join(f'`{m}`' for m in models)}), top-k {k} for RAG.", "",
              "| Config | Accuracy | Hallucination | Refusal correctness | False refusals "
              "| Retrieval recall | p50 | p95 |",
              "|---|---|---|---|---|---|---|---|"]
    for key, r in results.items():
        s = r.summary
        lines.append(
            f"| {r.config.name} | {_with_ci(s, 'accuracy')} | {_with_ci(s, 'hallucination_rate')} | "
            f"{_with_ci(s, 'refusal_correctness')} | {_with_ci(s, 'false_refusal_rate')} | "
            + (f"{s['retrieval_recall']:.1%}" if s["retrieval_recall"] is not None else "n/a")
            + f" | {s['latency_p50_s']:.2f}s | {s['latency_p95_s']:.2f}s |")
    lines += ["", "Rates show the value with its 95% Wilson interval in brackets. "
              "Whether a *difference* between two configurations is real is answered by the "
              "paired tests in the comparison sections below.",
              "", "Failure stages (incorrect cases by cause):", ""]
    for r in results.values():
        stages = r.summary["failure_stages"]
        lines.append(f"- {r.config.name}: " + (", ".join(
            f"{k.replace('_', ' ')} {v}" for k, v in stages.items()) or "none"))
    for a, b, title in GRID_COMPARISONS:
        lines += ["", f"# {title}", "",
                  render_comparison_md(compare_runs(results[a], results[b])).rstrip()]
    report = "\n".join(lines) + "\n"
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / f"grid-{backend}.md").write_text(report)
    return report


def cmd_grid(args: argparse.Namespace) -> int:
    if args.from_saved:
        report = write_grid_report(load_saved_grid(args.backend, args.out), args.backend, args.out)
    else:
        report = run_grid(args.backend, args.k, args.out, args.model,
                          db_path=args.db or Path(args.out) / "evals.sqlite")
    print(report.split("\n# ", 1)[0])
    print(f"full report: {Path(args.out) / f'grid-{args.backend}.md'}")
    return 0


def cmd_db_import(args: argparse.Namespace) -> int:
    args.db = args.db or Path(args.results_dir) / "evals.sqlite"
    with store.opened(args.db) as db:
        names = store.import_results_dir(db, args.results_dir)
        n_runs = db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    print(f"imported {len(names)} run folder(s) from {args.results_dir}: {', '.join(names) or '-'}")
    print(f"{args.db} now holds {n_runs} run(s)")
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    from .analysis import format_rates, to_markdown
    params = dict(p.split("=", 1) for p in args.param)
    with store.opened(args.db) as db:
        df = store.query_df(db, args.name, **params)
    if args.csv:
        print(df.to_csv(index=False), end="")
    else:
        print(to_markdown(format_rates(df)))
    return 0


def cmd_rescore(args: argparse.Namespace) -> int:
    """Re-score saved runs with the current scorer; no model calls."""
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    scorer = Scorer(docs)
    run_dirs = args.run_dirs or sorted(str(p.parent) for p in Path(args.out).glob("*/config.json"))
    db_path = args.db or Path(args.out) / "evals.sqlite"
    with store.opened(db_path) as db:
        for run_dir in run_dirs:
            before = load_run(run_dir)
            after = rescore_run(before, cases, scorer)
            save_run(after, Path(run_dir).parent)
            store.replace_run(db, after)
            b, a = before.summary, after.summary
            print(f"{after.config.name}: accuracy {b['accuracy']:.1%} -> {a['accuracy']:.1%}, "
                  f"hallucination {b['hallucination_rate']:.1%} -> {a['hallucination_rate']:.1%}")
    return 0


def cmd_judge(args: argparse.Namespace) -> int:
    from .judge import agreement_report, get_judge_backend, judge_run, save_judgements
    docs = load_kb()
    judge = get_judge_backend(args.backend, args.model)
    run_dirs = args.run_dirs or sorted(str(p.parent) for p in Path(args.out).glob("*/config.json"))
    db_path = args.db or Path(args.out) / "evals.sqlite"
    with store.opened(db_path) as db:
        for run_dir in run_dirs:
            result = load_run(run_dir)
            run_id = store.save_run_to_db(db, result)  # no-op if already stored
            judged = judge_run(judge, result, docs, swap=not args.no_swap, limit=args.limit)
            save_judgements(db, run_id, judge, judged)
            errors = sum(j.error is not None for j in judged)
            print(f"judged {len(judged)} case(s) of {result.config.name} with "
                  f"{judge.name}/{judge.model}" + (f" ({errors} unparseable)" if errors else ""))
        report = agreement_report(db, judge_model=judge.model)
    report_path = Path(args.out) / f"judge-{judge.name}.md"
    report_path.write_text(report)
    print(report.split("\nAccuracy is over", 1)[0])
    print(f"full report: {report_path}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from .report import build_report, charts_available, update_readme
    db_path = args.db or Path(args.out) / "evals.sqlite"
    with store.opened(db_path) as db:
        if not db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]:
            store.import_results_dir(db, args.out)
        _, sections = build_report(db, args.out)
    print(f"wrote {Path(args.out) / 'report.md'}"
          + (" and charts/" if charts_available() else " (install matplotlib for charts)"))
    if args.update_readme:
        names = update_readme(args.update_readme, sections)
        print(f"updated {args.update_readme} blocks: {', '.join(names) or 'none found'}")
    return 0


def dashboard_command(db: Path | str, results: str) -> list[str]:
    """The ``streamlit run`` command line that opens the dashboard."""
    app = Path(__file__).with_name("dashboard_app.py")
    return [sys.executable, "-m", "streamlit", "run", str(app), "--", "--db", str(db),
            "--results", results]


def cmd_dashboard(args: argparse.Namespace) -> int:
    import importlib.util
    import subprocess
    if importlib.util.find_spec("streamlit") is None or importlib.util.find_spec("plotly") is None:
        print("error: the dashboard needs streamlit and plotly: pip install -e '.[dashboard]'",
              file=sys.stderr)
        return 2
    db_path = args.db or Path(args.out) / "evals.sqlite"
    with store.opened(db_path) as db:
        imported = store.import_results_dir(db, args.out)
    print(f"{len(imported)} run folder(s) in {db_path}; starting Streamlit")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(
        filter(None, [str(Path(__file__).resolve().parents[1]), os.environ.get("PYTHONPATH")]))}
    return subprocess.call(dashboard_command(db_path, args.out), env=env)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evalharness", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="evaluate one configuration on the golden set")
    run.add_argument("--agent", choices=["rag", "no_rag"], default="rag")
    run.add_argument("--prompt", choices=sorted(PROMPTS), default="v2")
    run.add_argument("--backend", choices=BACKENDS, default="mock",
                     help="mock (offline), anthropic, openai, or local (OpenAI-compatible server)")
    run.add_argument("--model", help="model name for the backend (default: backend's default)")
    run.add_argument("--k", type=int, default=4, help="chunks retrieved per question (rag only)")
    run.add_argument("--name", help="run folder name (default: <agent>-<prompt>-<backend>)")
    run.add_argument("--out", default="results", help="results directory")
    run.add_argument("--limit", type=int, help="only run the first N cases (smoke tests)")
    run.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    run.add_argument("--min-accuracy", type=float, metavar="RATE",
                     help="exit 1 if accuracy is below RATE (0-1); used as the CI quality gate")
    run.add_argument("--max-hallucination", type=float, metavar="RATE",
                     help="exit 1 if the hallucination rate is above RATE (0-1)")
    run.set_defaults(func=cmd_run)

    cmp_ = sub.add_parser("compare", help="compare two saved runs case by case")
    cmp_.add_argument("run_a", help="baseline run folder")
    cmp_.add_argument("run_b", help="candidate run folder")
    cmp_.set_defaults(func=cmd_compare)

    grid = sub.add_parser("grid", help="run {no_rag, rag} x {v1, v2} and write a comparison report")
    grid.add_argument("--backend", choices=BACKENDS, default="mock")
    grid.add_argument("--model")
    grid.add_argument("--k", type=int, default=4)
    grid.add_argument("--out", default="results")
    grid.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    grid.add_argument("--from-saved", action="store_true",
                      help="rebuild grid-<backend>.md from saved runs without calling the model")
    grid.set_defaults(func=cmd_grid)

    dbp = sub.add_parser("db", help="manage the SQLite results database")
    dbsub = dbp.add_subparsers(dest="db_command", required=True)
    imp = dbsub.add_parser("import", help="load saved run folders into the database")
    imp.add_argument("results_dir", nargs="?", default="results")
    imp.add_argument("--db", help="default: <results_dir>/evals.sqlite")
    imp.set_defaults(func=cmd_db_import)

    q = sub.add_parser("query", help="run a named SQL query: " + ", ".join(store.named_queries()))
    q.add_argument("name", choices=store.named_queries())
    q.add_argument("--param", action="append", default=[], metavar="KEY=VALUE",
                   help="query parameter, e.g. --param run_a=rag-v1-mock")
    q.add_argument("--csv", action="store_true", help="print CSV instead of a Markdown table")
    q.add_argument("--db", default=str(store.DEFAULT_DB))
    q.set_defaults(func=cmd_query)

    rs = sub.add_parser("rescore", help="re-score saved runs with the current scorer (no model calls)")
    rs.add_argument("run_dirs", nargs="*", help="run folders (default: every run in --out)")
    rs.add_argument("--out", default="results")
    rs.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    rs.set_defaults(func=cmd_rescore)

    jd = sub.add_parser("judge", help="grade saved runs with an LLM judge and compare it to the rules")
    jd.add_argument("run_dirs", nargs="*", help="run folders (default: every run in --out)")
    jd.add_argument("--backend", choices=BACKENDS, default="mock",
                    help="judge backend; ideally a different model from the one under test")
    jd.add_argument("--model", help="judge model name (default: backend's default)")
    jd.add_argument("--no-swap", action="store_true",
                    help="judge each case once instead of in both presentation orders")
    jd.add_argument("--limit", type=int, help="only judge the first N cases of each run")
    jd.add_argument("--out", default="results")
    jd.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    jd.set_defaults(func=cmd_judge)

    rp = sub.add_parser("report", help="build results/report.md and charts from the SQL database")
    rp.add_argument("--out", default="results")
    rp.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    rp.add_argument("--update-readme", metavar="README",
                    help="also refresh the <!-- report:NAME --> blocks in this file")
    rp.set_defaults(func=cmd_report)

    dash = sub.add_parser("dashboard", help="open the Streamlit results dashboard (needs .[dashboard])")
    dash.add_argument("--out", default="results", help="results directory to import on start")
    dash.add_argument("--db", help="SQLite results database (default: <out>/evals.sqlite)")
    dash.set_defaults(func=cmd_dashboard)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except MissingAPIKey as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
