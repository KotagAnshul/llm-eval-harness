# llm-eval-harness

[![CI](https://github.com/KotagAnshul/llm-eval-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/KotagAnshul/llm-eval-harness/actions/workflows/ci.yml)

**How do you know if a change to an AI assistant made it better or worse?**
This project is a small, honest answer to that question: a repeatable test
harness that scores an LLM support assistant on **accuracy**, **hallucination
rate** and **latency**, and shows how a prompt change or a retrieval (RAG)
change moves those numbers.

> Status: feature-complete except final polish. See [PLAN.md](PLAN.md) for the milestone plan and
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
| **Hallucination rate** | How often does the assistant make things up? | Share of cases where the answer states something unsupported: answers an unanswerable question, or cites a number / claim not in the knowledge base |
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

> **Backend: offline mock.** No API key was used for these numbers. The mock
> is a deterministic, *simulated* model (it answers by keyword-matching the
> retrieved passages and fabricates when ungrounded), so these results show
> that the harness works and what it can detect. They are **not** a
> measurement of a real LLM. Real-model backends (Anthropic, OpenAI, local)
> are built and tested, but no API key was available when these results were
> produced. Run `python -m evalharness grid --backend anthropic` with a key
> set to get real numbers.

74 golden cases (52 single-document, 9 multi-document, 13 unanswerable);
RAG retrieves the top 4 passages. Reproduce with `python -m evalharness grid`.

Each rate is shown with its 95% interval in brackets. The tables between
`report` markers are generated from the SQL results database by
`python -m evalharness report --update-readme README.md`, never typed by hand.

<!-- report:headline -->
| Configuration | Accuracy | Hallucination rate | Refusal correctness | False refusals | Retrieval recall@4 | Latency p50 / p95 |
|---|---|---|---|---|---|---|
| No retrieval, prompt v1 | 3.3% [1-11] | 74.3% [63-83] | 82.4% [72-89] | 0.0% [0-6] | n/a | 0.61s / 0.61s |
| No retrieval, prompt v2 | 0.0% [0-6] | 0.0% [0-5] | 17.6% [11-28] | 100.0% [94-100] | n/a | 0.86s / 0.86s |
| RAG, prompt v1 | 83.6% [72-91] | 17.6% [11-28] | 82.4% [72-89] | 0.0% [0-6] | 98.6% | 1.52s / 2.06s |
| RAG, prompt v2 | 82.0% [71-90] | 9.5% [5-18] | 83.8% [74-90] | 8.2% [4-18] | 98.6% | 1.54s / 2.09s |
<!-- /report:headline -->

![Accuracy and hallucination by configuration, with 95% intervals](results/charts/headline.png)

**By question type** (share handled correctly; for unanswerable questions, correctly means it declined):

<!-- report:categories -->
| Configuration | Single-document | Multi-document | Unanswerable (refused) |
|---|---|---|---|
| No retrieval, prompt v1 | 4% | 0% | 0% |
| No retrieval, prompt v2 | 0% | 0% | 100% |
| RAG, prompt v1 | 94% | 22% | 0% |
| RAG, prompt v2 | 92% | 22% | 46% |
<!-- /report:categories -->

**Is each change real?** (paired test on the same 74 cases)

| Change | Metric | Moved | Cases that flipped (worse / better) | p-value | Verdict |
|---|---|---|---|---|---|
| Add retrieval (v1) | Accuracy | +80.3 pts | 0 / 49 | <0.001 | real improvement |
| Add retrieval (v1) | Hallucination | -56.8 pts | 0 / 42 | <0.001 | real improvement |
| Prompt v1 → v2 (RAG) | Hallucination | -8.1 pts | 0 / 6 | 0.031 | real improvement |
| Prompt v1 → v2 (RAG) | False refusals | +8.2 pts | 5 / 0 | 0.062 | could be noise |
| Prompt v1 → v2 (RAG) | Accuracy | -1.6 pts | 1 / 0 | 1.000 | could be noise |

**What the grid shows**

- **Retrieval is what makes the assistant useful.** Without it, the v1
  model confidently invents answers about a product it has never seen (74%
  hallucination rate); the v2 model refuses everything. Neither is shippable.
- **The grounded prompt (v2) is a trade-off, not a free win.** With RAG it
  cuts hallucinations from 17.6% to 9.5% by correctly refusing 6 more
  unanswerable questions, but it also starts refusing some answerable ones
  (8.2% false refusals) and loses one previously correct answer. A PM has to
  decide whether "I don't know" or a wrong answer is worse for customers.
- **Only some of those movements are statistically real.** The hallucination
  drop holds up (6 cases fixed, none broken, p = 0.03). The rise in false
  refusals (5 cases) is suggestive but not yet distinguishable from chance
  (p = 0.06), and the 1.6-point accuracy dip is one case. With 61 answerable
  questions, accuracy is only known to within about ±10 points, so a 2-3
  point "win" on this test set should never be announced as one.
- **Multi-document questions are the weak spot** (22% correct in both RAG
  configurations): they need two facts combined or a calculation.
- **Search is not the bottleneck; answering is.** Retrieval finds the right
  document for nearly every answerable question (recall@4 98.6%, MRR 0.94).
  Of the 11 answerable questions RAG v2 gets wrong, 9 had the right document
  in the prompt (*generation misses*) and only 2 are *retrieval misses*. So
  the next investment should go into the prompt/model, not the search engine.
- **Latency roughly doubles with RAG** because the prompt carries the
  retrieved passages (simulated from token counts on the mock backend).

### Does an LLM judge agree with the rules?

> Graded by the offline **mock judge**, a deterministic stand-in (it
> compares each answer with the reference answer and checks numbers against
> the supporting documents only). It shows the audit workflow; it is not a
> real judge model.

| Configuration | Rule accuracy | Judge accuracy | Rule halluc. | Judge halluc. | Kappa (correct) | Kappa (halluc.) |
|---|---|---|---|---|---|---|
| no_rag-v1-mock | 3.3% | 1.6% | 74.3% | 82.4% | -0.02 | 0.76 |
| no_rag-v2-mock | 0.0% | 0.0% | 0.0% | 0.0% | 1.00 | 1.00 |
| rag-v1-mock | 83.6% | 80.3% | 17.6% | 17.6% | 0.88 | 1.00 |
| rag-v2-mock | 82.0% | 78.7% | 9.5% | 9.5% | 0.86 | 1.00 |
| **All runs (296 cases)** | 42.2% | 40.2% | 25.3% | 27.4% | **0.92** | **0.95** |

Agreement is strong overall, and the conclusions of the grid hold under both
graders (RAG helps, the grounded prompt cuts hallucination). No verdict
changed when the presentation order was swapped. The no_rag-v1 kappa of
-0.02 is a reminder that kappa is unstable when one label is rare: the
graders agree on 96% of its cases, but only 2 answers are correct at all.

The useful part is the **16 cases where they disagree** (17 labels). Reading
each one by hand ([`results/judge-mock.md`](results/judge-mock.md)):

| Disagreement | Count | Who was right |
|---|---|---|
| Judge flags a hallucination the rules missed | 6 | **Judge**, all 6. The fabricated number (e.g. "25 days" for a 21-day trial) appears *somewhere* in the knowledge base, so the rules' knowledge-base-wide number check let it through. |
| Correctness, rules too lenient | 3 | **Judge**. "No extra cost" satisfied the fact "no" for "Do I need a credit card?"; "$6" matched the Plus price, not the nonprofit Team price. |
| Correctness, rules too strict | 2 | **Judge**. "Offline access is available on paid plans" is a correct "no" without a negation word. |
| Correctness, judge too strict or wrong | 6 | **Rules**. The judge failed correct answers that skipped a secondary detail of the reference (4), failed a made-up answer that happened to be true (1) and passed a wrong one (1). |

So neither grader is ground truth: the judge was right on 11 of 17 disputed
labels, the rules on 6. The practical outcome is a to-do list for the rule
scorer and golden set (check numbers against the *relevant* documents, not the
whole knowledge base; tighten yes/no facts such as "no"), which is how a
judge earns its keep.

Full case-by-case comparisons: [`results/grid-mock.md`](results/grid-mock.md).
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
real-model runs. Below, the Compare tab on the local llama3.2 runs (via
Ollama): adding retrieval and the grounded prompt together cuts
hallucination from 44.6% to 2.7% and lifts accuracy by 39 points, but the
assistant also starts refusing 31% of questions it could have answered, a
real regression (p < 0.001) that the headline accuracy gain would hide.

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

_Written as the project progresses; final version in milestone 17._

- **Overlapping error bars do not mean "no difference".** RAG v1 and v2 have
  overlapping hallucination intervals (11-28% vs 5-18%), yet the paired test
  says v2 is genuinely better: both runs answer the *same* questions, and v2
  fixed 6 and broke none. Comparing two runs case by case is far more
  sensitive than comparing two averages.
- **Pick the statistic for the situation.** A bootstrap interval collapses to
  [0%, 0%] when nothing happened ("0 false refusals"), which wrongly implies
  certainty; the Wilson interval says the true rate could still be up to ~6%.
  And with only 5 disagreeing cases, a bootstrap interval excluded zero while
  the exact test did not, so verdicts follow the exact test.
- **Ask the data a different question and a different story appears.** The
  grid report compares configurations two at a time. One SQL query across
  all four (`hardest_cases`) showed that 10 questions fail in *every*
  configuration, 7 of them multi-document questions ("which plan has both
  X and Y, and what does it cost?"). Neither retrieval nor the grounded
  prompt moves them, so the next improvement should target combining
  facts across documents, not another prompt tweak. (Mock backend results;
  a real model may do better on these.)
- **Keep two sources of truth honest.** Metrics are computed in Python for
  the scorecards and in SQL for analysis. A test asserts they agree to the
  fourth decimal on every run, so a report never depends on which one was
  used.
- **An LLM judge is most valuable where it disagrees.** High agreement
  (kappa 0.92) is reassuring but teaches nothing; the 16 disagreements did.
  Reading them showed the rule scorer misses invented numbers that happen to
  exist elsewhere in the knowledge base, and that some yes/no facts are
  satisfied by any "no" in the answer. It also showed the judge failing
  correct answers for omitting secondary detail. Neither grader is ground
  truth, so the workflow is: run both, review the disagreements, fix
  whichever one was wrong.
