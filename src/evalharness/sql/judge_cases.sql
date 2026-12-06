-- Rule-based and judge labels side by side, one row per judged case in the
-- latest run of each configuration. The input to the agreement report.
SELECT
    r.name                    AS run_name,
    r.model                   AS agent_model,
    c.case_id,
    c.category,
    c.should_refuse,
    c.question,
    c.expected_answer,
    c.answer,
    LENGTH(c.answer)          AS answer_chars,
    c.correct                 AS rule_correct,
    c.hallucinated            AS rule_hallucinated,
    c.refused                 AS rule_refused,
    j.judge_backend,
    j.judge_model,
    j.judge_prompt,
    j.correct                 AS judge_correct,
    j.hallucinated            AS judge_hallucinated,
    j.refused                 AS judge_refused,
    j.consistent,
    j.reasoning,
    j.error                   AS judge_error
FROM latest_runs r
JOIN case_results c  ON c.run_id = r.run_id
JOIN judge_results j ON j.run_id = c.run_id AND j.case_id = c.case_id
ORDER BY r.name, c.case_id, j.judge_model;
