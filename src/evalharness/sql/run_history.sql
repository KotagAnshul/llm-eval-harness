-- Every saved run over time, oldest first: is a configuration drifting?
SELECT
    r.run_id,
    r.name,
    r.created_at,
    r.model,
    AVG(CASE WHEN NOT c.should_refuse THEN c.correct END) AS accuracy,
    AVG(c.hallucinated)                                   AS hallucination_rate,
    r.latency_p50_s
FROM runs r
JOIN case_results c ON c.run_id = r.run_id
GROUP BY r.run_id
ORDER BY r.created_at, r.run_id;
