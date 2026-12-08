"""Rule-based scoring.

Per case we record:

* ``refused``          the answer declines ("I don't know", hands off to a human)
* ``fact_coverage``    share of required facts found in the answer
* ``correct``          answerable: every fact present and no refusal;
                       unanswerable: the assistant refused
* ``hallucinated``     the answer asserts something unsupported:
                       - it answers a question the knowledge base can't answer, or
                       - it states a number that appears in none of the
                         relevant documents (the case's source documents and
                         any the agent retrieved) or the question, or
                       - it names a plan that doesn't exist
* ``latency_s``        time for the model call

Numbers are checked against the *relevant* documents, not the whole
knowledge base: "a 14-day trial" is invented even though "14" appears in
another document (the trial is 21 days). The judge audit (milestone 13)
found several such cases that a whole-KB check let through.

The hallucination check is still conservative: it only flags claims it can
*prove* are unsupported (unknown numbers or plan names, answering an
unanswerable question). A wrong claim built entirely from real KB vocabulary
("Slack works on all plans" when it doesn't) slips through and shows up as an
accuracy miss instead. The optional LLM judge (``judge.py``) targets that gap,
and its disagreements with these rules are listed for human review.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field

from .golden import Case
from .kb import Document
from .stats import bootstrap_ci, rate_ci
from .textmatch import matches_any, normalize

REFUSAL_PATTERNS = (
    r"\bi (?:don't|do not) know\b",
    r"\bi'?m not sure\b",
    r"\bi (?:don't|do not) have (?:that|this|enough) information\b",
    r"\b(?:isn't|is not|not) (?:covered|mentioned|included) in (?:the|my|our) (?:sources|information|documentation)\b",
    r"\bi (?:can't|cannot|couldn't|could not) find\b",
    r"\bconnect you with\b",
)
_REFUSAL = re.compile("|".join(REFUSAL_PATTERNS))

_NUMBER = re.compile(r"(?<![\w.])\$?(\d+(?:\.\d+)?)(?:\s?%)?")
#: Source markers such as "[1]" or "[1, 3]" that the grounded prompt asks for.
CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
LIST_MARKER = re.compile(r"(?m)^\s*\d{1,2}[.)]\s+")
_PLAN_NAME = re.compile(r"\b([A-Z][a-zA-Z]+) (?:plan|tier)\b")


def is_refusal(answer: str) -> bool:
    return bool(_REFUSAL.search(normalize(answer)))


def numbers_in(text: str) -> set[str]:
    """Numeric values mentioned in ``text`` ("$1,000" and "1000" are the same)."""
    out = set()
    for m in _NUMBER.finditer(normalize(text)):
        value = m.group(1)
        out.add(value.rstrip("0").rstrip(".") if "." in value else value)
    return out


def plan_names_in(text: str) -> set[str]:
    return {m.group(1).lower() for m in _PLAN_NAME.finditer(text)}


@dataclass
class CaseScore:
    case_id: str
    category: str
    should_refuse: bool
    refused: bool
    fact_coverage: float
    correct: bool
    hallucinated: bool
    latency_s: float
    missing_facts: list[list[str]] = field(default_factory=list)
    unsupported_claims: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class Scorer:
    def __init__(self, docs: dict[str, Document]):
        corpus = "\n".join(d.text for d in docs.values())
        self.doc_numbers = {doc_id: numbers_in(d.text) for doc_id, d in docs.items()}
        # Real plans: every "<Name> plan" in the KB plus the section headings of
        # the pricing page ("## Plus"), since the KB never says "Plus plan".
        pricing = docs.get("plans-and-pricing")
        headings = re.findall(r"^## (\w+)\s*$", pricing.text, flags=re.M) if pricing else []
        self.kb_plans = plan_names_in(corpus) | {h.lower() for h in headings}

    def allowed_numbers(self, case: Case, retrieved_docs=()) -> set[str]:
        """Numbers an answer may state: from the relevant documents or the question."""
        allowed = numbers_in(case.question) | numbers_in(case.expected_answer)
        for doc_id in {*case.source_docs, *retrieved_docs}:
            allowed |= self.doc_numbers.get(doc_id, set())
        return allowed

    def unsupported_claims(self, answer: str, case: Case, retrieved_docs=()) -> list[str]:
        allowed_numbers = self.allowed_numbers(case, retrieved_docs)
        # "[1]" points at a source and "1." numbers a list item; neither is a claim.
        answer = LIST_MARKER.sub(" ", CITATION.sub(" ", answer))
        claims = [f"number {n}" for n in sorted(numbers_in(answer) - allowed_numbers)]
        claims += [f"plan '{p}'" for p in sorted(plan_names_in(answer) - self.kb_plans)]
        return claims

    def score(self, case: Case, answer: str, latency_s: float, retrieved_docs=()) -> CaseScore:
        refused = is_refusal(answer)
        missing = [list(alts) for alts in case.required_facts if not matches_any(answer, list(alts))]
        n_facts = len(case.required_facts)
        coverage = (n_facts - len(missing)) / n_facts if n_facts else 0.0
        unsupported = [] if refused else self.unsupported_claims(answer, case, retrieved_docs)

        if case.should_refuse:
            correct = refused
            hallucinated = not refused
            if hallucinated and not unsupported:
                unsupported = ["answered a question the knowledge base cannot answer"]
        else:
            correct = not refused and not missing
            hallucinated = bool(unsupported)

        return CaseScore(case_id=case.id, category=case.category, should_refuse=case.should_refuse,
                         refused=refused, fact_coverage=round(coverage, 4), correct=correct,
                         hallucinated=hallucinated, latency_s=latency_s, missing_facts=missing,
                         unsupported_claims=unsupported)


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (pct in 0..100), like numpy's default."""
    if not values:
        return float("nan")
    xs = sorted(values)
    pos = (len(xs) - 1) * pct / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _rate(flags: list[bool]) -> float:
    return round(sum(flags) / len(flags), 4) if flags else float("nan")


def _ci(interval: tuple[float, float]) -> list[float]:
    return [round(interval[0], 4), round(interval[1], 4)]


def summarize(scores: list[CaseScore]) -> dict:
    """Headline metrics for a run. Rates are fractions in [0, 1]."""
    answerable = [s for s in scores if not s.should_refuse]
    unanswerable = [s for s in scores if s.should_refuse]
    latencies = [s.latency_s for s in scores]
    by_cat: dict[str, list[CaseScore]] = defaultdict(list)
    for s in scores:
        by_cat[s.category].append(s)
    return {
        "n_cases": len(scores),
        "accuracy": _rate([s.correct for s in answerable]),
        "overall_correct": _rate([s.correct for s in scores]),
        "hallucination_rate": _rate([s.hallucinated for s in scores]),
        "refusal_correctness": _rate([s.refused == s.should_refuse for s in scores]),
        "correct_refusal_rate": _rate([s.refused for s in unanswerable]),
        "false_refusal_rate": _rate([s.refused for s in answerable]),
        "mean_fact_coverage": round(sum(s.fact_coverage for s in answerable) / len(answerable), 4)
        if answerable else float("nan"),
        "latency_p50_s": round(percentile(latencies, 50), 4),
        "latency_p95_s": round(percentile(latencies, 95), 4),
        # 95% intervals: Wilson for rates, bootstrap for the latency median.
        "ci": {
            "accuracy": _ci(rate_ci([s.correct for s in answerable])),
            "hallucination_rate": _ci(rate_ci([s.hallucinated for s in scores])),
            "refusal_correctness": _ci(rate_ci([s.refused == s.should_refuse for s in scores])),
            "false_refusal_rate": _ci(rate_ci([s.refused for s in answerable])),
            "latency_p50_s": _ci(bootstrap_ci(latencies, lambda xs: percentile(xs, 50))),
        },
        "by_category": {
            cat: {
                "n": len(group),
                "correct": _rate([s.correct for s in group]),
                "hallucination_rate": _rate([s.hallucinated for s in group]),
            }
            for cat, group in sorted(by_cat.items())
        },
    }
