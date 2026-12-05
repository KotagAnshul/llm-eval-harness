-- Where wrong answers come from: retrieval missed the source document,
-- generation missed despite good retrieval, or the bot answered something
-- it should have refused. Latest runs only.
SELECT
    r.name,
    c.failure_stage,
    COUNT(*) AS n_cases
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
WHERE c.failure_stage IS NOT NULL
GROUP BY r.name, c.failure_stage
ORDER BY r.name, n_cases DESC;
