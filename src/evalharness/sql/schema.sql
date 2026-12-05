-- Eval results database (SQLite). One row per eval run, one row per
-- (run, golden case). Lists such as missing facts are stored as JSON text.

CREATE TABLE IF NOT EXISTS runs (
    run_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL,      -- e.g. rag-v2-mock (agent-prompt-backend)
    agent             TEXT NOT NULL,      -- rag | no_rag
    prompt            TEXT NOT NULL,      -- prompt version, e.g. v2
    backend           TEXT NOT NULL,      -- mock | anthropic | openai | local
    model             TEXT NOT NULL,
    k                 INTEGER,            -- retrieval depth (NULL without RAG)
    n_cases           INTEGER NOT NULL,
    harness_version   TEXT,
    created_at        TEXT NOT NULL,      -- ISO-8601 UTC
    latency_p50_s     REAL,               -- percentiles are computed in Python
    latency_p95_s     REAL,
    cost_usd          REAL,               -- NULL when the model's price is unknown
    summary_json      TEXT NOT NULL,      -- full Python summary, for reference
    UNIQUE (name, created_at)             -- re-importing the same run is a no-op
);

CREATE TABLE IF NOT EXISTS case_results (
    run_id             INTEGER NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    case_id            TEXT NOT NULL,
    category           TEXT NOT NULL,     -- single_doc | multi_doc | unanswerable
    question           TEXT NOT NULL,
    answer             TEXT NOT NULL,
    expected_answer    TEXT NOT NULL,
    should_refuse      INTEGER NOT NULL,  -- 0/1
    refused            INTEGER NOT NULL,
    correct            INTEGER NOT NULL,
    hallucinated       INTEGER NOT NULL,
    fact_coverage      REAL NOT NULL,
    latency_s          REAL NOT NULL,
    input_tokens       INTEGER,
    output_tokens      INTEGER,
    retrieval_hit      INTEGER,           -- NULL when the run used no retrieval
    retrieval_recall   REAL,
    reciprocal_rank    REAL,
    failure_stage      TEXT,              -- retrieval_miss | generation_miss | ... (NULL if correct)
    source_docs        TEXT,              -- JSON list
    retrieved_docs     TEXT,              -- JSON list
    missing_facts      TEXT,              -- JSON list
    unsupported_claims TEXT,              -- JSON list
    PRIMARY KEY (run_id, case_id)
);

CREATE INDEX IF NOT EXISTS idx_case_results_case ON case_results(case_id);

-- The most recent run of each configuration name. Most reports start here.
CREATE VIEW IF NOT EXISTS latest_runs AS
SELECT r.*
FROM runs r
WHERE r.run_id = (SELECT MAX(r2.run_id) FROM runs r2 WHERE r2.name = r.name);
