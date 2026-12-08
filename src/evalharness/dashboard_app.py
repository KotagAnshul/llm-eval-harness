"""Streamlit results dashboard.

    python -m evalharness dashboard            # imports results/ and opens the app
    streamlit run src/evalharness/dashboard_app.py -- --db results/evals.sqlite

Four tabs, each answering one question a reviewer asks:

* **Scorecard**: how does each configuration do, with 95% intervals?
* **Compare**: is configuration B really better than A, and which cases moved?
* **By question type**: where is each configuration weak?
* **Case browser**: what did the assistant actually say on a given question?

All numbers come from ``dashboard_data``, which runs the named SQL queries in
``sql/``; this file only arranges them on the page.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

try:
    from evalharness import dashboard_data as dd
except ImportError:  # run as a plain script from a source checkout
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from evalharness import dashboard_data as dd

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Same colour-blind-checked categorical slots as the report charts.
SERIES = ["#257de0", "#f47230", "#00b894"]
CATEGORY_LABELS = {"single_doc": "Single-document", "multi_doc": "Multi-document",
                   "unanswerable": "Unanswerable (should refuse)"}
LOWER_IS_BETTER = {"hallucination_rate", "false_refusal_rate"}


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Options after ``--`` on the streamlit command line, or env vars."""
    p = argparse.ArgumentParser()
    p.add_argument("--db", default=os.environ.get("EVALHARNESS_DB", "results/evals.sqlite"))
    p.add_argument("--results", default=os.environ.get("EVALHARNESS_RESULTS", "results"),
                   help="run folders to import on start ('' to skip)")
    return p.parse_known_args(argv)[0]


def pct(v) -> str:
    return "n/a" if pd.isna(v) else f"{100 * v:.1f}%"


def rate_chart(df: pd.DataFrame, metric: str, title: str) -> go.Figure:
    """Horizontal bars with 95% interval whiskers, one bar per configuration."""
    fig = go.Figure(go.Bar(
        x=df[metric] * 100, y=df["configuration"], orientation="h",
        marker_color=SERIES[1] if metric in LOWER_IS_BETTER else SERIES[0],
        error_x=dict(type="data", symmetric=False,
                     array=(df[metric + "_hi"] - df[metric]) * 100,
                     arrayminus=(df[metric] - df[metric + "_lo"]) * 100,
                     color="#666666", thickness=1.2),
        hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    fig.update_layout(title=title, xaxis=dict(range=[0, 100], ticksuffix="%"),
                      yaxis=dict(autorange="reversed"), height=90 + 42 * len(df),
                      margin=dict(l=10, r=10, t=50, b=10))
    return fig


def tab_scorecard(db: sqlite3.Connection, backends: list[str]) -> None:
    df = dd.scorecard_table(db, backends)
    if df.empty:
        st.info("No runs for the selected backends.")
        return
    st.caption("Latest run of each configuration. Brackets and whiskers are 95% Wilson "
               "intervals: with 74 questions, differences inside them may be noise.")
    table = pd.DataFrame({
        "Configuration": df["configuration"],
        "Accuracy": [f"{pct(v)} [{100*lo:.0f}-{100*hi:.0f}]" for v, lo, hi in
                     zip(df.accuracy, df.accuracy_lo, df.accuracy_hi)],
        "Hallucination rate": [f"{pct(v)} [{100*lo:.0f}-{100*hi:.0f}]" for v, lo, hi in
                               zip(df.hallucination_rate, df.hallucination_rate_lo,
                                   df.hallucination_rate_hi)],
        "Refusal correctness": df["refusal_correctness"].map(pct),
        "False refusals": df["false_refusal_rate"].map(pct),
        "Retrieval recall": df["retrieval_recall"].map(pct),
        "Latency p50 / p95": [f"{a:.2f}s / {b:.2f}s" for a, b in
                              zip(df.latency_p50_s, df.latency_p95_s)],
    })
    st.dataframe(table, hide_index=True, width="stretch")
    left, right = st.columns(2)
    left.plotly_chart(rate_chart(df, "accuracy", "Accuracy on answerable questions (higher is better)"),
                      width="stretch")
    right.plotly_chart(rate_chart(df, "hallucination_rate", "Hallucination rate (lower is better)"),
                       width="stretch")


def tab_compare(db: sqlite3.Connection, configs: pd.DataFrame) -> None:
    labels = dict(zip(configs["name"], configs["configuration"]))
    names = list(configs["name"])
    if len(names) < 2:
        st.info("Need at least two configurations to compare.")
        return
    c1, c2 = st.columns(2)
    backend = dict(zip(configs["name"], configs["backend"]))
    run_a = c1.selectbox("Before (A)", names, index=0, format_func=labels.get)
    same = [i for i, n in enumerate(names) if backend[n] == backend[run_a] and n != run_a]
    run_b = c2.selectbox("After (B)", names, index=same[-1] if same else len(names) - 1,
                         format_func=labels.get)
    if run_a == run_b:
        st.warning("Pick two different configurations.")
        return
    if backend[run_a] != backend[run_b]:
        st.warning("A and B use different model backends, so this difference mixes the model "
                   "change with the configuration change.")
    try:
        tests = dd.paired_tests(db, run_a, run_b)
    except ValueError as e:
        st.error(str(e))
        return

    cols = st.columns(len(tests))
    for col, (_, t) in zip(cols, tests.iterrows()):
        # "inverse" colours a fall green: right for metrics where lower is better.
        col.metric(t.metric, pct(t.rate_b), f"{100 * t.change:+.1f} pts",
                   delta_color="inverse" if t.key in LOWER_IS_BETTER else "normal")
        col.caption(t.verdict)

    st.markdown("**Is the difference real?** Paired test on the same questions: 95% interval "
                "on the change and an exact McNemar p-value, from the questions the two "
                "configurations score differently.")
    st.dataframe(pd.DataFrame({
        "Metric": tests["metric"],
        "Change": [f"{100 * v:+.1f} pts" for v in tests["change"]],
        "95% interval": [f"{100*a:+.1f} to {100*b:+.1f} pts" for a, b in
                         zip(tests.ci_lo, tests.ci_hi)],
        "Only A / only B": [f"{a} / {b}" for a, b in zip(tests.only_a, tests.only_b)],
        "p-value": ["<0.001" if p < 0.001 else f"{p:.3f}" for p in tests["p_value"]],
        "Verdict": tests["verdict"],
    }), hide_index=True, width="stretch")

    flips = dd.case_flips(db, run_a, run_b)
    fixed, broken = flips[flips["change"] == "fixed"], flips[flips["change"] == "broken"]
    st.markdown(f"**Questions that moved:** {len(fixed)} fixed (wrong → right), "
                f"{len(broken)} broken (right → wrong).")
    for title, part in (("Broken", broken), ("Fixed", fixed)):
        if part.empty:
            continue
        with st.expander(f"{title} ({len(part)})", expanded=title == "Broken"):
            st.dataframe(part[["case_id", "category", "question", "answer_a", "answer_b"]]
                         .rename(columns={"answer_a": "Answer (A)", "answer_b": "Answer (B)"}),
                         hide_index=True, width="stretch")


def tab_categories(db: sqlite3.Connection, configs: pd.DataFrame) -> None:
    labels = dict(zip(configs["name"], configs["configuration"]))
    cats = dd.category_table(db, list(configs["name"]))
    metric = st.radio("Metric", ["correct", "hallucination_rate"], horizontal=True,
                      format_func={"correct": "Share correct",
                                   "hallucination_rate": "Hallucination rate"}.get)
    fig = go.Figure()
    for i, (cat, part) in enumerate(cats.groupby("category", sort=False)):
        fig.add_bar(name=CATEGORY_LABELS.get(cat, cat), x=part["name"].map(labels),
                    y=part[metric] * 100, marker_color=SERIES[i % len(SERIES)],
                    hovertemplate="%{x}: %{y:.1f}%<extra>" + CATEGORY_LABELS.get(cat, cat)
                    + "</extra>")
    fig.update_layout(barmode="group", yaxis=dict(range=[0, 100], ticksuffix="%"),
                      legend=dict(orientation="h", y=1.12), margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("For unanswerable questions, 'correct' means the assistant declined and "
               "pointed to a human instead of inventing an answer.")
    wide = cats.pivot(index="name", columns="category", values=metric)
    wide = wide[[c for c in CATEGORY_LABELS if c in wide.columns]]
    wide.index = wide.index.map(labels).rename("Configuration")
    st.dataframe(wide.rename(columns=CATEGORY_LABELS).map(pct), width="stretch")


def tab_cases(db: sqlite3.Connection, configs: pd.DataFrame) -> None:
    labels = dict(zip(configs["name"], configs["configuration"]))
    c1, c2, c3 = st.columns([2, 1, 2])
    run = c1.selectbox("Configuration", list(configs["name"]), format_func=labels.get,
                       key="case_run")
    only = c2.selectbox("Show", ["all", "wrong", "hallucinated", "correct"])
    search = c3.text_input("Search questions or ids")
    cats = st.multiselect("Question types", list(CATEGORY_LABELS),
                          format_func=CATEGORY_LABELS.get)
    df = dd.case_table(db, run, cats or None, only, search)
    st.caption(f"{len(df)} question(s)")
    if df.empty:
        return
    st.dataframe(pd.DataFrame({
        "id": df["case_id"], "type": df["category"], "question": df["question"],
        "correct": df["correct"].astype(bool), "hallucinated": df["hallucinated"].astype(bool),
        "failure stage": df["failure_stage"].fillna(""),
        "latency (s)": df["latency_s"].round(2),
    }), hide_index=True, width="stretch")
    pick = st.selectbox("Open a question", list(df["case_id"]),
                        format_func=lambda i: f"{i}: {df.set_index('case_id').at[i, 'question']}")
    row = df.set_index("case_id").loc[pick]
    st.markdown(f"**Question:** {row['question']}")
    a, b = st.columns(2)
    a.markdown("**Assistant's answer**")
    a.info(row["answer"])
    b.markdown("**Expected answer**")
    b.success(row["expected_answer"])
    st.markdown(
        f"Correct: **{'yes' if row['correct'] else 'no'}** · Hallucinated: "
        f"**{'yes' if row['hallucinated'] else 'no'}** · Fact coverage: "
        f"**{pct(row['fact_coverage'])}** · Failure stage: **{row['failure_stage'] or 'none'}**")
    if row["missing_facts"]:
        st.markdown("Missing facts: " + ", ".join(f"`{f}`" for f in row["missing_facts"]))
    if row["unsupported_claims"]:
        st.markdown("Unsupported claims: " + ", ".join(f"`{c}`" for c in row["unsupported_claims"]))
    st.markdown("Source documents: " + (", ".join(row["source_docs"]) or "none (should refuse)")
                + " · Retrieved: " + (", ".join(row["retrieved_docs"]) or "no retrieval"))


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    st.set_page_config(page_title="LLM eval dashboard", layout="wide")
    st.title("Quillbase assistant: evaluation results")
    run_names = dd.load_database(args.db, args.results or None)
    if not run_names:
        st.warning(f"No runs in {args.db}. Run `python -m evalharness grid --backend mock` first.")
        return
    db = sqlite3.connect(args.db)
    try:
        all_configs = dd.configurations(db)
        backends = sorted(all_configs["backend"].unique())
        chosen = st.sidebar.multiselect("Model backends", backends, default=backends)
        st.sidebar.caption(f"Database: `{args.db}`")
        configs = all_configs[all_configs["backend"].isin(chosen)].reset_index(drop=True)
        if "mock" in chosen:
            st.info(dd.MOCK_NOTICE if chosen == ["mock"] else
                    "Rows marked (mock) come from the offline mock backend, a deterministic "
                    "simulated model used to demonstrate the harness; they do not measure a "
                    "real LLM. Other rows are named by the real model that produced them. Untick it in the sidebar to see real-model runs only.")
        if configs.empty:
            st.warning("Select at least one backend.")
            return
        t1, t2, t3, t4 = st.tabs(["Scorecard", "Compare", "By question type", "Case browser"])
        with t1:
            tab_scorecard(db, chosen)
        with t2:
            tab_compare(db, configs)
        with t3:
            tab_categories(db, configs)
        with t4:
            tab_cases(db, configs)
    finally:
        db.close()


if __name__ == "__main__":
    main()
