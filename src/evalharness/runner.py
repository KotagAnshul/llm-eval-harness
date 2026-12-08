"""Run an agent over the golden set, score it, and save the results.

A saved run is a folder::

    results/<run-name>/
        config.json    what was run (agent kind, prompt, backend, model, k)
        cases.jsonl    one line per test case: question, answer, retrieved
                       docs, score details (the place to look when debugging)
        summary.json   headline metrics (machine-readable)
        summary.md     the same, as a readable report with the failures listed
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .agent import Agent
from .golden import Case
from .retrieval_metrics import annotate_records, retrieval_summary
from .scoring import Scorer, summarize

MOCK_NOTICE = (
    "Produced with the offline **mock** backend: a deterministic, simulated model "
    "used to demonstrate the harness. These numbers do not measure a real LLM."
)


@dataclass
class RunConfig:
    name: str
    agent: str        # "rag" | "no_rag"
    prompt: str       # prompt version, e.g. "v2"
    backend: str      # "mock" | "anthropic" | ...
    model: str
    k: int | None     # retrieval depth (None for no_rag)
    n_cases: int
    harness_version: str = __version__
    created_at: str = ""


@dataclass
class RunResult:
    config: RunConfig
    records: list[dict]
    summary: dict


def usage_summary(records: list[dict], model: str) -> dict:
    """Token totals and, when the model's price is known, estimated cost."""
    from .remote import cost_usd
    inp = sum(r["input_tokens"] for r in records)
    out = sum(r["output_tokens"] for r in records)
    cost = cost_usd(model, inp, out)
    return {"input_tokens": inp, "output_tokens": out, "cost_usd": cost,
            "cost_per_1k_questions_usd": round(1000 * cost / len(records), 4)
            if cost is not None and records else None}


def default_run_name(agent: Agent) -> str:
    return f"{agent.kind}-{agent.prompt.version}-{agent.backend.name}"


def run_eval(agent: Agent, cases: list[Case], scorer: Scorer, name: str | None = None) -> RunResult:
    records, scores = [], []
    for case in cases:
        resp = agent.answer(case.question)
        score = scorer.score(case, resp.answer, resp.completion.latency_s, resp.retrieved_doc_ids)
        scores.append(score)
        records.append({
            "id": case.id,
            "category": case.category,
            "question": case.question,
            "answer": resp.answer,
            "expected_answer": case.expected_answer,
            "source_docs": list(case.source_docs),
            "retrieved_chunks": [c.chunk_id for c in resp.retrieved],
            "retrieved_docs": resp.retrieved_doc_ids,
            "input_tokens": resp.completion.input_tokens,
            "output_tokens": resp.completion.output_tokens,
            **{k: v for k, v in score.to_dict().items() if k not in ("case_id", "category")},
        })
    config = RunConfig(
        name=name or default_run_name(agent), agent=agent.kind, prompt=agent.prompt.version,
        backend=agent.backend.name, model=agent.backend.model,
        k=agent.k if agent.retriever is not None else None, n_cases=len(cases),
        created_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )
    annotate_records(records, used_retrieval=agent.retriever is not None)
    summary = summarize(scores)
    summary.update(retrieval_summary(records))
    summary.update(usage_summary(records, config.model))
    return RunResult(config=config, records=records, summary=summary)


def rescore_run(result: RunResult, cases: list[Case], scorer: Scorer) -> RunResult:
    """Re-score a saved run's answers with the current scorer and golden set.

    No model is called: the answers, latencies, tokens and retrieved documents
    are kept exactly as recorded, so a before/after comparison isolates the
    change in *scoring*. The run keeps its name and timestamp (the answers
    were produced then); the summary notes when it was re-scored.
    """
    by_id = {c.id: c for c in cases}
    missing = [r["id"] for r in result.records if r["id"] not in by_id]
    if missing:
        raise ValueError(f"cases not in the golden set: {', '.join(missing)}")
    records, scores = [], []
    for old in result.records:
        case = by_id[old["id"]]
        score = scorer.score(case, old["answer"], old["latency_s"], old.get("retrieved_docs") or [])
        scores.append(score)
        records.append({            # same field order as run_eval
            "id": case.id,
            "category": case.category,
            "question": case.question,
            "answer": old["answer"],
            "expected_answer": case.expected_answer,
            "source_docs": list(case.source_docs),
            "retrieved_chunks": old.get("retrieved_chunks", []),
            "retrieved_docs": old.get("retrieved_docs", []),
            "input_tokens": old.get("input_tokens"),
            "output_tokens": old.get("output_tokens"),
            **{k: v for k, v in score.to_dict().items() if k not in ("case_id", "category")},
        })
    annotate_records(records, used_retrieval=result.config.k is not None)
    summary = summarize(scores)
    summary.update(retrieval_summary(records))
    summary.update(usage_summary(records, result.config.model))
    summary["rescored_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return RunResult(config=result.config, records=records, summary=summary)


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _ci(summary: dict, key: str) -> str:
    """Format a stored 95% interval, or '' for runs saved before intervals existed."""
    lo_hi = summary.get("ci", {}).get(key)
    if not lo_hi:
        return ""
    lo, hi = lo_hi
    if key.startswith("latency"):
        return f"{lo:.2f}s - {hi:.2f}s"
    return f"{100 * lo:.1f}% - {100 * hi:.1f}%"


def render_summary_md(result: RunResult, max_failures: int = 20) -> str:
    c, s = result.config, result.summary
    lines = [f"# Run `{c.name}`", ""]
    if c.backend == "mock":
        lines += [f"> {MOCK_NOTICE}", ""]
    lines += [
        f"Agent **{c.agent}**, prompt **{c.prompt}**, backend **{c.backend}** (`{c.model}`)"
        + (f", top-k **{c.k}**" if c.k else "") + f", {c.n_cases} cases.",
        "",
        "| Metric | Value | 95% interval |",
        "|---|---|---|",
        f"| Accuracy (answerable cases) | {_pct(s['accuracy'])} | {_ci(s, 'accuracy')} |",
        f"| Hallucination rate | {_pct(s['hallucination_rate'])} | {_ci(s, 'hallucination_rate')} |",
        f"| Refusal correctness | {_pct(s['refusal_correctness'])} | {_ci(s, 'refusal_correctness')} |",
        f"| Correct refusals (unanswerable) | {_pct(s['correct_refusal_rate'])} | |",
        f"| False refusals (answerable) | {_pct(s['false_refusal_rate'])} | {_ci(s, 'false_refusal_rate')} |",
        f"| Mean fact coverage | {_pct(s['mean_fact_coverage'])} | |",
        f"| Latency p50 / p95 | {s['latency_p50_s']:.2f}s / {s['latency_p95_s']:.2f}s "
        f"| p50 {_ci(s, 'latency_p50_s')} |",
    ]
    if s.get("retrieval_hit_rate") is not None:
        lines += [
            f"| Retrieval hit@{c.k} (any gold doc found) | {_pct(s['retrieval_hit_rate'])} | |",
            f"| Retrieval recall@{c.k} (share of gold docs found) | {_pct(s['retrieval_recall'])} | |",
            f"| Retrieval MRR | {s['retrieval_mrr']:.3f} | |",
        ]
    if "input_tokens" in s:
        cost = (f"${s['cost_usd']:.4f} (≈ ${s['cost_per_1k_questions_usd']:.2f} per 1,000 questions)"
                if s.get("cost_usd") is not None else "unknown (no price on file for this model)")
        lines.append(f"| Tokens in / out | {s['input_tokens']:,} / {s['output_tokens']:,} | |")
        lines.append(f"| Estimated cost | {cost} | |")
    lines += ["", "_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) "
              "for median latency. Overlapping intervals between two runs do not mean "
              "\"no difference\"; use `compare`, which runs a paired test._"]
    if s.get("failure_stages"):
        lines += ["", "Where failures come from: " + ", ".join(
            f"{stage.replace('_', ' ')} **{n}**" for stage, n in s["failure_stages"].items()) + "."]
    lines += [
        "",
        "| Category | Cases | Correct | Hallucination rate |",
        "|---|---|---|---|",
    ]
    for cat, g in s["by_category"].items():
        lines.append(f"| {cat} | {g['n']} | {_pct(g['correct'])} | {_pct(g['hallucination_rate'])} |")
    failures = [r for r in result.records if not r["correct"]]
    lines += ["", f"## Failures ({len(failures)})", ""]
    for r in failures[:max_failures]:
        why = [r["failure_stage"].replace("_", " ")] if r.get("failure_stage") else []
        if r["hallucinated"]:
            why.append("hallucinated: " + "; ".join(r["unsupported_claims"]))
        if r["refused"] and not r["should_refuse"]:
            why.append("refused an answerable question")
        if r["missing_facts"]:
            why.append("missing: " + ", ".join(" / ".join(f) for f in r["missing_facts"]))
        lines.append(f"- **{r['id']}** {r['question']}  \n  Answer: {r['answer']}  \n  _{'; '.join(why)}_")
    if len(failures) > max_failures:
        lines.append(f"- ... and {len(failures) - max_failures} more (see cases.jsonl)")
    return "\n".join(lines) + "\n"


def save_run(result: RunResult, out_dir: Path | str) -> Path:
    run_dir = Path(out_dir) / result.config.name
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(asdict(result.config), indent=2) + "\n")
    with open(run_dir / "cases.jsonl", "w", encoding="utf-8") as f:
        for r in result.records:
            f.write(json.dumps(r) + "\n")
    (run_dir / "summary.json").write_text(json.dumps(result.summary, indent=2) + "\n")
    (run_dir / "summary.md").write_text(render_summary_md(result))
    return run_dir


def load_run(run_dir: Path | str) -> RunResult:
    run_dir = Path(run_dir)
    config = RunConfig(**json.loads((run_dir / "config.json").read_text()))
    records = [json.loads(l) for l in (run_dir / "cases.jsonl").read_text().splitlines() if l.strip()]
    summary = json.loads((run_dir / "summary.json").read_text())
    return RunResult(config=config, records=records, summary=summary)
