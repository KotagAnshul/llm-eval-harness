-- How often the LLM judge agrees with the rule-based scorer, per
-- configuration (latest run) and judge model. Judge errors are excluded from
-- the agreement counts and reported separately. Chance-corrected agreement
-- (Cohen's kappa) is computed in Python from the judge_cases query.
SELECT
    r.name                                                     AS run_name,
    j.judge_model,
    COUNT(*)                                                   AS n_judged,
    SUM(j.error IS NOT NULL)                                   AS judge_errors,
    AVG(CASE WHEN j.error IS NULL THEN c.correct = j.correct END)           AS agree_correct,
    SUM(j.error IS NULL AND c.correct = 1 AND j.correct = 0)               AS rule_only_correct,
    SUM(j.error IS NULL AND c.correct = 0 AND j.correct = 1)               AS judge_only_correct,
    AVG(CASE WHEN j.error IS NULL THEN c.hallucinated = j.hallucinated END) AS agree_hallucinated,
    SUM(j.error IS NULL AND c.hallucinated = 1 AND j.hallucinated = 0)     AS rule_only_hallucinated,
    SUM(j.error IS NULL AND c.hallucinated = 0 AND j.hallucinated = 1)     AS judge_only_hallucinated,
    SUM(j.consistent = 0)                                      AS order_swap_flips
FROM latest_runs r
JOIN case_results c  ON c.run_id = r.run_id
JOIN judge_results j ON j.run_id = c.run_id AND j.case_id = c.case_id
GROUP BY r.run_id, j.judge_model
ORDER BY r.agent DESC, r.prompt, j.judge_model;
