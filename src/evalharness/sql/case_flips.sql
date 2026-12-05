-- Cases whose outcome changed between two configurations (latest run of
-- each). "fixed" = wrong in A, right in B; "broken" = the reverse.
-- Parameters: :run_a, :run_b (configuration names).
SELECT
    a.case_id,
    a.category,
    a.question,
    CASE WHEN b.correct THEN 'fixed' ELSE 'broken' END AS change,
    a.answer  AS answer_a,
    b.answer  AS answer_b,
    b.failure_stage AS failure_stage_b
FROM case_results a
JOIN latest_runs ra ON ra.run_id = a.run_id AND ra.name = :run_a
JOIN latest_runs rb ON rb.name = :run_b
JOIN case_results b ON b.run_id = rb.run_id AND b.case_id = a.case_id
WHERE a.correct <> b.correct
ORDER BY change, a.case_id;
