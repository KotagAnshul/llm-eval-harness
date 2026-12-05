"""pandas helpers that turn SQL query results into readable tables.

The SQL does the counting; pandas does the shaping (pivoting categories into
columns, formatting rates as percentages) and the Markdown rendering used in
reports and the CLI.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from .store import query_df

#: Columns holding fractions in [0, 1], shown as percentages.
RATE_COLUMNS = {
    "accuracy", "hallucination_rate", "refusal_correctness", "correct_refusal_rate",
    "false_refusal_rate", "retrieval_recall", "correct",
}


def format_rates(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of ``df`` with rate columns as '83.6%' and seconds as '1.52s'."""
    out = df.copy()
    for col in out.columns:
        if col in RATE_COLUMNS:
            out[col] = out[col].map(lambda v: "n/a" if pd.isna(v) else f"{100 * v:.1f}%")
        elif col.endswith("_s"):
            out[col] = out[col].map(lambda v: "n/a" if pd.isna(v) else f"{v:.2f}s")
    return out


def to_markdown(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub Markdown table (no extra dependencies)."""
    if df.empty:
        return "_(no rows)_"
    cols = [str(c) for c in df.columns]

    def cell(v) -> str:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return ""
        return str(v).replace("|", "\\|").replace("\n", " ")

    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def scorecard(db: sqlite3.Connection) -> pd.DataFrame:
    """One row per configuration (latest run): the headline metrics."""
    cols = ["name", "accuracy", "hallucination_rate", "refusal_correctness",
            "false_refusal_rate", "retrieval_recall", "latency_p50_s", "latency_p95_s"]
    return query_df(db, "scorecard")[cols]


def category_matrix(db: sqlite3.Connection, metric: str = "correct") -> pd.DataFrame:
    """Configurations as rows, question categories as columns."""
    df = query_df(db, "by_category")
    wide = df.pivot(index="name", columns="category", values=metric)
    wide.columns.name = None
    return wide.reset_index()


def failure_matrix(db: sqlite3.Connection) -> pd.DataFrame:
    """Count of wrong answers per configuration and failure stage."""
    df = query_df(db, "failure_stages")
    if df.empty:
        return df
    wide = df.pivot(index="name", columns="failure_stage", values="n_cases").fillna(0).astype(int)
    wide.columns.name = None
    return wide.reset_index()
