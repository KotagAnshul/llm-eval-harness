"""SQL results store: every eval run and every per-case result in SQLite.

Why a database and not only the JSON folders? Questions such as "which
cases fail in every configuration?", "what flipped between yesterday's run
and today's?" or "is accuracy drifting over the last ten runs?" are one
short SQL query each over a ``case_results`` table, and the same queries
feed the pandas tables, the report and the dashboard. SQLite ships with
Python, so there is no server to run.

    db = connect("results/evals.sqlite")
    save_run_to_db(db, result)                  # done automatically by `run`
    df = query_df(db, "scorecard")              # pandas DataFrame
    df = query_df(db, "case_flips", run_a="rag-v1-mock", run_b="rag-v2-mock")

The named queries live in ``src/evalharness/sql/<name>.sql`` so they can be
read, reviewed and run on their own (``sqlite3 results/evals.sqlite <
src/evalharness/sql/scorecard.sql``).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .runner import RunResult, load_run

SQL_DIR = Path(__file__).parent / "sql"
DEFAULT_DB = Path("results") / "evals.sqlite"

_CASE_COLUMNS = [
    "case_id", "category", "question", "answer", "expected_answer", "should_refuse",
    "refused", "correct", "hallucinated", "fact_coverage", "latency_s", "input_tokens",
    "output_tokens", "retrieval_hit", "retrieval_recall", "reciprocal_rank", "failure_stage",
    "source_docs", "retrieved_docs", "missing_facts", "unsupported_claims",
]
_JSON_COLUMNS = {"source_docs", "retrieved_docs", "missing_facts", "unsupported_claims"}


def named_queries() -> list[str]:
    return sorted(p.stem for p in SQL_DIR.glob("*.sql") if p.stem != "schema")


def load_sql(name: str) -> str:
    path = SQL_DIR / f"{name}.sql"
    if not path.exists():
        raise KeyError(f"unknown query {name!r}; available: {', '.join(named_queries())}")
    return path.read_text()


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open (creating if needed) the results database with the schema applied."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path))
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(load_sql("schema"))
    return db


@contextmanager
def opened(path: Path | str = DEFAULT_DB):
    """``with opened(path) as db:`` connect, and always close afterwards."""
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def _case_row(run_id: int, record: dict) -> tuple:
    row = {"case_id": record["id"], **record}
    values = []
    for col in _CASE_COLUMNS:
        v = row.get(col)
        if col in _JSON_COLUMNS:
            v = json.dumps(v if v is not None else [])
        elif isinstance(v, bool):
            v = int(v)
        values.append(v)
    return (run_id, *values)


def save_run_to_db(db: sqlite3.Connection, result: RunResult) -> int:
    """Insert a run and its case rows; returns the run_id.

    A run is identified by (name, created_at), so importing the same saved
    run twice does not duplicate it.
    """
    c, s = result.config, result.summary
    existing = db.execute("SELECT run_id FROM runs WHERE name = ? AND created_at = ?",
                          (c.name, c.created_at)).fetchone()
    if existing:
        return existing[0]
    with db:
        cur = db.execute(
            "INSERT INTO runs (name, agent, prompt, backend, model, k, n_cases, harness_version,"
            " created_at, latency_p50_s, latency_p95_s, cost_usd, summary_json)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (c.name, c.agent, c.prompt, c.backend, c.model, c.k, c.n_cases, c.harness_version,
             c.created_at, s.get("latency_p50_s"), s.get("latency_p95_s"), s.get("cost_usd"),
             json.dumps(s)))
        run_id = cur.lastrowid
        placeholders = ", ".join("?" * (len(_CASE_COLUMNS) + 1))
        db.executemany(
            f"INSERT INTO case_results (run_id, {', '.join(_CASE_COLUMNS)}) VALUES ({placeholders})",
            [_case_row(run_id, r) for r in result.records])
    return run_id


def replace_run(db: sqlite3.Connection, result: RunResult) -> int:
    """Store a re-scored run in place of the stored copy (same name and timestamp).

    Judge verdicts on the old copy are removed with it (they are tied to the
    old rule labels); re-run ``judge`` to grade it again.
    """
    with db:
        db.execute("DELETE FROM runs WHERE name = ? AND created_at = ?",
                   (result.config.name, result.config.created_at))
    return save_run_to_db(db, result)


def import_results_dir(db: sqlite3.Connection, results_dir: Path | str) -> list[str]:
    """Load every saved run folder (one with a config.json) into the database."""
    imported = []
    for config in sorted(Path(results_dir).glob("*/config.json")):
        result = load_run(config.parent)
        save_run_to_db(db, result)
        imported.append(result.config.name)
    return imported


def query_df(db: sqlite3.Connection, name: str, **params):
    """Run a named query from ``sql/`` and return a pandas DataFrame."""
    import pandas as pd
    return pd.read_sql_query(load_sql(name), db, params=params or None)
