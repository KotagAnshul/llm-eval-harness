-- Cases where the LLM judge and the rule-based scorer disagree on
-- correctness or hallucination (latest run of each configuration). This is
-- the human spot-check queue: read the answer and decide who is right.
SELECT
    r.name            AS run_name,
    c.case_id,
    c.category,
    c.question,
    c.expected_answer,
    c.answer,
    c.correct         AS rule_correct,
    j.correct         AS judge_correct,
    c.hallucinated    AS rule_hallucinated,
    j.hallucinated    AS judge_hallucinated,
    j.judge_model,
    j.reasoning
FROM latest_runs r
JOIN case_results c  ON c.run_id = r.run_id
JOIN judge_results j ON j.run_id = c.run_id AND j.case_id = c.case_id
WHERE j.error IS NULL
  AND (c.correct <> j.correct OR c.hallucinated <> j.hallucinated)
ORDER BY c.case_id, r.name;
