-- Golden cases that the most configurations get wrong (latest runs). Good
-- candidates for the next prompt or retrieval fix, or for a closer look at
-- whether the expected answer itself is right.
SELECT
    c.case_id,
    c.category,
    c.question,
    c.expected_answer,
    SUM(1 - c.correct)              AS n_configs_wrong,
    COUNT(*)                        AS n_configs,
    GROUP_CONCAT(CASE WHEN NOT c.correct THEN r.name END, ', ') AS wrong_in
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
GROUP BY c.case_id
HAVING n_configs_wrong > 0
ORDER BY n_configs_wrong DESC, c.case_id;
