"""Compare two saved runs, case by case.

A headline average can hide damage: a change that fixes 6 cases and breaks 4
looks like "+2", but the 4 broken cases may be the ones customers care
about. So a comparison always lists:

* headline metric deltas (B minus A)
* per-category deltas
* **regressions**: cases A got right and B gets wrong
* **fixes**: cases A got wrong and B gets right
* **new hallucinations**: cases where B makes something up and A didn't
"""

from __future__ import annotations

from dataclasses import dataclass

from .runner import RunResult

HEADLINE = [
    ("accuracy", "Accuracy (answerable)", True),
    ("hallucination_rate", "Hallucination rate", False),
    ("refusal_correctness", "Refusal correctness", True),
    ("false_refusal_rate", "False refusals", False),
    ("latency_p50_s", "Latency p50 (s)", False),
    ("latency_p95_s", "Latency p95 (s)", False),
]


@dataclass
class Comparison:
    a: str
    b: str
    deltas: dict[str, tuple[float, float, float]]           # metric -> (a, b, b - a)
    category_deltas: dict[str, tuple[float, float, float]]  # category -> correct (a, b, b - a)
    regressions: list[dict]
    fixes: list[dict]
    new_hallucinations: list[dict]


def compare_runs(a: RunResult, b: RunResult) -> Comparison:
    a_by_id = {r["id"]: r for r in a.records}
    b_by_id = {r["id"]: r for r in b.records}
    if a_by_id.keys() != b_by_id.keys():
        raise ValueError("runs were made on different test cases; compare like with like")

    deltas = {}
    for key, _, _ in HEADLINE:
        va, vb = a.summary[key], b.summary[key]
        deltas[key] = (va, vb, round(vb - va, 4))
    cats = {}
    for cat in sorted(set(a.summary["by_category"]) | set(b.summary["by_category"])):
        va = a.summary["by_category"].get(cat, {}).get("correct", float("nan"))
        vb = b.summary["by_category"].get(cat, {}).get("correct", float("nan"))
        cats[cat] = (va, vb, round(vb - va, 4))

    regressions, fixes, new_halluc = [], [], []
    for cid, ra in a_by_id.items():
        rb = b_by_id[cid]
        pair = {"id": cid, "category": ra["category"], "question": ra["question"],
                "answer_a": ra["answer"], "answer_b": rb["answer"]}
        if ra["correct"] and not rb["correct"]:
            regressions.append(pair)
        elif rb["correct"] and not ra["correct"]:
            fixes.append(pair)
        if rb["hallucinated"] and not ra["hallucinated"]:
            new_halluc.append(pair)
    return Comparison(a.config.name, b.config.name, deltas, cats, regressions, fixes, new_halluc)


def _fmt(key: str, v: float) -> str:
    return f"{v:.2f}" if key.startswith("latency") else f"{100 * v:.1f}%"


def _fmt_delta(key: str, d: float) -> str:
    return f"{d:+.2f}s" if key.startswith("latency") else f"{100 * d:+.1f} pts"


def render_comparison_md(c: Comparison, max_cases: int = 10) -> str:
    lines = [f"## `{c.a}` → `{c.b}`", "", f"| Metric | {c.a} | {c.b} | Change |", "|---|---|---|---|"]
    for key, label, higher_better in HEADLINE:
        va, vb, d = c.deltas[key]
        verdict = "" if d == 0 else (" ✅" if (d > 0) == higher_better else " ⚠️")
        lines.append(f"| {label} | {_fmt(key, va)} | {_fmt(key, vb)} | {_fmt_delta(key, d)}{verdict} |")
    lines += ["", f"| Category (correct) | {c.a} | {c.b} | Change |", "|---|---|---|---|"]
    for cat, (va, vb, d) in c.category_deltas.items():
        lines.append(f"| {cat} | {_fmt('', va)} | {_fmt('', vb)} | {_fmt_delta('', d)} |")
    for title, items in (("Regressions (right → wrong)", c.regressions),
                         ("Fixes (wrong → right)", c.fixes),
                         ("New hallucinations", c.new_hallucinations)):
        lines += ["", f"**{title}: {len(items)}**"]
        for it in items[:max_cases]:
            lines.append(f"- `{it['id']}` ({it['category']}) {it['question']}")
        if len(items) > max_cases:
            lines.append(f"- ... and {len(items) - max_cases} more")
    return "\n".join(lines) + "\n"
