-- Raw counts behind each headline rate (latest run of every configuration),
-- so reports can attach 95% intervals: an interval needs "k out of n", not
-- just the rate.
SELECT
    r.name,
    r.agent,
    r.prompt,
    r.backend,
    r.model,
    r.k,
    COUNT(*)                                          AS n_cases,
    SUM(1 - c.should_refuse)                          AS n_answerable,
    SUM(CASE WHEN NOT c.should_refuse THEN c.correct ELSE 0 END)  AS n_correct,
    SUM(c.hallucinated)                               AS n_hallucinated,
    SUM(c.refused = c.should_refuse)                  AS n_refusal_ok,
    SUM(CASE WHEN NOT c.should_refuse THEN c.refused ELSE 0 END)  AS n_false_refusals,
    AVG(c.retrieval_recall)                           AS retrieval_recall,
    r.latency_p50_s,
    r.latency_p95_s
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
GROUP BY r.run_id
ORDER BY r.backend = 'mock', r.backend, r.agent, r.prompt;  -- real models first
