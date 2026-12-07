"""Data layer for the Streamlit dashboard: SQL in, pandas DataFrames out.

The dashboard (``dashboard_app.py``) only lays things out on the page; every
number it shows comes from a function here, and every function here starts
from a named SQL query in ``sql/``. Keeping the two apart means the numbers
are unit-tested without a browser, and the dashboard can never disagree with
the Markdown report, because both read the same queries.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from .compare import PAIRED_METRICS
from .report import CATEGORY_ORDER, RATES, headline
from .runner import MOCK_NOTICE
from .stats import paired_compare
from .store import import_results_dir, opened, query_df

__all__ = ["MOCK_NOTICE", "load_database", "configurations", "scorecard_table", "category_table",
           "paired_tests", "verdict", "case_table", "case_flips"]


def load_database(db_path: Path | str, results_dir: Path | str | None = None) -> list[str]:
    """Make sure the database holds every saved run folder; return run names.

    Importing is idempotent (a run is keyed by name and timestamp), so the
    dashboard can call this on every start and pick up new run folders.
    """
    with opened(db_path) as db:
        if results_dir is not None and Path(results_dir).exists():
            import_results_dir(db, results_dir)
        return [r[0] for r in db.execute("SELECT name FROM latest_runs ORDER BY name")]


def configurations(db: sqlite3.Connection) -> pd.DataFrame:
    """Latest run of each configuration with a readable label, headline order."""
    df = headline(db)
    return df[["name", "configuration", "agent", "prompt", "backend"]].reset_index(drop=True)


def scorecard_table(db: sqlite3.Connection, backends: list[str] | None = None) -> pd.DataFrame:
    """Headline rates (as fractions) with 95% interval bounds, one row per configuration."""
    df = headline(db)
    if backends:
        df = df[df["backend"].isin(backends)]
    cols = ["configuration", "name", "backend", "n_cases"]
    for col, _, _ in RATES:
        cols += [col, col + "_lo", col + "_hi"]
    cols += ["retrieval_recall", "latency_p50_s", "latency_p95_s"]
    return df[cols].reset_index(drop=True)


def category_table(db: sqlite3.Connection, names: list[str] | None = None) -> pd.DataFrame:
    """Long table: share correct and hallucination rate per (configuration, category)."""
    df = query_df(db, "by_category")
    if names is not None:
        df = df[df["name"].isin(names)]
    order = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    df = df.assign(_o=df["category"].map(lambda c: order.get(c, len(order))))
    return df.sort_values(["name", "_o"]).drop(columns="_o").reset_index(drop=True)


def paired_tests(db: sqlite3.Connection, run_a: str, run_b: str) -> pd.DataFrame:
    """Is the difference between two configurations real? One row per metric.

    Same test as ``compare``: a paired bootstrap 95% interval on the change
    and an exact McNemar p-value, both from the cases the two runs score
    differently. Raises ValueError if the runs were made on different cases.
    """
    pairs = query_df(db, "paired_cases", run_a=run_a, run_b=run_b)
    n_a, n_b = (db.execute("SELECT n_cases FROM latest_runs WHERE name = ?", (n,)).fetchone()
                for n in (run_a, run_b))
    if n_a is None or n_b is None:
        raise ValueError(f"unknown configuration: {run_a if n_a is None else run_b}")
    if not (len(pairs) == n_a[0] == n_b[0]):
        raise ValueError("runs were made on different test cases; compare like with like")

    flags = {
        "accuracy": ("correct_a", "correct_b"),
        "hallucination_rate": ("hallucinated_a", "hallucinated_b"),
        "false_refusal_rate": ("refused_a", "refused_b"),
    }
    pairs = pairs.assign(refusal_ok_a=pairs["refused_a"] == pairs["should_refuse"],
                         refusal_ok_b=pairs["refused_b"] == pairs["should_refuse"])
    flags["refusal_correctness"] = ("refusal_ok_a", "refusal_ok_b")

    rows = []
    for key, label, higher_better, subset, _ in PAIRED_METRICS:
        sub = pairs if subset == "all" else pairs[pairs["should_refuse"] == 0]
        col_a, col_b = flags[key]
        r = paired_compare(key, sub[col_a].astype(bool).tolist(), sub[col_b].astype(bool).tolist())
        rows.append({"metric": label, "key": key, "n": r.n, "rate_a": r.rate_a,
                     "rate_b": r.rate_b, "change": r.diff, "ci_lo": r.ci[0], "ci_hi": r.ci[1],
                     "only_a": r.a_only, "only_b": r.b_only, "p_value": r.p_value,
                     "verdict": verdict(r.diff, r.p_value, higher_better)})
    return pd.DataFrame(rows)


def verdict(change: float, p_value: float, higher_better: bool) -> str:
    """Plain-English reading of a paired test, matching the comparison report."""
    if p_value >= 0.05 or change == 0:
        return "could be noise"
    better = (change > 0) == higher_better
    return "real improvement" if better else "real regression"


def _decode(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for col in cols:
        df[col] = df[col].map(lambda v: json.loads(v) if isinstance(v, str) else [])
    return df


def case_table(db: sqlite3.Connection, run: str, categories: list[str] | None = None,
               only: str = "all", search: str = "") -> pd.DataFrame:
    """Per-case results for one configuration, filtered for the case browser.

    ``only`` is one of "all", "wrong", "hallucinated" or "correct".
    """
    df = query_df(db, "run_cases", run=run)
    df = _decode(df, ["source_docs", "retrieved_docs", "missing_facts", "unsupported_claims"])
    if categories:
        df = df[df["category"].isin(categories)]
    if only == "wrong":
        df = df[df["correct"] == 0]
    elif only == "hallucinated":
        df = df[df["hallucinated"] == 1]
    elif only == "correct":
        df = df[df["correct"] == 1]
    elif only != "all":
        raise ValueError(f"unknown filter {only!r}")
    if search:
        s = search.lower()
        df = df[df["question"].str.lower().str.contains(s, regex=False)
                | df["case_id"].str.lower().str.contains(s, regex=False)]
    return df.reset_index(drop=True)


def case_flips(db: sqlite3.Connection, run_a: str, run_b: str) -> pd.DataFrame:
    """Cases fixed or broken going from configuration A to B."""
    return query_df(db, "case_flips", run_a=run_a, run_b=run_b)
