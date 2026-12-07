-- The yes/no outcome of every case in two configurations side by side
-- (latest run of each), the input to the paired significance test.
-- Cases present in only one run are left out by the inner join; the
-- caller checks that nothing was dropped.
-- Rows come in the order run A saved its cases (golden-set order), so the
-- seeded bootstrap resamples exactly as the Python comparison does.
-- Parameters: :run_a, :run_b (configuration names).
SELECT
    a.case_id,
    a.category,
    a.should_refuse,
    a.correct       AS correct_a,
    b.correct       AS correct_b,
    a.hallucinated  AS hallucinated_a,
    b.hallucinated  AS hallucinated_b,
    a.refused       AS refused_a,
    b.refused       AS refused_b
FROM latest_runs ra
JOIN case_results a ON a.run_id = ra.run_id
JOIN latest_runs rb ON rb.name = :run_b
JOIN case_results b ON b.run_id = rb.run_id AND b.case_id = a.case_id
WHERE ra.name = :run_a
ORDER BY a.rowid;
