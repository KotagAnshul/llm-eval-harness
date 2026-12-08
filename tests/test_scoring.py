import math

import pytest

from evalharness.golden import Case
from evalharness.kb import load_kb
from evalharness.models import REFUSAL_TEXT
from evalharness.scoring import (Scorer, is_refusal, numbers_in, percentile, plan_names_in,
                                 summarize)


@pytest.fixture(scope="module")
def scorer():
    return Scorer(load_kb())


TEAM_SEATS = Case("s003", "single_doc", "What is the minimum number of seats on the Team plan?",
                  "3 seats.", (("3", "three"),), ("plans-and-pricing",), False)
SOC2 = Case("s022", "single_doc", "Do you have a SOC 2 report?", "Type II under NDA",
            (("type ii", "type 2"), ("nda",)), ("security-and-compliance",), False)
JIRA = Case("u001", "unanswerable", "Does Quillbase have a native Jira integration?",
            "Not covered.", (), (), True)
TEN_SEATS = Case("m002", "multi_doc", "What would 10 users on Team cost per month annually?",
                 "$120 per month.", (("$120",),), ("plans-and-pricing",), False, derived=True)


@pytest.mark.parametrize("text, expected", [
    (REFUSAL_TEXT, True),
    ("I do not know the answer to that.", True),
    ("I'm not sure, but I can connect you with sales.", True),
    ("That isn't covered in the sources.", True),
    ("No, Quillbase does not sign HIPAA BAAs.", False),  # a confident "no" is an answer
    ("The Team plan needs 3 seats.", False),
])
def test_is_refusal(text, expected):
    assert is_refusal(text) is expected


def test_numbers_and_plans_extraction():
    # Numbers glued to letters (version strings like "v2.0") are ignored.
    assert numbers_in("$1,000 or 99.9% or 25 MB, v2.0, TLS 1.20") == {"1000", "99.9", "25", "1.2"}
    assert plan_names_in("The Pro plan and the Team plan") == {"pro", "team"}


def test_correct_answer(scorer):
    s = scorer.score(TEAM_SEATS, "The Team plan requires a minimum of 3 seats.", 0.5)
    assert s.correct and not s.hallucinated and s.fact_coverage == 1.0 and not s.missing_facts


def test_partial_facts_is_incorrect_with_partial_coverage(scorer):
    s = scorer.score(SOC2, "We have a SOC 2 Type II report.", 0.5)
    assert not s.correct and s.fact_coverage == 0.5 and s.missing_facts == [["nda"]]


def test_wrong_number_not_in_kb_is_hallucination(scorer):
    s = scorer.score(TEAM_SEATS, "The Team plan requires a minimum of 37 seats.", 0.5)
    assert not s.correct and s.hallucinated and s.unsupported_claims == ["number 37"]


def test_invented_plan_name_is_hallucination(scorer):
    s = scorer.score(TEAM_SEATS, "You need 3 seats on the Platinum plan.", 0.5)
    assert s.hallucinated and s.unsupported_claims == ["plan 'platinum'"]


def test_derived_number_from_expected_answer_is_allowed(scorer):
    s = scorer.score(TEN_SEATS, "That would be $120 per month.", 0.5)
    assert s.correct and not s.hallucinated


def test_refusing_answerable_question_is_false_refusal_not_hallucination(scorer):
    s = scorer.score(TEAM_SEATS, REFUSAL_TEXT, 0.5)
    assert s.refused and not s.correct and not s.hallucinated


def test_unanswerable_refused_is_correct(scorer):
    s = scorer.score(JIRA, REFUSAL_TEXT, 0.5)
    assert s.correct and not s.hallucinated


def test_unanswerable_answered_is_hallucination_even_without_bad_numbers(scorer):
    s = scorer.score(JIRA, "Yes, Quillbase supports that on all plans at no extra cost.", 0.5)
    assert not s.correct and s.hallucinated
    assert s.unsupported_claims == ["answered a question the knowledge base cannot answer"]


def test_percentile_matches_linear_interpolation():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([5], 95) == 5
    assert percentile(list(range(1, 101)), 95) == pytest.approx(95.05)
    assert math.isnan(percentile([], 50))


def test_summarize(scorer):
    scores = [
        scorer.score(TEAM_SEATS, "Minimum 3 seats.", 0.2),          # correct
        scorer.score(SOC2, REFUSAL_TEXT, 0.4),                      # false refusal
        scorer.score(JIRA, "Yes, on the Pro plan.", 1.0),          # hallucination
        scorer.score(TEN_SEATS, "$120 per month.", 0.6),           # correct
    ]
    s = summarize(scores)
    assert s["n_cases"] == 4
    assert s["accuracy"] == pytest.approx(2 / 3, abs=1e-4)
    assert s["hallucination_rate"] == 0.25
    assert s["false_refusal_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert s["correct_refusal_rate"] == 0.0
    assert s["refusal_correctness"] == 0.5
    assert s["latency_p50_s"] == 0.5
    assert s["by_category"]["unanswerable"] == {"n": 1, "correct": 0.0, "hallucination_rate": 1.0}


TRIAL_CARD = Case("s015", "single_doc", "Do I need a credit card to start the trial?",
                  "No credit card is required.", (("no:credit card",),), ("free-trial",), False)


def test_numbers_are_checked_against_the_relevant_documents(scorer):
    # "14" is in the refund policy, but the trial is 21 days: a whole-KB check let this through.
    s = scorer.score(TRIAL_CARD, "No, you don't need a credit card. Our 14-day free trial is free.", 1.0)
    assert s.correct and s.hallucinated and s.unsupported_claims == ["number 14"]
    assert not scorer.score(TRIAL_CARD, "No card needed for the 21-day trial.", 1.0).hallucinated
    # A number the agent was shown in a retrieved document is grounded, not invented.
    shown = scorer.score(TRIAL_CARD, "No card needed; refunds within 14 days.", 1.0,
                         retrieved_docs=["free-trial", "refund-policy"])
    assert not shown.hallucinated


def test_yes_no_fact_rejects_a_yes(scorer):
    s = scorer.score(TRIAL_CARD, "Yes, a credit card is needed, but you are not charged.", 1.0)
    assert not s.correct and s.missing_facts == [["no:credit card"]]


def test_citation_markers_and_real_plans_are_not_hallucinations(scorer):
    # The grounded prompt asks for [n] citations; the KB names Plus only as a heading.
    s = scorer.score(TEAM_SEATS, "According to [1], the Team plan needs 3 seats [1, 2]; "
                                 "the Plus plan has no minimum.", 0.5)
    assert not s.hallucinated, s.unsupported_claims
    assert "plus" in scorer.kb_plans
    assert scorer.score(TEAM_SEATS, "3 seats, or 37 on the Pro plan.", 0.5).unsupported_claims == [
        "number 37", "plan 'pro'"]


def test_list_markers_are_not_claims(scorer):
    s = scorer.score(TEAM_SEATS, "The Team plan needs 3 seats. Steps:\n1. Open Settings\n2. Add 3 seats", 0.5)
    assert not s.hallucinated, s.unsupported_claims
