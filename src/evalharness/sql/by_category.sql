-- Share correct and hallucination rate per question category, latest runs.
SELECT
    r.name,
    c.category,
    COUNT(*)              AS n_cases,
    AVG(c.correct)        AS correct,
    AVG(c.hallucinated)   AS hallucination_rate
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
GROUP BY r.name, c.category
ORDER BY r.name, c.category;
