# Build Plan

An evaluation harness for a small customer-support / sales-prep assistant that
answers questions about **Quillbase**, a *fictional* note-taking SaaS product
whose knowledge base is written from scratch for this project (no real company
or employer data).

Each milestone is sized at roughly one hour of focused work. Milestones are
done in order; each one ends with passing tests and a dated entry in
`PROGRESS.md`.

## Why this design (research notes)

These choices come from current evaluation practice:

- **Golden test set first.** A small, hand-curated set of questions with known
  answers (50-100 cases) is the backbone of offline evaluation and regression
  testing. Every case carries an id, category, expected answer, the facts an
  answer must contain, and the source document(s) that support it, so a
  failure can be traced to retrieval or to generation.
- **Include questions the bot should refuse.** Hallucination is easiest to
  measure honestly with *unanswerable* cases (the knowledge base does not
  contain the answer). A good assistant says "I don't know / let me hand you
  to a human"; a bad one invents a price or a policy.
- **Separate retrieval metrics from answer metrics.** RAG evaluation
  (e.g. the RAGAS family: faithfulness, answer relevancy, context precision /
  recall) splits "did we fetch the right document?" from "did we answer
  correctly from it?". We implement simple, transparent versions: recall@k
  and MRR for retrieval; fact-level accuracy and groundedness for answers.
- **Deterministic metrics before LLM-as-judge.** LLM judges have documented
  biases (position bias, verbosity bias, self-preference; see Zheng et al.
  2023 "Judging LLM-as-a-Judge", and later work quantifying judge biases).
  We use rule-based scoring as the primary signal and add an optional judge
  later, calibrated against the deterministic scores and human spot-checks.
- **Generic prompt "improvements" can hurt.** Recent work on evaluation-driven
  iteration shows that changes that sound better can regress specific case
  types, so every comparison reports per-category deltas and per-case
  regressions, not just one headline number.
- **Report uncertainty.** With ~60 cases, a 3-point swing can be noise. We add
  bootstrap confidence intervals and paired comparisons.
- **Runs offline by default.** Every model call goes through one interface
  with a deterministic mock backend, so the harness and its tests run with no
  API key. Real backends read keys from environment variables only.

## Milestones

- [x] **1. Plan, README skeleton, project layout.** PLAN.md, README with
  problem / users / spec / acceptance criteria / metric definitions,
  `pyproject.toml`, `src/evalharness/`, `tests/`, `data/`, smoke test.
- [x] **2. Knowledge base.** Write 15-20 short Markdown docs for the fictional
  Quillbase product (plans and pricing, refunds, security, integrations,
  limits, SLAs, onboarding, troubleshooting). Loader + tests.
- [x] **3. Golden test set.** 74 cases in `data/golden_set.jsonl`: answerable
  single-doc, multi-doc, and unanswerable (should-refuse) questions, each with
  expected answer, required facts and source doc ids. Schema validation tests.
- [x] **4. Model interface + mock backend + baseline agent.** `ModelBackend`
  protocol, deterministic `MockBackend`, prompt templates (v1), and a no-RAG
  baseline agent. Latency is measured per call.
- [x] **5. Retrieval + RAG agent.** Pure-Python BM25 retriever over the KB,
  RAG agent that puts top-k chunks in the prompt. Tests for ranking.
- [x] **6. Scoring metrics.** Accuracy (required-fact coverage), hallucination
  rate (unsupported numbers/claims + answering when it should refuse),
  refusal correctness, latency p50/p95. Unit tests with hand-made examples.
- [x] **7. Runner CLI + results storage.** `python -m evalharness run
  --agent rag --prompt v1 --backend mock` writes per-case JSONL and a summary
  JSON/Markdown under `results/`.
- [x] **8. Experiment comparison.** Compare two runs: headline deltas,
  per-category deltas, and a list of per-case regressions / fixes. Run the
  four-way grid: {no-RAG, RAG} x {prompt v1, prompt v2}.
- [x] **9. Retrieval metrics.** recall@k and MRR against gold source docs;
  separate "retrieval miss" from "generation miss" in failure analysis.
- [x] **10. Statistical rigor.** Bootstrap confidence intervals on every
  headline metric and a paired test for run-vs-run comparisons.
- [x] **11. Real-model backends.** Anthropic and OpenAI backends (keys from env
  vars only, skipped cleanly when absent), token and cost tracking, retries.
- [x] **12. SQL results store.** Save every eval run and every per-case
  result into a local SQLite database (`results/evals.sqlite`, no server).
  Named SQL queries (scorecard, per-category, failure stages, case flips
  between runs, hardest cases, run history) live in `.sql` files; pandas
  loads them into tables. Tests check that SQL reproduces the Python
  scorer's headline numbers exactly.
- [x] **13. LLM-as-judge (optional scorer).** Judge prompt with a rubric,
  mitigations for known biases, and an agreement check against the
  deterministic scorer on the golden set. Judge verdicts are stored in the
  SQL database next to the rule-based scores.
- [x] **14. Results report from SQL.** Generate the Markdown results report
  and charts (Plotly / matplotlib) from SQL queries via pandas; publish the
  results tables into the README.
- [x] **15. Streamlit dashboard.** A Python dashboard on top of the same SQL
  queries: scorecard per configuration, run-vs-run comparison with the
  paired test, per-category drill-down and a case browser.
- [x] **16. CI.** GitHub Actions workflow running lint + tests + a mock eval
  on every push, failing if accuracy drops below a threshold.
- [x] **17. Lessons learned + final polish.** Verify every acceptance
  criterion in the README spec, write lessons learned, tidy docs. Act on the
  judge audit (milestone 13): check answer numbers against the relevant
  documents rather than the whole knowledge base, and tighten loose yes/no
  facts in the golden set (e.g. s015, s043), then re-run and report the
  before/after. Fold the real llama3.2 (Ollama) grid results, added on
  2026-12-06, into the README results section and report alongside the mock
  numbers, replacing the "no real model was available" wording.

_Plan revised 2026-12-05 to match the project's stack: results live in a
SQL database queried with SQL, analysis is pandas, and the results view is a
Python (Streamlit) dashboard. Milestones 12, 14 and 15 were added or
reshaped for this; nothing already done changed._
