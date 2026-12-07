-- Every case of one configuration (its latest run), for the case browser.
-- Parameter: :run (configuration name, e.g. rag-v2-mock).
SELECT
    c.case_id,
    c.category,
    c.question,
    c.answer,
    c.expected_answer,
    c.should_refuse,
    c.refused,
    c.correct,
    c.hallucinated,
    c.fact_coverage,
    c.failure_stage,
    c.latency_s,
    c.retrieval_recall,
    c.source_docs,
    c.retrieved_docs,
    c.missing_facts,
    c.unsupported_claims
FROM latest_runs r
JOIN case_results c ON c.run_id = r.run_id
WHERE r.name = :run
ORDER BY c.case_id;
