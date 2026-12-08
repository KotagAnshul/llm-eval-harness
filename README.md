# llm-eval-harness

[![CI](https://github.com/KotagAnshul/llm-eval-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/KotagAnshul/llm-eval-harness/actions/workflows/ci.yml)

**How do you know if a change to an AI assistant made it better or worse?**
This project is a small, honest answer to that question: a repeatable test
harness that scores an LLM support assistant on **accuracy**, **hallucination
rate** and **latency**, and shows how a prompt change or a retrieval (RAG)
change moves those numbers.

> Status: complete (all 17 milestones). See [PLAN.md](PLAN.md) for the milestone plan and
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
6. *As an analyst*, I can answer new questions about past runs ("which cases
   fail everywhere?", "what changed since last week?") with a SQL query,
   without writing new Python.
7. *As a PM or stakeholder*, I can open a dashboard, pick any two
   configurations and see whether the difference is real and which questions
   moved, without reading code or Markdown reports.

### Acceptance criteria

- [x] A golden test set of **at least 60 cases**, each with an id, category,
      question, expected answer, required facts and source document ids.
- [x] At least **15% of cases are unanswerable** from the knowledge base, so
      hallucination is measured directly.
- [x] `python -m evalharness run ...` completes on the mock backend with no
      API key and writes per-case and summary results.
- [x] The summary reports accuracy, hallucination rate, refusal correctness,
      retrieval recall@k, and latency p50/p95, with confidence intervals.
- [x] A comparison command lists per-case regressions and fixes between two
      runs, plus per-category deltas.
- [x] Results for the {no-RAG, RAG} x {prompt v1, v2} grid appear in this
      README, labelled with the backend that produced them.
- [x] No secrets in the repository; real-model keys come only from env vars.
- [x] Every run and every per-case result is stored in a SQL database, and
  the SQL queries reproduce the Python scorer's headline numbers exactly
  (checked by tests).
- [x] An optional LLM-as-judge scorer can grade the same runs, its verdicts
  are stored next to the rule-based scores, and its agreement with the rules
  is measured (Cohen's kappa) with every disagreement listed for review.
- [x] A Python dashboard (Streamlit) built on the same SQL queries shows the
  scorecard with intervals, a run-vs-run comparison with the paired test,
  a per-question-type breakdown and a case browser; tests check that its
  numbers match the Python comparison exactly and that every tab renders.
- [x] CI runs the tests and a mock evaluation on every push, and fails the
  build if accuracy drops below 75% or hallucination rises above 15%.

## 5. Metric definitions

| Metric | Plain-English meaning | How it's computed |
|---|---|---|
| **Accuracy** | Did the answer contain the facts it needed? | Share of answerable cases where every required fact appears in the answer (normalized text match) |
| **Hallucination rate** | How often does the assistant make things up? | Share of cases where the answer states something unsupported: answers an unanswerable question, or states a number that appears in none of the documents relevant to the question (its source documents and any it retrieved), or names a plan that doesn't exist |
| **Refusal correctness** | Does it say "I don't know" at the right times? | On unanswerable cases: did it decline? On answerable cases: did it avoid declining? |
| **Retrieval recall@k** | Did search find the right document(s)? | Share of each answerable case's gold source docs found in the top-k retrieved passages, averaged (also reported: hit@k and MRR, the average of 1 / rank of the first correct doc) |
| **Failure stage** | Why did a wrong answer happen? | *Retrieval miss*: a gold doc wasn't retrieved. *Generation miss*: it was, but the answer was still wrong or a refusal. *Should have refused*: answered an unanswerable question |
| **95% interval** | How sure can we be of this number with only ~60-70 cases? | Wilson score interval for rates; bootstrap (2,000 resamples) for median latency |
| **Is a change real?** | Did B actually beat A, or did a few cases flip by chance? | Paired test on the same cases: exact McNemar p-value from the cases where the runs disagree, plus a paired bootstrap interval on the change. "Real" means p < 0.05 |
| **Latency p50 / p95** | How long does a typical / slow answer take? | Median and 95th-percentile wall-clock time per case |
| **Judge agreement (kappa)** | Does a second, model-based grader reach the same verdicts as the rules? | Cohen's kappa between rule and judge labels: agreement corrected for chance, 1 = perfect, 0 = no better than chance |

Rule-based scoring is the primary signal. An optional **LLM-as-judge**
scorer reads each answer next to the expected answer and the supporting
documents and labels it correct / hallucinated / refused. LLM judges have
known biases (favoring longer answers, whichever option is shown first, and
their own outputs), so the judge is built to be audited rather than trusted:

- it grades one answer against a reference instead of choosing between two
  answers (removes "first option wins" bias);
- every case is judged twice with the reference and answer in swapped
  order, and order-dependent verdicts are flagged;
- the rubric says length is not merit, and the report checks whether the
  judge passes long answers more readily than the rules do;
- it answers in JSON at temperature 0, and unreadable output is recorded as
  an error, never counted as a pass or fail;
- the report warns if the judge is the same model as the one being graded.

## 6. Results

Two models were run through the same 74-question test set (52 single-document,
9 multi-document and 13 unanswerable questions; RAG retrieves the top 4
passages):

- **llama3.2** (3B parameters), a real open-weights model run locally through
  Ollama with `--backend local`. These are the numbers to read.
- **mock**, the offline simulated model the test suite uses. It answers by
  keyword-matching the retrieved passages and invents answers when it has
  none, so its rows show what the harness can detect. They are **not** a
  measurement of a real LLM.

Each rate has its 95% interval in brackets. The tables between `report`
markers are generated from the SQL results database by
`python -m evalharness report --update-readme README.md`, never typed by hand.

<!-- report:headline -->
| Configuration | Accuracy | Hallucination rate | Refusal correctness | False refusals | Retrieval recall@4 | Latency p50 / p95 |
|---|---|---|---|---|---|---|
| No retrieval, prompt v1 (llama3.2) | 23.0% [14-35] | 62.2% [51-72] | 82.4% [72-89] | 0.0% [0-6] | n/a | 2.24s / 4.32s |
| No retrieval, prompt v2 (llama3.2) | 0.0% [0-6] | 0.0% [0-5] | 17.6% [11-28] | 100.0% [94-100] | n/a | 0.43s / 0.49s |
| RAG, prompt v1 (llama3.2) | 95.1% [87-98] | 16.2% [10-26] | 85.1% [75-91] | 1.6% [0-9] | 98.6% | 1.96s / 4.87s |
| RAG, prompt v2 (llama3.2) | 63.9% [51-75] | 0.0% [0-5] | 74.3% [63-83] | 31.1% [21-44] | 98.6% | 1.45s / 2.99s |
| No retrieval, prompt v1 (mock) | 1.6% [0-9] | 82.4% [72-89] | 82.4% [72-89] | 0.0% [0-6] | n/a | 0.61s / 0.61s |
| No retrieval, prompt v2 (mock) | 0.0% [0-6] | 0.0% [0-5] | 17.6% [11-28] | 100.0% [94-100] | n/a | 0.86s / 0.86s |
| RAG, prompt v1 (mock) | 85.2% [74-92] | 17.6% [11-28] | 82.4% [72-89] | 0.0% [0-6] | 98.6% | 1.52s / 2.06s |
| RAG, prompt v2 (mock) | 83.6% [72-91] | 9.5% [5-18] | 83.8% [74-90] | 8.2% [4-18] | 98.6% | 1.54s / 2.09s |
<!-- /report:headline -->

![Accuracy and hallucination by configuration, with 95% intervals](results/charts/headline.png)

**By question type** (share handled correctly; for unanswerable questions, correctly means it declined):

<!-- report:categories -->
| Configuration | Single-document | Multi-document | Unanswerable (refused) |
|---|---|---|---|
| No retrieval, prompt v1 (llama3.2) | 27% | 0% | 0% |
| No retrieval, prompt v2 (llama3.2) | 0% | 0% | 100% |
| RAG, prompt v1 (llama3.2) | 100% | 67% | 23% |
| RAG, prompt v2 (llama3.2) | 73% | 11% | 100% |
| No retrieval, prompt v1 (mock) | 2% | 0% | 0% |
| No retrieval, prompt v2 (mock) | 0% | 0% | 100% |
| RAG, prompt v1 (mock) | 96% | 22% | 0% |
| RAG, prompt v2 (mock) | 94% | 22% | 46% |
<!-- /report:categories -->

**Is each change real?** Paired test on the same 74 questions, llama3.2:

| Change | Metric | Moved | Questions that flipped (worse / better) | p-value | Verdict |
|---|---|---|---|---|---|
| Add retrieval (prompt v1) | Accuracy | 23.0% → 95.1% | 0 / 44 | <0.001 | real improvement |
| Add retrieval (prompt v1) | Hallucination | 62.2% → 16.2% | 0 / 34 | <0.001 | real improvement |
| Prompt v1 → v2 (with RAG) | Hallucination | 16.2% → 0.0% | 0 / 12 | <0.001 | real improvement |
| Prompt v1 → v2 (with RAG) | False refusals | 1.6% → 31.1% | 18 / 0 | <0.001 | real regression |
| Prompt v1 → v2 (with RAG) | Accuracy | 95.1% → 63.9% | 19 / 0 | <0.001 | real regression |

**What the results show (llama3.2)**

- **Retrieval is what makes the assistant usable.** Without it, llama3.2
  answers confidently about a product it has never seen: a 14-day trial
  (it is 21 days), a 30-day refund window (it is 14), PayPal support that
  doesn't exist. 62% of its answers contain an invented fact. With the
  right passages in the prompt it answers 95% of answerable questions
  correctly. Search itself is not the bottleneck: the top 4 passages
  contain 98.6% of the documents the answers need.
- **Neither prompt is ready to ship.** Prompt v1 with RAG is accurate but
  still answers 10 of the 13 questions the knowledge base can't answer,
  inventing a policy instead of handing off to a human. The grounded prompt
  v2 fixes that completely (0% hallucination, every unanswerable question
  declined), but it wrongly declines 31% of questions it could answer, so
  accuracy falls from 95% to 64%. Both movements are far outside noise.
- **Most of v2's "refusals" are a phrasing problem, not a knowledge
  problem.** Of its 19 refusals on answerable questions, 11 open with
  "I don't know based on the information I have" and then give the correct
  answer; only 8 are real refusals. The scorer counts all 19 as refusals,
  which is right for the customer (an answer that starts "I don't know" will
  be escalated anyway), but it points at the fix: change the prompt so the
  refusal sentence is used only when no answer follows. That is the next
  experiment, and the harness will say whether it worked.
- **Multi-document questions are the weak spot.** They need two facts
  combined or a calculation ("10 users on Team, billed annually?").
  llama3.2 with RAG v1 gets 67% of them; two fail in all eight
  configurations.
- **The simulated model predicted the direction but not the size.** On the
  mock, prompt v2's false refusals were 8% and not significant; on a real
  model they are 31%. Simulations are for testing the harness, not for
  making product decisions.

### Auditing the scorer: an LLM judge, then a re-score

Automated scoring is itself a system that can be wrong, so it was audited
twice.

**1. A second grader.** An optional LLM-as-judge reads each answer next to
the expected answer and supporting documents (built with mitigations for
known judge biases; see section 5). On the mock runs it disagreed with the
rules on 16 questions. Reading each one showed the judge was right on 11 of
17 disputed labels. The rules checked numbers against the *whole* knowledge
base, so an invented "25-day trial" passed because 25 appears elsewhere, and
some yes/no facts accepted any "no" or "not" anywhere in the answer.

**2. Fixing the rules and re-scoring.** Numbers are now checked against the
documents relevant to the question (its source documents plus any the agent
retrieved), and nine yes/no facts now need a denial *about the topic*
("does not accept PayPal"), with an answer that opens "Yes" failing. Saved
answers were re-scored with `python -m evalharness rescore`: no model was
called, so every change below comes from the scoring alone.

| Configuration | Hallucination before → after | Accuracy before → after |
|---|---|---|
| No retrieval, prompt v1 (llama3.2) | 44.6% → 62.2% | 24.6% → 23.0% |
| RAG, prompt v1 (llama3.2) | 21.6% → 16.2% | 95.1% → 95.1% |
| RAG, prompt v2 (llama3.2) | 2.7% → 0.0% | 63.9% → 63.9% |
| RAG, prompt v1 (mock) | 17.6% → 17.6% | 83.6% → 85.2% |
| RAG, prompt v2 (mock) | 9.5% → 9.5% | 82.0% → 83.6% |

Numbers moved in both directions, and reading the flagged answers explains
each one. The stricter check caught 15 more invented facts in the
no-retrieval answers. It also exposed a false alarm in the *old* scorer
that only a real model triggers: the knowledge base names the Plus plan
only as a heading, so "the Plus plan" was counted as an invented plan. That
wrongly flagged 8 llama3.2 answers, including **both** of the answers
behind RAG v2's earlier 2.7%. A first version of the
fix also counted citation markers like "[1]" as invented numbers (briefly
showing RAG v2 at 25.7% hallucination); those are now ignored. Afterwards,
judge and rules agree on every hallucination label on the mock runs, and
disagreements fell from 16 to 8. Of the 8, the judge is wrong on 6 (five
times it fails a correct answer that skips a secondary detail, once it
passes a wrong one) and right on 2: a nonprofit-price question where the
rules accept "$6" because that is the Plus price. Phrase matching can't tell those apart; that case is a known
limit, listed in [`results/judge-mock.md`](results/judge-mock.md).

Full case-by-case comparisons: [`results/grid-local.md`](results/grid-local.md)
(llama3.2) and [`results/grid-mock.md`](results/grid-mock.md) (mock).
All tables and charts in one place: [`results/report.md`](results/report.md).
Each run's scorecard and failure list: `results/<run>/summary.md`.

## 7. How to run

```bash
python -m pip install -e ".[dev]"
pytest                                   # offline tests, no API key needed

# Evaluate one configuration (defaults: --agent rag --prompt v2 --backend mock)
python -m evalharness run --agent no_rag --prompt v1
python -m evalharness run --agent rag --prompt v2 --k 4

# Compare two saved runs case by case, or run the whole 2x2 grid
python -m evalharness compare results/rag-v1-mock results/rag-v2-mock
python -m evalharness grid

# After changing the scorer or golden set: re-score saved answers (no model
# calls), then rebuild a grid report from the saved runs
python -m evalharness rescore
python -m evalharness grid --from-saved --backend local

# Optional: grade saved runs with an LLM judge and compare it with the rules
python -m evalharness judge                                   # every run, offline mock judge
python -m evalharness judge results/rag-v2-mock --backend anthropic --model claude-sonnet-4-5
```

**Quality gate and CI.** `run` can fail with exit code 1 when a run misses a
threshold, which is what CI uses:

```bash
python -m evalharness run --agent rag --prompt v2 --min-accuracy 0.75 --max-hallucination 0.15
```

Every push runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml) on
Python 3.10 and 3.12 with no API keys: lint (ruff), the offline test suite,
and the gate above on the mock backend. This turns the eval into a release
check: a code change that makes the shipping configuration less accurate or
more likely to invent answers fails the build, and the eval run is attached
to the build for inspection. On the deterministic mock the gate catches
harness regressions (scoring, retrieval, prompts); the same step pointed at
a real backend, with the key stored as a repository secret, would gate model
or prompt changes the same way.

Use a different (ideally stronger) model as the judge than the one under
test. Each case costs two judge calls (both presentation orders); pass
`--no-swap` to halve that. The judge writes `results/judge-<backend>.md`.

Build the results report (Markdown tables and charts, all from SQL) and
refresh the generated tables in this README:

```bash
python -m evalharness report --update-readme README.md   # writes results/report.md and results/charts/
```

**Real models.** Keys are read from environment variables only, never from
files in the repo, and are never written into results:

```bash
export ANTHROPIC_API_KEY=...      # or OPENAI_API_KEY=...
python -m evalharness grid --backend anthropic                 # default model claude-haiku-4-5
python -m evalharness run --backend openai --model gpt-4o-mini

# A local model through any OpenAI-compatible server (e.g. Ollama), no key needed
LOCAL_LLM_BASE_URL=http://localhost:11434/v1 python -m evalharness run --backend local --model llama3.2
```

Calls retry rate limits and server errors with exponential backoff. Each
scorecard reports token totals and an estimated cost; prices live in
`src/evalharness/remote.py` (check them against the provider's current
pricing, or set `EVAL_PRICE_PER_MTOK="<input>,<output>"` in USD per million
tokens). A model with no price on file reports "unknown" instead of a guess.

Each run writes `results/<agent>-<prompt>-<backend>/` with `summary.md` (a
readable scorecard plus every failed case and why it failed), `summary.json`,
`cases.jsonl` (every question, answer and retrieved document) and
`config.json`.

### Results database (SQL)

Every run is also saved into a local SQLite database, `results/evals.sqlite`
(SQLite ships with Python; no server). Two tables:

| Table | One row per | Holds |
|---|---|---|
| `runs` | evaluation run | configuration (agent, prompt, backend, model, k), timestamp, latency percentiles, cost |
| `case_results` | run x golden case | question, answer, expected answer, correct / hallucinated / refused flags, fact coverage, latency, tokens, retrieval hit and recall, failure stage |
| `judge_results` | run x case x judge model | the optional judge's correct / hallucinated / refused labels, whether they held when the order was swapped, its reasoning, tokens |

A `latest_runs` view keeps the newest run of each configuration, while
`runs` keeps full history so drift over time is visible. The questions a PM
actually asks are named SQL files in
[`src/evalharness/sql/`](src/evalharness/sql/), loaded into pandas
DataFrames for reports:

| Query | Answers |
|---|---|
| `scorecard` | Headline metrics per configuration, computed from the case rows |
| `by_category` | Accuracy and hallucination by question type |
| `failure_stages` | Are wrong answers retrieval misses, generation misses or failures to refuse? |
| `case_flips` | Which cases did a change fix or break? (`run_a`, `run_b`) |
| `hardest_cases` | Which questions fail in the most configurations? |
| `run_history` | Every run over time, to spot drift |
| `headline_counts` | The k-out-of-n counts behind each headline rate, so the report can add 95% intervals |
| `judge_agreement` | How often does the LLM judge agree with the rules, per configuration? |
| `judge_disagreements` | The human spot-check queue: every case where they disagree |
| `judge_cases` | Rule and judge labels side by side (input to the kappa calculation) |
| `run_cases` | Every case of one configuration, for the dashboard's case browser (`run`) |
| `paired_cases` | Two configurations' per-case outcomes side by side, the input to the paired test (`run_a`, `run_b`) |

```bash
python -m evalharness db import results            # load the committed runs (safe to repeat)
python -m evalharness query scorecard
python -m evalharness query case_flips --param run_a=rag-v1-mock --param run_b=rag-v2-mock
python -m evalharness query hardest_cases --csv > hardest.csv
sqlite3 results/evals.sqlite < src/evalharness/sql/by_category.sql   # or plain sqlite3
```

The database file is not committed (it is rebuilt from the run folders with
`db import`). Tests load the full mock grid into SQLite and check that every
SQL number (accuracy, hallucination rate, per-category scores, failure
stages, fixed/broken cases) matches the Python scorer exactly, so a report
built on either source tells the same story.

### Dashboard

A Streamlit dashboard sits on the same SQL queries as the report, so the two
can't disagree:

```bash
python -m pip install -e ".[dashboard]"
python -m evalharness dashboard        # imports results/ into SQLite, opens the app
```

| Tab | Answers |
|---|---|
| **Scorecard** | How does each configuration do? Rates with 95% interval whiskers |
| **Compare** | Pick a before (A) and after (B): is each change real (paired test), and which questions were fixed or broken? Warns if A and B use different models |
| **By question type** | Where is each configuration weak: single-document, multi-document or unanswerable questions? |
| **Case browser** | Filter to wrong or hallucinated answers, search, and read any answer next to the expected one with its missing facts and retrieved documents |

The sidebar filters by model backend, so mock rows can be hidden to show only
real-model runs. Below, the Compare tab on the llama3.2 runs: adding
retrieval and the grounded prompt together cuts hallucination from 62.2% to
0% and lifts accuracy by 41 points, but the assistant also starts refusing
31% of questions it could have answered, a real regression (p < 0.001) that
the headline accuracy gain would hide.

![Dashboard: comparing two configurations with the paired test](docs/dashboard-compare.png)

![Dashboard: scorecard with 95% intervals](docs/dashboard-scorecard.png)

The page only lays things out; every number comes from
`src/evalharness/dashboard_data.py`, which runs named SQL queries and is
unit-tested without a browser.

## 8. Project layout

```
src/evalharness/   harness code (models, agents, retrieval, scoring, runner,
                   SQLite store, pandas analysis, optional LLM judge,
                   Streamlit dashboard)
src/evalharness/sql/  schema and named SQL queries over the results database
data/kb/           fictional Quillbase knowledge base (Markdown)
data/              golden test set (JSONL)
tests/             unit tests (run offline)
results/           saved evaluation runs, report.md and charts/ (generated)
docs/              dashboard screenshots
```

## 9. Lessons learned

**About the assistant**

- **Grounding beats prompting.** Giving llama3.2 the right documents moved
  accuracy from 23% to 95%; no wording of the prompt could have done that.
  Retrieval found the needed documents 98.6% of the time, so after RAG the
  remaining problems are in how the model *uses* what it is given.
- **"Safer" prompts trade one failure for another.** The grounded prompt
  removed every invented answer but made the assistant decline nearly a
  third of questions it could answer. Whether that is acceptable is a
  product decision about which mistake costs more: an invented refund policy,
  or a customer sent to a human for a question the bot could have answered.
  The eval's job is to make that trade-off visible and measured, not to make
  it.
- **Read the failures before choosing the fix.** Of the grounded prompt's 19
  "refusals", 11 contain the right answer after a boilerplate "I don't know".
  That turns "the model is too cautious" (a model problem) into "the prompt's
  refusal instruction leaks into answers" (a prompt problem, cheap to test).
- **A simulation is not a measurement.** The mock model predicted that the
  grounded prompt would cause some false refusals (8%, not significant);
  the real model's 31% was nearly four times that. The mock is for testing
  the harness; decisions need a real model.

**About measuring it**

- **The scorer is a product too, and it has bugs.** The grounded prompt's
  original 2.7% hallucination rate came entirely from the scorer not knowing
  that "Plus" is a plan. The first version of the fix then reported 25.7%
  because it read citation markers like "[1]" as invented numbers. Both
  errors only appeared with a real model, and both were found by reading the
  flagged answers before reporting the number.
- **Keep raw outputs so you can re-score.** Every answer is saved, so
  improving the scorer meant re-scoring the same answers (`rescore`) rather
  than re-running models. The before/after then shows exactly what the
  scoring change did, separate from any change in the model.
- **An LLM judge is most valuable where it disagrees.** High agreement with
  the rules (kappa above 0.9) is reassuring but teaches nothing; the 16
  disagreements produced a concrete fix list. Neither grader was ground
  truth (the judge was right 11 times out of 17, the rules 6), so the
  workflow is: run both, review the disagreements, fix whichever was wrong.
- **Overlapping error bars do not mean "no difference".** Two runs on the
  *same* questions can be compared question by question, which is far more
  sensitive than comparing two averages. A paired test found the mock's
  prompt v2 genuinely cut hallucination (6 fixed, none broken) even though
  the two intervals overlap.
- **Pick the statistic for the situation.** A bootstrap interval collapses
  to [0%, 0%] when nothing happened ("0 false refusals"), wrongly implying
  certainty; the Wilson interval says the true rate could still be up to
  about 6%. With 74 questions, accuracy is only known to within roughly
  ±10 points, so a 2-3 point "win" should never be announced as one.
- **One source of truth for numbers.** Metrics are computed in Python for
  scorecards and in SQL for analysis, the report and the dashboard. Tests
  assert they agree exactly, so no chart can tell a different story from
  the table next to it.
- **Make the eval a gate, not a report.** CI runs the eval on every push and
  fails the build if accuracy or hallucination crosses a threshold, so a
  regression is caught when it is introduced instead of when someone next
  reads a report.

**What I would do next**

1. Re-word prompt v2 so the refusal sentence is used only when no answer
   follows, and re-run llama3.2 to see how many of the 11 hedged answers
   become correct without bringing hallucinations back.
2. Add more multi-document questions: with 9, their accuracy is only known
   to within about ±30 points.
3. Run a stronger hosted model (`--backend anthropic` or `openai`) through
   the same grid, and a real judge model through `judge`, to see how much of
   the trade-off is specific to a 3B-parameter model.
