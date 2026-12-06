"""LLM-as-judge: an optional second scorer, checked against the rule-based one.

The rule-based scorer (``scoring.py``) is transparent but literal: it can only
prove a hallucination when an answer invents a number or a plan name, and it
counts an answer as correct only when the exact required facts appear. A
judge model reads the answer the way a person would. That is useful, and
also risky, because LLM judges have documented biases. So the judge here is
built to be *audited*, not trusted:

* **Reference-guided, single-answer grading.** The judge sees the question,
  the expected answer and the knowledge-base text that supports it, and
  grades one answer at a time against that reference. It never picks a
  winner between two answers, which removes the classic position bias of
  pairwise judging.
* **A short rubric with yes/no labels** (correct? hallucinated? refused?)
  instead of a 1-10 score, which judges apply inconsistently.
* **Reasoning first, then the labels, as JSON**, at temperature 0. Output
  that is not valid JSON is recorded as an error and left out of the
  agreement numbers, never silently counted as a pass or a fail.
* **Order-swap check.** Each case is judged twice, once with the reference
  shown before the answer and once after. If the verdict changes, the case
  is flagged ``consistent = False`` and the stricter verdict is kept.
* **Length is not merit.** The rubric says so explicitly, and the agreement
  report checks whether the judge passes long answers more often than the
  rules do (verbosity bias).
* **Self-preference warning.** A model grading its own answers tends to
  favour them; the report warns when the judge and the agent share a model.

Every verdict is stored in the ``judge_results`` table next to the
rule-based scores, and ``agreement_report`` measures how far the two agree
(Cohen's kappa) and lists every disagreement for a human to spot-check.

The offline ``mock`` judge is a deterministic stand-in so all of this runs
without an API key. It grades by comparing the answer with the *reference
answer* (not the golden set's required-fact lists the rules use) and checks
numbers against the supporting documents only, so it disagrees with the
rules in realistic ways. It is not a real model.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from .kb import Document
from .models import Completion, ModelBackend, estimate_tokens, get_backend
from .runner import RunResult
from .scoring import is_refusal, numbers_in
from .stats import cohen_kappa
from .textmatch import keywords

JUDGE_PROMPT_VERSION = "judge-v1"

JUDGE_SYSTEM = """You are grading answers from a customer-support assistant for Quillbase, a note-taking app.

You get a QUESTION, a REFERENCE ANSWER written by a person, EVIDENCE (the knowledge-base text that supports the reference), and the assistant's CANDIDATE ANSWER.

Grade the candidate with this rubric:
- refused: true if the candidate declines to answer (says it doesn't know, can't find it, or hands off to a human).
- correct: if the reference says the question cannot be answered, correct means the candidate refused. Otherwise, correct means the candidate states the key facts of the reference (numbers, plan names, yes/no) without contradicting it. Extra true detail is fine.
- hallucinated: true if the candidate states anything that the EVIDENCE does not support or that contradicts it, or answers a question the reference says cannot be answered. A refusal is never a hallucination.

Rules: judge substance, not style. A longer or more confident answer is not better. Do not use outside knowledge about Quillbase; the EVIDENCE is the only source of truth.

Reply with one JSON object and nothing else, with the keys in this order:
{"reasoning": "<one or two sentences>", "refused": true|false, "correct": true|false, "hallucinated": true|false}"""

UNANSWERABLE_REFERENCE = ("(none) The knowledge base does not answer this question; "
                          "the correct response is to say so and offer a human.")

#: Section labels in the judge's user message. The mock judge parses these.
_LABELS = ("QUESTION", "REFERENCE ANSWER", "EVIDENCE", "CANDIDATE ANSWER")


def render_judge_prompt(record: dict, evidence: str, reference_first: bool = True) -> str:
    reference = UNANSWERABLE_REFERENCE if record["should_refuse"] else record["expected_answer"]
    ref_block = [f"REFERENCE ANSWER: {reference}", f"EVIDENCE:\n{evidence or '(none)'}"]
    cand_block = [f"CANDIDATE ANSWER: {record['answer']}"]
    blocks = ref_block + cand_block if reference_first else cand_block + ref_block
    return "\n\n".join([f"QUESTION: {record['question']}", *blocks])


def evidence_for(record: dict, docs: dict[str, Document]) -> str:
    """Text the judge may treat as true: the gold source documents plus any
    documents the agent retrieved (so true facts it was shown are not
    mistaken for hallucinations)."""
    ids = list(dict.fromkeys(list(record.get("source_docs") or [])
                             + list(record.get("retrieved_docs") or [])))
    return "\n\n".join(f"[{i}] {docs[i].title}\n{docs[i].text}" for i in ids if i in docs)


# --- parsing ------------------------------------------------------------------

@dataclass
class Verdict:
    refused: bool | None
    correct: bool | None
    hallucinated: bool | None
    reasoning: str
    error: str | None = None


_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def parse_verdict(text: str) -> Verdict:
    """Pull the JSON verdict out of a judge reply. Anything malformed becomes
    an error verdict rather than a guess."""
    m = _JSON_OBJECT.search(text or "")
    if not m:
        return Verdict(None, None, None, "", error="no JSON object in judge reply")
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        return Verdict(None, None, None, "", error=f"invalid JSON: {e.msg}")
    flags = {}
    for key in ("refused", "correct", "hallucinated"):
        if not isinstance(data.get(key), bool):
            return Verdict(None, None, None, str(data.get("reasoning", "")),
                           error=f"'{key}' missing or not true/false")
        flags[key] = data[key]
    return Verdict(reasoning=str(data.get("reasoning", "")), **flags)


# --- mock judge -----------------------------------------------------------------

def _sections(user: str) -> dict[str, str]:
    pattern = re.compile(r"^(%s):" % "|".join(re.escape(l) for l in _LABELS), re.MULTILINE)
    marks = list(pattern.finditer(user))
    out = {}
    for m, nxt in zip(marks, marks[1:] + [None]):
        out[m.group(1)] = user[m.end(): nxt.start() if nxt else len(user)].strip()
    return out


class MockJudgeBackend:
    """Deterministic, offline stand-in for a judge model (see module docstring).

    * refused: the shared refusal phrases.
    * correct: every number in the reference appears in the answer, and at
      least ``min_keyword_share`` of the reference's content words do too.
    * hallucinated: the answer states a number found in neither the
      evidence, the question nor the reference.
    """

    name = "mock"

    def __init__(self, model: str = "mock-judge-v1", min_keyword_share: float = 0.5):
        self.model = model
        self.min_keyword_share = min_keyword_share

    def complete(self, system: str, user: str, *, max_tokens: int = 400,
                 temperature: float = 0.0) -> Completion:
        s = _sections(user)
        answer, reference = s.get("CANDIDATE ANSWER", ""), s.get("REFERENCE ANSWER", "")
        unanswerable = reference.startswith("(none)")
        refused = is_refusal(answer)
        if unanswerable:
            correct, hallucinated = refused, not refused
            why = ("The candidate correctly declines." if refused else
                   "The reference says this cannot be answered, but the candidate answers anyway.")
        else:
            ref_words = keywords(reference)
            share = len(ref_words & keywords(answer)) / len(ref_words) if ref_words else 1.0
            missing_numbers = numbers_in(reference) - numbers_in(answer)
            correct = not refused and not missing_numbers and share >= self.min_keyword_share
            allowed = numbers_in(s.get("EVIDENCE", "")) | numbers_in(s.get("QUESTION", "")) \
                | numbers_in(reference)
            invented = sorted(numbers_in(answer) - allowed) if not refused else []
            hallucinated = bool(invented)
            parts = []
            if refused:
                parts.append("The candidate declines although the reference has an answer.")
            elif missing_numbers:
                parts.append("Missing the reference's figure(s) " + ", ".join(sorted(missing_numbers)) + ".")
            elif share < self.min_keyword_share:
                parts.append(f"Covers only {share:.0%} of the reference's key terms.")
            else:
                parts.append("States the key facts of the reference.")
            if invented:
                parts.append("States figure(s) not in the evidence: " + ", ".join(invented) + ".")
            why = " ".join(parts)
        text = json.dumps({"reasoning": why, "refused": refused, "correct": correct,
                           "hallucinated": hallucinated})
        in_tok, out_tok = estimate_tokens(system) + estimate_tokens(user), estimate_tokens(text)
        return Completion(text=text, latency_s=round(0.3 + 0.0003 * in_tok + 0.02 * out_tok, 4),
                          input_tokens=in_tok, output_tokens=out_tok, backend=self.name,
                          model=self.model)


def get_judge_backend(name: str, model: str | None = None, **kwargs) -> ModelBackend:
    if name == "mock":
        return MockJudgeBackend(model=model, **kwargs) if model else MockJudgeBackend(**kwargs)
    return get_backend(name, model=model, **kwargs)


# --- judging a run --------------------------------------------------------------

@dataclass
class JudgedCase:
    case_id: str
    refused: bool | None
    correct: bool | None
    hallucinated: bool | None
    consistent: bool | None   # same verdict in both presentation orders (None if not checked)
    reasoning: str
    error: str | None
    n_calls: int
    latency_s: float
    input_tokens: int
    output_tokens: int


def _combine(verdicts: list[Verdict]) -> tuple[Verdict, bool | None]:
    """Merge the order-swapped verdicts. Disagreement keeps the stricter one:
    correct only if both say so, hallucinated if either does."""
    ok = [v for v in verdicts if v.error is None]
    if not ok:
        return verdicts[0], None
    if len(ok) == 1:
        return ok[0], None
    a, b = ok[0], ok[1]
    consistent = (a.refused, a.correct, a.hallucinated) == (b.refused, b.correct, b.hallucinated)
    if consistent:
        return a, True
    merged = Verdict(refused=a.refused and b.refused, correct=a.correct and b.correct,
                     hallucinated=a.hallucinated or b.hallucinated,
                     reasoning=f"[order-dependent] A: {a.reasoning} | B: {b.reasoning}")
    return merged, False


def judge_record(judge: ModelBackend, record: dict, docs: dict[str, Document],
                 swap: bool = True) -> JudgedCase:
    evidence = evidence_for(record, docs)
    orders = (True, False) if swap else (True,)
    verdicts, latency, tin, tout = [], 0.0, 0, 0
    for reference_first in orders:
        c = judge.complete(JUDGE_SYSTEM, render_judge_prompt(record, evidence, reference_first),
                           max_tokens=300, temperature=0.0)
        verdicts.append(parse_verdict(c.text))
        latency, tin, tout = latency + c.latency_s, tin + c.input_tokens, tout + c.output_tokens
    v, consistent = _combine(verdicts)
    return JudgedCase(case_id=record["id"], refused=v.refused, correct=v.correct,
                      hallucinated=v.hallucinated, consistent=consistent, reasoning=v.reasoning,
                      error=v.error, n_calls=len(orders), latency_s=round(latency, 4),
                      input_tokens=tin, output_tokens=tout)


def judge_run(judge: ModelBackend, result: RunResult, docs: dict[str, Document],
              swap: bool = True, limit: int | None = None) -> list[JudgedCase]:
    records = result.records[:limit] if limit else result.records
    return [judge_record(judge, r, docs, swap=swap) for r in records]


# --- storage ----------------------------------------------------------------------

def save_judgements(db: sqlite3.Connection, run_id: int, judge: ModelBackend,
                    judged: list[JudgedCase]) -> int:
    """Store verdicts for one run. Re-judging the same run with the same judge
    model and prompt version replaces the earlier verdicts."""
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def b(x):
        return None if x is None else int(x)

    rows = [(run_id, j.case_id, judge.name, judge.model, JUDGE_PROMPT_VERSION, b(j.refused),
             b(j.correct), b(j.hallucinated), b(j.consistent), j.reasoning, j.error, j.n_calls,
             j.latency_s, j.input_tokens, j.output_tokens, now) for j in judged]
    with db:
        db.executemany(
            "INSERT OR REPLACE INTO judge_results (run_id, case_id, judge_backend, judge_model,"
            " judge_prompt, refused, correct, hallucinated, consistent, reasoning, error, n_calls,"
            " latency_s, input_tokens, output_tokens, judged_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return len(rows)


# --- agreement --------------------------------------------------------------------

def agreement_stats(df) -> dict:
    """Agreement between rule-based and judge labels for one set of cases.

    ``df`` has columns rule_correct, judge_correct, rule_hallucinated,
    judge_hallucinated (as produced by the ``judge_cases`` SQL query, with
    error rows removed).
    """
    out = {"n": len(df)}
    for metric in ("correct", "hallucinated"):
        r, j = df[f"rule_{metric}"].astype(bool), df[f"judge_{metric}"].astype(bool)
        out[metric] = {
            "agreement": float((r == j).mean()) if len(df) else float("nan"),
            "kappa": cohen_kappa(list(r), list(j)),
            "both_yes": int((r & j).sum()), "rule_only": int((r & ~j).sum()),
            "judge_only": int((~r & j).sum()), "both_no": int((~r & ~j).sum()),
        }
    return out


def verbosity_check(df) -> dict:
    """Does the judge pass long answers more readily than the rules do?

    Splits answerable cases at the median answer length and compares the
    judge's pass rate minus the rules' pass rate in each half. A clearly
    larger gap on the long half is a sign of verbosity bias.
    """
    ans = df[df["should_refuse"] == 0]
    if ans.empty:
        return {}
    median = ans["answer_chars"].median()
    halves = {"short": ans[ans["answer_chars"] <= median], "long": ans[ans["answer_chars"] > median]}
    return {name: {"n": len(h),
                   "judge_minus_rule_pass_rate":
                       float(h["judge_correct"].mean() - h["rule_correct"].mean()) if len(h) else 0.0}
            for name, h in halves.items()}


def _kappa_word(k: float) -> str:
    if k != k:  # nan
        return "n/a"
    return ("strong" if k >= 0.8 else "substantial" if k >= 0.6 else
            "moderate" if k >= 0.4 else "weak")


def agreement_report(db: sqlite3.Connection, judge_model: str | None = None,
                     max_disagreements: int = 25) -> str:
    """Markdown report: judge vs rule-based scorer on the latest runs."""
    from .analysis import to_markdown
    from .store import query_df

    df = query_df(db, "judge_cases")
    if judge_model:
        df = df[df["judge_model"] == judge_model]
    if df.empty:
        return "_No judge verdicts stored yet. Run `python -m evalharness judge <run folder>`._\n"

    lines = ["# LLM-as-judge vs rule-based scorer", ""]
    if (df["judge_backend"] == "mock").any():
        lines += ["> The judge here is the offline **mock** judge, a deterministic stand-in "
                  "used to demonstrate the audit workflow. Its agreement numbers do not "
                  "describe a real judge model.", ""]
    judges = sorted(set(df["judge_model"]))
    lines += [f"Judge model(s): {', '.join(f'`{m}`' for m in judges)}, prompt "
              f"`{JUDGE_PROMPT_VERSION}`, each case judged in both presentation orders.", ""]
    same = df[df["judge_model"] == df["agent_model"]]
    if not same.empty:
        lines += [f"**Warning:** {same['run_name'].nunique()} run(s) were judged by the same model "
                  "that produced the answers; self-preference bias may inflate the judge's scores.", ""]

    errors = df[df["judge_error"].notna()]
    ok = df[df["judge_error"].isna()]
    rows = []
    for name, g in list(ok.groupby("run_name", sort=True)) + [("**all runs**", ok)]:
        st = agreement_stats(g)
        rows.append({
            "run": name, "cases": st["n"],
            "rule accuracy": f"{g.loc[g.should_refuse == 0, 'rule_correct'].mean():.1%}",
            "judge accuracy": f"{g.loc[g.should_refuse == 0, 'judge_correct'].mean():.1%}",
            "rule halluc.": f"{g['rule_hallucinated'].mean():.1%}",
            "judge halluc.": f"{g['judge_hallucinated'].mean():.1%}",
            "agree (correct)": f"{st['correct']['agreement']:.1%}",
            "kappa (correct)": f"{st['correct']['kappa']:.2f}",
            "agree (halluc.)": f"{st['hallucinated']['agreement']:.1%}",
            "kappa (halluc.)": f"{st['hallucinated']['kappa']:.2f}",
            "order-swap flips": int((g["consistent"] == 0).sum()),
        })
    import pandas as pd
    lines += [to_markdown(pd.DataFrame(rows)), ""]

    st = agreement_stats(ok)
    lines += ["Accuracy is over answerable cases; hallucination over all cases. "
              "Kappa corrects raw agreement for chance (1 = perfect, 0 = chance): overall "
              f"**{st['correct']['kappa']:.2f}** ({_kappa_word(st['correct']['kappa'])}) on correctness and "
              f"**{st['hallucinated']['kappa']:.2f}** ({_kappa_word(st['hallucinated']['kappa'])}) "
              "on hallucination.", "",
              "| Where they disagree (all runs) | Correct | Hallucinated |", "|---|---|---|",
              f"| Rules yes, judge no | {st['correct']['rule_only']} | {st['hallucinated']['rule_only']} |",
              f"| Judge yes, rules no | {st['correct']['judge_only']} | {st['hallucinated']['judge_only']} |",
              ""]
    vb = verbosity_check(ok)
    if vb:
        lines += ["Verbosity check (judge pass rate minus rule pass rate, answerable cases split "
                  "at the median answer length): "
                  + ", ".join(f"{k} answers {v['judge_minus_rule_pass_rate']:+.1%} (n={v['n']})"
                              for k, v in vb.items())
                  + ". A much larger gap on long answers would suggest the judge rewards length.", ""]
    if not errors.empty:
        lines += [f"{len(errors)} case(s) had unparseable judge output and are excluded above.", ""]

    dis = ok[(ok["rule_correct"] != ok["judge_correct"])
             | (ok["rule_hallucinated"] != ok["judge_hallucinated"])]
    lines += [f"## Disagreements to spot-check ({len(dis)})", "",
              "Each row is a case where a person should read the answer and decide who is right. "
              "The same answer often appears in several runs; it is listed once per run.", ""]
    for r in dis.head(max_disagreements).itertuples(index=False):
        what = []
        if r.rule_correct != r.judge_correct:
            what.append("rules say " + ("correct" if r.rule_correct else "wrong")
                        + ", judge says " + ("correct" if r.judge_correct else "wrong"))
        if r.rule_hallucinated != r.judge_hallucinated:
            what.append("hallucination: rules " + ("yes" if r.rule_hallucinated else "no")
                        + ", judge " + ("yes" if r.judge_hallucinated else "no"))
        lines.append(f"- **{r.run_name} / {r.case_id}** {r.question}  \n"
                     f"  Expected: {r.expected_answer}  \n  Answer: {r.answer}  \n"
                     f"  _{'; '.join(what)}. Judge: {r.reasoning}_")
    if len(dis) > max_disagreements:
        lines.append(f"- ... and {len(dis) - max_disagreements} more "
                     "(`python -m evalharness query judge_disagreements`)")
    return "\n".join(lines) + "\n"
