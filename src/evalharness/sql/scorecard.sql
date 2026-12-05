-- Headline metrics for the latest run of every configuration, computed
-- straight from the per-case rows. Rates are fractions in [0, 1].
SELECT
    r.name,
    r.agent,
    r.prompt,
    r.backend,
    r.model,
    COUNT(*)                                                        AS n_cases,
    AVG(CASE WHEN NOT c.should_refuse THEN c.correct END)          AS accuracy,
    AVG(c.hallucinated)                                            AS hallucination_rate,
    AVG(c.refused = c.should_refuse)                               AS refusal_correctness,
    AVG(CASE WHEN c.should_refuse THEN c.refused END)              AS correct_refusal_rate,
    AVG(CASE WHEN NOT c.should_refuse THEN c.refused END)          AS false_refusal_rate,
    AVG(c.retrieval_recall)                                        AS retrieval_recall,
    r.latency_p50_s,
    r.latency_p95_s,
    SUM(c.input_tokens)                                            AS input_tokens,
    SUM(c.output_tokens)                                           AS output_tokens,
    r.cost_usd,
    r.created_at
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
GROUP BY r.run_id
ORDER BY r.agent DESC, r.prompt, r.backend;
