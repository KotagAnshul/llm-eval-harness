# llm-eval-harness

**How do you know if a change to an AI assistant made it better or worse?**
This project is a small, honest answer to that question: a repeatable test
harness that scores an LLM support assistant on **accuracy**, **hallucination
rate** and **latency**, and shows how a prompt change or a retrieval (RAG)
change moves those numbers.

> Status: early build. See [PLAN.md](PLAN.md) for the milestone plan and
> [PROGRESS.md](PROGRESS.md) for a dated log of what changed and why.

---

## 1. The problem

Teams ship AI assistants by "vibe check": someone tries a few questions,
the answers look fine, the change goes out. Then a customer asks about the
refund window and the bot invents one. Without a fixed test set and clear
metrics, nobody can say whether last week's prompt tweak helped, hurt, or
just moved the failures somewhere else.

## 2. Who this is for

| User | What they need |
|---|---|
| **Product manager** owning an AI feature | A scorecard to decide "ship / don't ship" for a prompt or model change |
| **Solutions / sales engineer** | Evidence for a customer that the assistant is accurate and won't make things up |
| **ML / application engineer** | A fast regression suite that runs locally and in CI, with per-case failure details |

## 3. The assistant under test

A customer-support / sales-prep assistant for **Quillbase**, a *fictional*
note-taking SaaS product. Its knowledge base (pricing, plans, refunds,
security, integrations, limits) is written from scratch for this project, so
every "correct answer" is known exactly. No real company data is used.

Two variants are compared:

- **No-RAG baseline:** the model answers from the prompt alone.
- **RAG:** the assistant first retrieves the most relevant knowledge-base
  passages, then answers from them.

Each can run with different prompt versions (e.g. v1 = plain instructions,
v2 = "answer only from the sources; say you don't know otherwise").

## 4. Spec

### User stories

1. *As a PM*, I can run one command and get accuracy, hallucination rate and
   latency for the current assistant, so I can judge a change before it ships.
2. *As a PM*, I can compare two configurations side by side and see which
   test cases got better or worse, so a headline average can't hide a
   regression.
3. *As a solutions engineer*, I can show a customer a results table with
   clear metric definitions, so the numbers are credible to a non-expert.
4. *As an engineer*, I can run the full suite with no API key and no network,
   so tests are fast, free and deterministic in CI.
5. *As an engineer*, I can plug in a real model (Anthropic, OpenAI, local) by
   setting an environment variable, without changing evaluation code.

### Acceptance criteria

- [x] A golden test set of **at least 60 cases**, each with an id, category,
      question, expected answer, required facts and source document ids.
- [x] At least **15% of cases are unanswerable** from the knowledge base, so
      hallucination is measured directly.
- [x] `python -m evalharness run ...` completes on the mock backend with no
      API key and writes per-case and summary results.
- [ ] The summary reports accuracy, hallucination rate, refusal correctness,
      retrieval recall@k, and latency p50/p95, with confidence intervals.
- [ ] A comparison command lists per-case regressions and fixes between two
      runs, plus per-category deltas.
- [ ] Results for the {no-RAG, RAG} x {prompt v1, v2} grid appear in this
      README, labelled with the backend that produced them.
- [ ] No secrets in the repository; real-model keys come only from env vars.
- [ ] CI runs the tests and a mock evaluation on every push.

## 5. Metric definitions

| Metric | Plain-English meaning | How it's computed |
|---|---|---|
| **Accuracy** | Did the answer contain the facts it needed? | Share of answerable cases where every required fact appears in the answer (normalized text match) |
| **Hallucination rate** | How often does the assistant make things up? | Share of cases where the answer states something unsupported: answers an unanswerable question, or cites a number / claim not in the knowledge base |
| **Refusal correctness** | Does it say "I don't know" at the right times? | On unanswerable cases: did it decline? On answerable cases: did it avoid declining? |
| **Retrieval recall@k** | Did search find the right document? | Share of cases where a gold source doc is in the top-k retrieved passages |
| **Latency p50 / p95** | How long does a typical / slow answer take? | Median and 95th-percentile wall-clock time per case |

Rule-based scoring is the primary signal. An optional LLM-as-judge scorer is
added later and checked against these rules, because LLM judges have known
biases (favoring longer answers, the first option shown, or their own outputs).

## 6. Results

_Coming in milestones 8 and 13._ Results will always state which backend
produced them; mock-backend numbers demonstrate the pipeline, not real model
quality.

## 7. How to run

```bash
python -m pip install -e ".[dev]"
pytest                                   # 70 offline tests, no API key needed

# Evaluate one configuration (defaults: --agent rag --prompt v2 --backend mock)
python -m evalharness run --agent no_rag --prompt v1
python -m evalharness run --agent rag --prompt v2 --k 4
```

Each run writes `results/<agent>-<prompt>-<backend>/` with `summary.md` (a
readable scorecard plus every failed case and why it failed), `summary.json`,
`cases.jsonl` (every question, answer and retrieved document) and
`config.json`.

## 8. Project layout

```
src/evalharness/   harness code (models, agents, retrieval, scoring, runner)
data/kb/           fictional Quillbase knowledge base (Markdown)
data/              golden test set (JSONL)
tests/             unit tests (run offline)
results/           saved evaluation runs
```

## 9. Lessons learned

_Written as the project progresses; final version in milestone 15._
