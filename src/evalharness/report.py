"""Results report built from the SQL results database.

Everything here starts from a named SQL query, is shaped with pandas, and
ends up as Markdown tables and PNG charts:

    python -m evalharness report                      # results/report.md + results/charts/
    python -m evalharness report --update-readme README.md

``--update-readme`` rewrites only the blocks between marker comments such as
``<!-- report:headline -->`` and ``<!-- /report:headline -->``, so the numbers
in the README always come from the same queries as the report and are never
copied by hand.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

from .analysis import category_matrix, failure_matrix, to_markdown
from .runner import MOCK_NOTICE
from .stats import wilson_interval
from .store import query_df

#: (column in the report, numerator, denominator) for each headline rate.
RATES = [
    ("accuracy", "n_correct", "n_answerable"),
    ("hallucination_rate", "n_hallucinated", "n_cases"),
    ("refusal_correctness", "n_refusal_ok", "n_cases"),
    ("false_refusal_rate", "n_false_refusals", "n_answerable"),
]

# Chart colours: categorical slots 1-3 of a colour-blind-checked palette,
# with neutral inks for text and gridlines.
SERIES = ["#257de0", "#f47230", "#00b894"]
INK, INK_MUTED, GRID = "#191919", "#666666", "#e5e5e5"


def config_label(row) -> str:
    """'RAG, prompt v2' style name a non-technical reader can follow."""
    base = "RAG" if row["agent"] == "rag" else "No retrieval"
    return f"{base}, prompt {row['prompt']}"


def headline(db: sqlite3.Connection) -> pd.DataFrame:
    """One row per configuration: each rate with its 95% Wilson interval."""
    df = query_df(db, "headline_counts")
    for col, k, n in RATES:
        df[col] = df[k] / df[n]
        bounds = [wilson_interval(int(a), int(b)) for a, b in zip(df[k], df[n])]
        df[col + "_lo"] = [b[0] for b in bounds]
        df[col + "_hi"] = [b[1] for b in bounds]
    labels = df.apply(config_label, axis=1)
    if df["backend"].nunique() > 1:
        # Real models are named by model ("llama3.2"); the simulated one stays "mock".
        who = df["backend"].where(df["backend"] == "mock", df["model"])
        labels = labels + " (" + who + ")"
    df.insert(0, "configuration", labels)
    return df


def _rate_ci(v: float, lo: float, hi: float) -> str:
    return f"{100 * v:.1f}% [{100 * lo:.0f}-{100 * hi:.0f}]"


def headline_markdown(df: pd.DataFrame) -> str:
    k = df["k"].dropna()
    recall_head = f"Retrieval recall@{int(k.iloc[0])}" if len(k) else "Retrieval recall"
    rows = []
    for _, r in df.iterrows():
        rows.append({
            "Configuration": r["configuration"],
            "Accuracy": _rate_ci(r.accuracy, r.accuracy_lo, r.accuracy_hi),
            "Hallucination rate": _rate_ci(r.hallucination_rate, r.hallucination_rate_lo,
                                           r.hallucination_rate_hi),
            "Refusal correctness": _rate_ci(r.refusal_correctness, r.refusal_correctness_lo,
                                            r.refusal_correctness_hi),
            "False refusals": _rate_ci(r.false_refusal_rate, r.false_refusal_rate_lo,
                                       r.false_refusal_rate_hi),
            recall_head: "n/a" if pd.isna(r.retrieval_recall) else f"{100 * r.retrieval_recall:.1f}%",
            "Latency p50 / p95": f"{r.latency_p50_s:.2f}s / {r.latency_p95_s:.2f}s",
        })
    return to_markdown(pd.DataFrame(rows))


CATEGORY_ORDER = ["single_doc", "multi_doc", "unanswerable"]


def _ordered_categories(db: sqlite3.Connection, names: dict[str, str]) -> pd.DataFrame:
    """Category matrix with rows in headline order and columns easiest-first."""
    wide = category_matrix(db, "correct")
    order = {n: i for i, n in enumerate(names)}
    wide = wide.sort_values("name", key=lambda c: c.map(lambda n: order.get(n, len(order))))
    cols = [c for c in CATEGORY_ORDER if c in wide.columns]
    cols += [c for c in wide.columns if c not in cols and c != "name"]
    return wide[["name", *cols]].reset_index(drop=True)


def category_markdown(db: sqlite3.Connection, names: dict[str, str]) -> str:
    wide = _ordered_categories(db, names)
    wide["name"] = wide["name"].map(lambda n: names.get(n, n))
    wide = wide.rename(columns={"name": "Configuration", "single_doc": "Single-document",
                                "multi_doc": "Multi-document", "unanswerable": "Unanswerable (refused)"})
    for col in wide.columns[1:]:
        wide[col] = wide[col].map(lambda v: "n/a" if pd.isna(v) else f"{100 * v:.0f}%")
    return to_markdown(wide)


# --- charts -------------------------------------------------------------------

def _style(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=12)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK_MUTED, labelsize=9, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlim(0, 1.08)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0%}")


def plot_headline(df: pd.DataFrame, path: Path) -> Path:
    """Accuracy and hallucination per configuration, with 95% intervals."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metrics = [("accuracy", "Accuracy (answerable questions)"),
               ("hallucination_rate", "Hallucination rate (all questions)")]
    n = len(df)
    fig, ax = plt.subplots(figsize=(7.5, 0.9 + 0.75 * n), dpi=150)
    height = 0.36
    for i, (col, label) in enumerate(metrics):
        ys = [j + (i - 0.5) * (height + 0.04) for j in range(n)]
        vals = df[col].to_numpy()
        err = [vals - df[col + "_lo"].to_numpy(), df[col + "_hi"].to_numpy() - vals]
        ax.barh(ys, vals, height=height, color=SERIES[i], label=label)
        ax.errorbar(vals, ys, xerr=err, fmt="none", ecolor=INK_MUTED, elinewidth=1, capsize=2)
        for y, v, hi in zip(ys, vals, df[col + "_hi"]):
            ax.text(hi + 0.012, y, f"{v:.0%}", va="center", fontsize=8, color=INK)
    ax.set_yticks(range(n), df["configuration"])
    ax.invert_yaxis()
    _style(ax, "Accuracy and hallucination by configuration (bars: 95% interval)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=False,
              fontsize=8, labelcolor=INK)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def plot_categories(db: sqlite3.Connection, names: dict[str, str], path: Path) -> Path:
    """Share of cases handled correctly, per question type and configuration."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    wide = _ordered_categories(db, names)
    wide["name"] = wide["name"].map(lambda x: names.get(x, x))
    cats = [c for c in CATEGORY_ORDER if c in wide.columns]
    pretty = {"single_doc": "Single-document", "multi_doc": "Multi-document",
              "unanswerable": "Unanswerable (refused correctly)"}
    n = len(wide)
    fig, ax = plt.subplots(figsize=(7.5, 1.0 + 0.95 * n), dpi=150)
    height = 0.8 / len(cats)
    for i, cat in enumerate(cats):
        ys = [j + (i - (len(cats) - 1) / 2) * height for j in range(n)]
        vals = wide[cat].fillna(0).to_numpy()
        ax.barh(ys, vals, height=height - 0.04, color=SERIES[i], label=pretty[cat])
        for y, v in zip(ys, vals):
            ax.text(v + 0.012, y, f"{v:.0%}", va="center", fontsize=8, color=INK)
    ax.set_yticks(range(n), wide["name"])
    ax.invert_yaxis()
    _style(ax, "Share of cases handled correctly, by question type")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=3, frameon=False,
              fontsize=8, labelcolor=INK)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def charts_available() -> bool:
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


# --- report ---------------------------------------------------------------------

def build_sections(db: sqlite3.Connection) -> dict[str, str]:
    """Markdown blocks keyed by name; the same blocks feed report.md and the README."""
    df = headline(db)
    names = dict(zip(df["name"], df["configuration"]))
    sections = {"headline": headline_markdown(df), "categories": category_markdown(db, names)}

    stages = failure_matrix(db)
    if not stages.empty:
        stages["name"] = stages["name"].map(lambda n: names.get(n, n))
        stages.columns = [c.replace("_", " ").capitalize() if c != "name" else "Configuration"
                          for c in stages.columns]
        sections["failure_stages"] = to_markdown(stages)

    hard = query_df(db, "hardest_cases")
    if not hard.empty:
        top = hard[hard["n_configs_wrong"] == hard["n_configs"]]
        sections["hardest"] = (
            f"{len(top)} question(s) fail in every configuration "
            f"({', '.join(f'{c} {n}' for c, n in top['category'].value_counts().items())}):\n\n"
            + to_markdown(top[["case_id", "category", "question"]]))

    judge = query_df(db, "judge_agreement")
    if not judge.empty:
        pct = lambda v: "n/a" if pd.isna(v) else f"{100 * v:.1f}%"
        sections["judge"] = to_markdown(pd.DataFrame({
            "Configuration": judge["run_name"].map(lambda n: names.get(n, n)),
            "Judge model": judge["judge_model"],
            "Cases": judge["n_judged"],
            "Agree on correct": judge["agree_correct"].map(pct),
            "Agree on hallucination": judge["agree_hallucinated"].map(pct),
            "Judge stricter (correct)": judge["rule_only_correct"],
            "Judge more lenient (correct)": judge["judge_only_correct"],
            "Judge-only hallucinations": judge["judge_only_hallucinated"],
            "Order-swap flips": judge["order_swap_flips"],
            "Errors": judge["judge_errors"],
        }))
    return sections


def build_report(db: sqlite3.Connection, out_dir: Path | str) -> tuple[str, dict[str, str]]:
    """Write ``report.md`` and charts into ``out_dir``; return (report, sections)."""
    out_dir = Path(out_dir)
    sections = build_sections(db)
    backends = set(query_df(db, "headline_counts")["backend"])
    lines = ["# Results report", "",
             "_Generated by `python -m evalharness report` from the SQL results database "
             "(latest run of each configuration). Do not edit by hand._", ""]
    if "mock" in backends:
        lines += [f"> {MOCK_NOTICE}", ""]
    lines += ["## Headline metrics", "", "95% Wilson interval in brackets.", "",
              sections["headline"], ""]
    if charts_available():
        df = headline(db)
        names = dict(zip(df["name"], df["configuration"]))
        plot_headline(df, out_dir / "charts" / "headline.png")
        plot_categories(db, names, out_dir / "charts" / "categories.png")
        lines += ["![Accuracy and hallucination by configuration](charts/headline.png)", ""]
    lines += ["## By question type", "", sections["categories"], ""]
    if charts_available():
        lines += ["![Correct by question type](charts/categories.png)", ""]
    if "failure_stages" in sections:
        lines += ["## Where wrong answers come from", "", sections["failure_stages"], ""]
    if "hardest" in sections:
        lines += ["## Hardest questions", "", sections["hardest"], ""]
    if "judge" in sections:
        lines += ["## LLM judge vs rules", "",
                  "Agreement between the optional LLM judge and the rule-based scorer; "
                  "details in `judge-<backend>.md`.", "", sections["judge"], ""]
    report = "\n".join(lines)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(report)
    return report, sections


_MARKER = r"(<!-- report:{name} -->\n)(.*?)(<!-- /report:{name} -->)"


def update_readme(readme: Path | str, sections: dict[str, str]) -> list[str]:
    """Replace each ``<!-- report:NAME -->`` block in the README with the
    freshly generated section. Returns the names of the blocks updated."""
    path = Path(readme)
    text = path.read_text()
    updated = []
    for name, body in sections.items():
        pattern = re.compile(_MARKER.format(name=re.escape(name)), re.DOTALL)
        if pattern.search(text):
            text = pattern.sub(lambda m: m.group(1) + body.rstrip() + "\n" + m.group(3), text)
            updated.append(name)
    path.write_text(text)
    return updated
