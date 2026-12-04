"""Retrieval metrics and failure attribution.

For a RAG assistant, a wrong answer has two possible causes, and they need
different fixes:

* **retrieval miss** - search never surfaced the document with the answer
  (fix: chunking, search method, k);
* **generation miss** - the right document was in the prompt but the model
  still answered wrongly or refused (fix: prompt, model).

Metrics, computed over answerable cases on the *document* level:

* ``hit@k``    at least one gold source document is among the retrieved chunks
* ``recall@k`` share of the gold documents retrieved (matters for multi-doc questions)
* ``MRR``      mean reciprocal rank of the first gold document (1.0 = always ranked first)
"""

from __future__ import annotations

RETRIEVAL_MISS = "retrieval_miss"
GENERATION_MISS = "generation_miss"
NO_RETRIEVAL = "no_retrieval"
SHOULD_HAVE_REFUSED = "should_have_refused"


def case_retrieval_scores(retrieved_docs: list[str], gold_docs: list[str]) -> dict:
    """Document-level scores for one case; ``retrieved_docs`` is in rank order."""
    gold = set(gold_docs)
    found = [d for d in retrieved_docs if d in gold]
    first = next((i for i, d in enumerate(retrieved_docs, 1) if d in gold), None)
    return {
        "retrieval_hit": bool(found),
        "retrieval_recall": round(len(set(found)) / len(gold), 4),
        "reciprocal_rank": round(1 / first, 4) if first else 0.0,
    }


def failure_stage(record: dict, used_retrieval: bool) -> str | None:
    """Why an incorrect case failed (None if it was correct)."""
    if record["correct"]:
        return None
    if record["should_refuse"]:
        return SHOULD_HAVE_REFUSED
    if not used_retrieval:
        return NO_RETRIEVAL
    return RETRIEVAL_MISS if record["retrieval_recall"] < 1 else GENERATION_MISS


def annotate_records(records: list[dict], used_retrieval: bool) -> None:
    """Add retrieval scores and failure stage to run records, in place."""
    for r in records:
        if used_retrieval and not r["should_refuse"]:
            r.update(case_retrieval_scores(r["retrieved_docs"], r["source_docs"]))
        else:
            r.update(retrieval_hit=None, retrieval_recall=None, reciprocal_rank=None)
        r["failure_stage"] = failure_stage(r, used_retrieval)


def retrieval_summary(records: list[dict]) -> dict:
    scored = [r for r in records if r.get("retrieval_hit") is not None]
    stages: dict[str, int] = {}
    for r in records:
        if r.get("failure_stage"):
            stages[r["failure_stage"]] = stages.get(r["failure_stage"], 0) + 1

    def mean(key: str) -> float | None:
        return round(sum(r[key] for r in scored) / len(scored), 4) if scored else None

    return {
        "retrieval_hit_rate": mean("retrieval_hit"),
        "retrieval_recall": mean("retrieval_recall"),
        "retrieval_mrr": mean("reciprocal_rank"),
        "failure_stages": dict(sorted(stages.items())),
    }
