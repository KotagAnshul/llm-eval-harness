"""LLM-as-judge: parsing, bias mitigations, storage and the agreement check."""

import json

import pandas as pd
import pytest

from evalharness import store
from evalharness.__main__ import build_agent, main
from evalharness.golden import load_golden
from evalharness.judge import (
    JUDGE_SYSTEM, MockJudgeBackend, agreement_report, agreement_stats, evidence_for,
    judge_record, judge_run, parse_verdict, render_judge_prompt, save_judgements,
    verbosity_check,
)
from evalharness.kb import load_kb
from evalharness.models import Completion
from evalharness.runner import run_eval
from evalharness.scoring import Scorer
from evalharness.stats import cohen_kappa


@pytest.fixture(scope="module")
def docs():
    return load_kb()


def record(answer, expected="$8 per user per month.", should_refuse=False,
           question="How much does the Plus plan cost monthly?", source_docs=("plans-and-pricing",)):
    return {"id": "t1", "question": question, "expected_answer": expected, "answer": answer,
            "should_refuse": should_refuse, "source_docs": list(source_docs), "retrieved_docs": []}


class FakeJudge:
    """A judge backend that returns whatever ``reply(user)`` says."""
    name, model = "fake", "fake-judge"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def complete(self, system, user, *, max_tokens=400, temperature=0.0):
        self.calls += 1
        return Completion(self.reply(user), 0.1, 10, 5, self.name, self.model)


def verdict_json(correct, hallucinated=False, refused=False):
    return json.dumps({"reasoning": "r", "refused": refused, "correct": correct,
                       "hallucinated": hallucinated})


# --- statistics ------------------------------------------------------------

def test_cohen_kappa():
    assert cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == 1.0
    # 90% raw agreement, but only because one label dominates: kappa sees no skill.
    a = [True] * 9 + [False]
    assert cohen_kappa(a, [True] * 10) == 0.0
    # Textbook example (20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no):
    # agreement 0.7, chance 0.5 -> kappa 0.4.
    r1 = [1] * 20 + [1] * 5 + [0] * 10 + [0] * 15
    r2 = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
    assert cohen_kappa(r1, r2) == pytest.approx(0.4)
    with pytest.raises(ValueError):
        cohen_kappa([1], [1, 0])


# --- parsing -----------------------------------------------------------------

def test_parse_verdict_accepts_json_wrapped_in_prose():
    v = parse_verdict('Sure! {"reasoning": "ok", "refused": false, "correct": true, '
                      '"hallucinated": false} Hope that helps.')
    assert (v.correct, v.hallucinated, v.refused, v.error) == (True, False, False, None)


@pytest.mark.parametrize("text", [
    "The answer is correct.",                                  # no JSON
    '{"reasoning": "x", "correct": true',                      # truncated
    '{"reasoning": "x", "refused": false, "correct": "yes", "hallucinated": false}',  # not a bool
    '{"reasoning": "x", "refused": false, "hallucinated": false}',                    # key missing
])
def test_parse_verdict_never_guesses(text):
    v = parse_verdict(text)
    assert v.error and v.correct is None and v.hallucinated is None


# --- prompt and evidence ----------------------------------------------------

def test_prompt_order_swap_and_unanswerable_reference():
    r = record("It's $8.")
    first = render_judge_prompt(r, "EVID", reference_first=True)
    second = render_judge_prompt(r, "EVID", reference_first=False)
    assert first.index("REFERENCE ANSWER") < first.index("CANDIDATE ANSWER")
    assert second.index("CANDIDATE ANSWER") < second.index("REFERENCE ANSWER")
    u = render_judge_prompt(record("x", should_refuse=True), "")
    assert "REFERENCE ANSWER: (none)" in u and "EVIDENCE:\n(none)" in u
    assert "longer or more confident answer is not better" in JUDGE_SYSTEM


def test_evidence_is_gold_plus_retrieved_docs(docs):
    r = record("x", source_docs=["plans-and-pricing"])
    r["retrieved_docs"] = ["refund-policy", "plans-and-pricing"]
    ev = evidence_for(r, docs)
    assert ev.count("[plans-and-pricing]") == 1 and "[refund-policy]" in ev


# --- mock judge ----------------------------------------------------------------

@pytest.mark.parametrize("answer,should_refuse,expected", [
    ("The Plus plan is $8 per user per month.", False, (True, False, False)),
    ("The Plus plan is $9 per user per month.", False, (False, True, False)),     # wrong + invented
    ("I don't know based on the information I have.", False, (False, False, True)),
    ("I don't know based on the information I have.", True, (True, False, True)),
    ("Yes, at no extra cost on all plans.", True, (False, True, False)),          # should have refused
])
def test_mock_judge(docs, answer, should_refuse, expected):
    j = judge_record(MockJudgeBackend(), record(answer, should_refuse=should_refuse), docs)
    assert (j.correct, j.hallucinated, j.refused) == expected
    assert j.consistent is True and j.n_calls == 2 and j.error is None


def test_mock_judge_checks_numbers_against_relevant_evidence_only(docs):
    """A made-up number that happens to appear somewhere else in the KB still
    counts as invented if the supporting documents don't contain it."""
    r = record("You can do that within 25 days by contacting support.",
               expected="21 days of the Team plan.", question="How long is the free trial?",
               source_docs=["free-trial"])
    assert "25" not in evidence_for(r, docs)
    assert judge_record(MockJudgeBackend(), r, docs).hallucinated is True


# --- bias mitigations ----------------------------------------------------------------

def test_order_swap_catches_position_bias(docs):
    # This judge passes whatever it reads first: a position-biased judge.
    biased = FakeJudge(lambda user: verdict_json(
        correct=user.index("CANDIDATE") < user.index("REFERENCE")))
    j = judge_record(biased, record("$8"), docs)
    assert biased.calls == 2
    assert j.consistent is False
    assert j.correct is False  # disagreement keeps the stricter verdict
    assert j.reasoning.startswith("[order-dependent]")
    single = judge_record(FakeJudge(lambda u: verdict_json(True)), record("$8"), docs, swap=False)
    assert single.n_calls == 1 and single.consistent is None


def test_unparseable_judge_output_is_an_error_not_a_verdict(docs):
    j = judge_record(FakeJudge(lambda u: "looks fine to me"), record("$8"), docs)
    assert j.error and j.correct is None


def test_verbosity_check_flags_judges_that_reward_length():
    df = pd.DataFrame({"should_refuse": [0] * 4, "answer_chars": [10, 20, 300, 400],
                       "rule_correct": [1, 0, 0, 0], "judge_correct": [1, 0, 1, 1]})
    vb = verbosity_check(df)
    assert vb["short"]["judge_minus_rule_pass_rate"] == 0.0
    assert vb["long"]["judge_minus_rule_pass_rate"] == 1.0


# --- storage and agreement -------------------------------------------------------------

@pytest.fixture(scope="module")
def judged_db(docs):
    cases = load_golden(kb_ids=set(docs))
    db = store.connect(":memory:")
    for agent, prompt in [("no_rag", "v1"), ("rag", "v2")]:
        result = run_eval(build_agent(agent, prompt, "mock", 4, docs), cases, Scorer(docs))
        run_id = store.save_run_to_db(db, result)
        judge = MockJudgeBackend()
        save_judgements(db, run_id, judge, judge_run(judge, result, docs))
    yield db
    db.close()


def test_agreement_sql_matches_python(judged_db):
    cases = store.query_df(judged_db, "judge_cases")
    sql = store.query_df(judged_db, "judge_agreement").set_index("run_name")
    assert set(sql.index) == {"no_rag-v1-mock", "rag-v2-mock"}
    for name, g in cases.groupby("run_name"):
        st = agreement_stats(g)
        assert sql.loc[name, "n_judged"] == st["n"] == 74
        assert sql.loc[name, "agree_correct"] == pytest.approx(st["correct"]["agreement"])
        assert sql.loc[name, "rule_only_correct"] == st["correct"]["rule_only"]
        assert sql.loc[name, "judge_only_hallucinated"] == st["hallucinated"]["judge_only"]
    dis = store.query_df(judged_db, "judge_disagreements")
    expected = ((cases.rule_correct != cases.judge_correct)
                | (cases.rule_hallucinated != cases.judge_hallucinated)).sum()
    assert len(dis) == expected > 0


def test_rejudging_replaces_rather_than_duplicates(judged_db, docs):
    run_id = judged_db.execute("SELECT run_id FROM runs WHERE name = 'rag-v2-mock'").fetchone()[0]
    before = judged_db.execute("SELECT COUNT(*) FROM judge_results").fetchone()[0]
    cases = load_golden(kb_ids=set(docs))[:3]
    recs = [{"id": c.id, "question": c.question, "expected_answer": c.expected_answer,
             "answer": "x", "should_refuse": c.should_refuse, "source_docs": list(c.source_docs)}
            for c in cases]
    judge = MockJudgeBackend()
    save_judgements(judged_db, run_id, judge, [judge_record(judge, r, docs) for r in recs])
    assert judged_db.execute("SELECT COUNT(*) FROM judge_results").fetchone()[0] == before


def test_agreement_report(judged_db):
    report = agreement_report(judged_db)
    assert "offline **mock** judge" in report
    assert "kappa (correct)" in report and "Disagreements to spot-check" in report
    assert "self-preference" not in report


def test_report_warns_about_self_preference(docs):
    db = store.connect(":memory:")
    cases = load_golden(kb_ids=set(docs))[:5]
    result = run_eval(build_agent("rag", "v2", "mock", 4, docs), cases, Scorer(docs))
    run_id = store.save_run_to_db(db, result)
    judge = MockJudgeBackend(model=result.config.model)  # same model grading itself
    save_judgements(db, run_id, judge, judge_run(judge, result, docs))
    assert "self-preference" in agreement_report(db)


def test_judge_cli(tmp_path, capsys):
    assert main(["run", "--out", str(tmp_path), "--limit", "6"]) == 0
    assert main(["judge", "--out", str(tmp_path), "--limit", "4"]) == 0
    out = capsys.readouterr().out
    assert "judged 4 case(s) of rag-v2-mock" in out
    assert (tmp_path / "judge-mock.md").exists()
    with store.opened(tmp_path / "evals.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM judge_results").fetchone()[0] == 4
