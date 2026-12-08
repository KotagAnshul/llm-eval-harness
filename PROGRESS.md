# Progress Log

## 2026-12-03 — Run 1: plan, spec and project skeleton

Researched current LLM evaluation practice (golden test sets for regression
testing, RAG metrics such as faithfulness and context recall, and the known
biases of LLM-as-judge) and turned it into a 15-milestone plan in PLAN.md.
The key product decisions: the assistant answers questions about a *fictional*
SaaS product with a self-written knowledge base, so every correct answer is
known exactly and no real company data is involved; the test set deliberately
includes questions the bot *cannot* answer, because that is the most direct
way to measure hallucination; and rule-based scoring comes first, with an
LLM judge added later only after checking it against the rules. The README
now reads like a product spec (problem, users, user stories, acceptance
criteria, metric definitions) so the project can be explained to a
non-technical audience. Also added the Python package layout and a smoke test.

## 2026-12-03 — Run 1 (cont.): knowledge base

Wrote the 16-document knowledge base for the fictional Quillbase product
(pricing, billing, refunds, trial, limits, security, SSO, integrations/API,
support SLA, export/deletion, apps/offline, sharing, AI add-on, seats and
discounts, troubleshooting, migration). The documents are deliberately full of
specific, checkable facts (prices, day counts, plan-by-plan availability) and
include explicit "we do not offer X" statements, so test questions can have
exact right answers and the bot can be caught inventing things. Added a
loader that splits each document into self-describing chunks by heading
(each chunk carries its document title and section name), which is the unit
the retriever will search over in milestone 5, with tests for parsing errors,
duplicate ids and chunk boundaries.

## 2026-12-03 — Run 1 (cont.): golden test set

Wrote the 74-case golden test set (`data/golden_set.jsonl`): 52 single-document
questions, 9 multi-document questions (some need arithmetic, e.g. 10 Team
seats x $12), and 13 questions the knowledge base cannot answer (18%, above
the 15% target in the spec). Each case lists the facts a correct answer must
contain, with acceptable phrasings ("$8" or "8 dollars"), and the documents
that support it. The interesting part is that the test set is itself tested:
every required fact must actually appear in the cited documents, the
human-written reference answer must pass the scorer's own checks, and every
knowledge-base document must be covered by at least one question. That
catches the most common golden-set failure, which is a typo or stale answer
in the test data quietly marking a correct bot as wrong. Phrase matching is
whole-word and number-aware ("3" does not match "30"; "no" does not match
"notes") and kept simple on purpose so a failed case is easy to explain.

## 2026-12-03 — Run 1 (cont.): model interface, mock model, prompts, agent

Put every model call behind one small interface (`ModelBackend.complete`)
that returns the answer text plus latency and token counts, so the harness
can swap in Anthropic, OpenAI or a local model later without touching the
evaluation code. The default backend is a deterministic offline *mock*: it
answers by picking the knowledge-base line that best matches the question's
keywords. It is not a real model and is never presented as one. It simulates
the two behaviours the evaluation has to tell apart: when the prompt tells it
to admit uncertainty it refuses on weak evidence, and when it isn't told
that, it makes up a confident, specific answer (e.g. an invented price).
Prompts are versioned data: v1 is a typical first draft ("be helpful"), v2
is grounded ("answer only from the sources, otherwise say you don't know and
offer a human"). The agent combines a backend, a prompt version and an
optional retriever, so "no-RAG vs RAG" and "v1 vs v2" are just configuration.

## 2026-12-03 — Run 1 (cont.): BM25 retrieval

Added the retrieval step that turns the baseline into a RAG assistant: a
pure-Python BM25 ranker (the classic search-engine formula that rewards rare,
specific words like "HIPAA" more than common ones like "plan") over the
heading-level chunks. Plugging it into the agent is one argument, so the same
model and prompt can be compared with and without retrieval. A quick check on
the 61 answerable golden cases puts a correct source document first 90% of
the time and in the top 4 every time; the test suite keeps a floor of 85% so
a future change that breaks search fails loudly. Writing the tests also
caught a real bug in the shared word-stemmer ("notes" was being reduced to
"not"), which would have quietly hurt both retrieval and the mock model.

## 2026-12-03 — Run 1 (cont.): scoring metrics

Implemented the rule-based scorer behind the README's metric definitions.
Each answer gets: did it refuse, what share of required facts it contains,
whether it is correct (all facts and no refusal; or, for unanswerable
questions, a refusal), and whether it hallucinated. Hallucination is scored
conservatively: it only counts what can be proved unsupported, meaning
answering an unanswerable question, quoting a number that appears nowhere in
the knowledge base, or naming a plan that doesn't exist. Wrong-but-plausible
answers made of real vocabulary show up as accuracy misses instead, and that
gap is what the optional LLM judge in milestone 12 is for. A refusal on an
answerable question counts as a *false refusal*, not a hallucination, because
for a support bot "I don't know, let me get a human" is a cost to the
customer but not a lie. The run summary reports accuracy, hallucination
rate, refusal correctness, false-refusal rate, fact coverage, latency
p50/p95 and per-category breakdowns. A first dry run on the mock backend
(simulated model, not a real one) already shows the trade-off the project is
about: retrieval lifts accuracy from about 3% to about 84%, and the grounded
v2 prompt roughly halves hallucinations while adding a few false refusals.

## 2026-12-03 — Run 1 (cont.): runner CLI and saved results

Added `python -m evalharness run`, which evaluates one configuration on the
golden set and saves a results folder: a human-readable `summary.md`
scorecard that lists every failed case with the reason it failed, plus
machine-readable `summary.json`, per-case `cases.jsonl` (question, answer,
retrieved documents, score details) and `config.json`, which records exactly
what was run. Mock-backend reports carry a banner saying the numbers come
from a simulated model. Reading the first failure list already turned up two
real lessons. First, facts stored in Markdown *tables* retrieve poorly, since
the assistant pulls out the table header instead of the row that matters,
which is a well-known RAG chunking pitfall. Second, the rule-based scorer has
false negatives: "Free plan users need an internet connection" is a correct
"no" but contains none of the negation words the scorer looks for. Both are
logged for the failure analysis (milestone 9) and judge calibration
(milestone 12) instead of being quietly fixed by tuning the test set.

## 2026-12-03 — Run 1 (cont.): experiment comparison and first results

Added `compare`, which diffs two saved runs case by case, and `grid`, which
runs all four configurations ({no retrieval, RAG} x {prompt v1, v2}) and
writes one report. The comparison deliberately lists *which* cases regressed
or got fixed, not only the change in the average, because a flat headline can
hide a swap: a change that fixes 6 cases and breaks 4 shows as "+2". The
first grid, run on the mock backend and labelled as simulated everywhere it
appears, tells a clear product story. Retrieval is what makes the assistant
useful at all (3% to 84% accuracy). The grounded v2 prompt then halves
hallucinations (17.6% to 9.5%) by refusing six more unanswerable questions,
at the cost of an 8% false-refusal rate and one regression, which is a
judgement call between "wrong answer" and "I don't know" rather than a
free win. Multi-document questions (22%) are the obvious next target. The
results table and these takeaways are now in the README, and the saved runs
are committed under `results/` so anyone can inspect every answer.

## 2026-12-03 — Run 1 (cont.): retrieval metrics and failure attribution

Added document-level retrieval metrics (hit@k, recall@k and MRR, the
average of 1/rank of the first correct document) and tagged every wrong
answer with *where* it went wrong: a retrieval miss (search never surfaced
the right document), a generation miss (the document was in the prompt but
the answer was still wrong), or answering a question it should have refused.
This is the most useful diagnostic so far, because it says where to spend
the next week of effort. On the mock backend, search finds the right document
for 98.6% of answerable questions, and 9 of the 11 answerable RAG v2 failures
are generation misses. Improving retrieval would barely move the score;
better answer synthesis would. The run scorecards, grid report and README
now show these numbers, and two more spec acceptance criteria are checked off.

## 2026-12-04 — Run 2: confidence intervals and "is this change real?"

Added error bars and a significance test, because with 61 answerable
questions one case is worth 1.6 accuracy points and small movements are often
noise. Every rate in a run scorecard now carries a 95% Wilson interval (a
plain bootstrap was the plan, but it reports [0%, 0%] whenever nothing
happened, which wrongly implies certainty; Wilson still says a "0 of 61"
rate could really be up to ~6%). Median latency gets a bootstrap interval.
The bigger change is in `compare`: because both runs answer the same
questions, it now runs a *paired* test (exact McNemar, using only the cases
where the runs disagree) and prints a plain verdict per metric: real
improvement, real regression, could be noise, or no change. On the mock
results this sharpened the story. The grounded v2 prompt's hallucination drop
is real (6 fixed, 0 broken, p = 0.03) even though the two runs' error bars
overlap, while its rise in false refusals (5 cases, p = 0.06) is not yet
distinguishable from chance. A practical lesson came out of the work too:
with only 5 disagreeing cases the bootstrap interval excluded zero while the
exact test did not, so verdicts follow the exact test. The README results
table, a new "is each change real?" table, metric definitions and lessons
learned are updated, and the confidence-interval acceptance criterion is
checked off.

## 2026-12-04 — Run 2 (cont.): real-model backends

Added backends for Anthropic (Claude), OpenAI and any OpenAI-compatible local
server such as Ollama, so the same harness can score a real model by
changing one flag (`--backend anthropic`). Three product-minded decisions.
First, API keys come only from environment variables; a missing key stops
the run immediately with a clear message instead of failing halfway and
leaving half-written results, and a new test scans every committed file for
anything shaped like an API key. Second, the backends call the providers'
HTTP APIs with the standard library rather than their SDKs, behind a
swappable "transport" function, so tests can simulate rate limits, outages
and bad keys with no network: rate limits and server errors are retried
with growing waits, while a wrong key fails at once because retrying can't
fix it. Third, every scorecard now reports tokens and estimated cost
(and cost per 1,000 questions), because "is it accurate?" is only half of a
ship decision; "what will it cost at our volume?" is the other half. Prices
change, so an unknown model reports "unknown" rather than a guessed number.
No API key was available in this automated session, so published results
are still from the mock backend and say so; one live-API test runs
automatically whenever a key is present.

## 2026-12-05 — Run 3: SQL results store

Moved the results into a SQL database, to match how analytics work is
usually done (SQL for the data, pandas for shaping it). First, the remaining
plan was revised: results now live in SQLite, the report will be built from
SQL queries, and the results view will be a Streamlit dashboard rather than
static files only. Every run is now saved to `results/evals.sqlite` in two
tables, `runs` (one row per run: configuration, time, latency, cost) and
`case_results` (one row per run per test question: answer, correct,
hallucinated, refused, retrieval and failure stage), with a `latest_runs`
view so reports use the newest run while history is kept to spot drift. The
analysis questions are plain named `.sql` files anyone can read
(scorecard, by category, failure stages, case flips between two runs,
hardest cases, run history), run via `python -m evalharness query <name>`
and loaded into pandas DataFrames. The key design choice is trust: tests
load the full four-configuration grid into SQLite and assert that every SQL
number matches the Python scorer exactly, so the upcoming dashboard and the
existing scorecards can never disagree. The first cross-run query already
paid off: 10 questions fail in all four configurations, 7 of them
multi-document, which says the next fix should target combining facts
across documents rather than more prompt wording. A small bug was caught on
the way: test runs were writing into the repo's database, so the database
now defaults to living next to the run folders. Results are still from the
offline mock backend (no API key in this automated session).


## 2026-12-06 — Run 4: LLM-as-judge, audited against the rules

Added an optional second grader: an LLM judge that reads each answer next to
the expected answer and the supporting documents and labels it correct,
hallucinated or refused. LLM judges are known to favour longer answers,
whichever option they see first, and their own outputs, so the judge is
built to be checked rather than trusted. It grades one answer against a
reference (never "pick the better of two"), each case is judged twice with
the order of reference and answer swapped and flagged if the verdict
changes, the rubric says length is not merit and the report tests for it,
output must be JSON and anything unreadable is logged as an error instead of
a pass or fail, and the report warns when a model grades itself. Verdicts
are stored in a new `judge_results` SQL table beside the rule-based scores,
and new SQL queries give agreement per configuration and a "disagreements"
review queue; agreement is reported as Cohen's kappa because raw agreement
looks flattering when most answers share one label. On the mock runs the two
graders agree strongly (kappa 0.92 on correctness, 0.95 on hallucination),
but the real value was the 16 disagreements: reading each one showed the
judge right on 11 of 17 disputed labels. The rules miss invented numbers
that happen to appear elsewhere in the knowledge base, and some yes/no
facts accept any "no" in the answer; the judge, in turn, fails correct
answers that leave out secondary details. Those findings became concrete
fixes in the final milestone. As before, no API key was available, so the
judge numbers come from a deterministic mock judge and are labelled as such;
`--backend anthropic` runs a real judge.

## 2026-12-06 — Run 4 (cont.): results report generated from SQL

Built the reporting layer the way an analytics team would: SQL for the
numbers, pandas for shaping, a chart library for pictures. A new SQL query
returns the raw "k out of n" counts behind each headline rate (an error bar
needs the counts, not just the percentage), pandas attaches the 95%
intervals and turns everything into tables, and matplotlib draws two
charts: accuracy and hallucination per configuration with their error bars,
and results by question type. `python -m evalharness report` writes them to
`results/report.md` and `results/charts/`, together with where wrong
answers come from, the questions that fail in every configuration, and the
judge agreement table. The README's results tables are no longer typed by
hand: they sit between marker comments and `report --update-readme` refreshes
only those blocks, so the README can never drift from the data. Tests check
that the SQL-based intervals match the Python scorer's to four decimals and
that the README update leaves everything outside the markers untouched.
Regenerating changed no numbers, which is the point: the hand-copied tables
were right, and now they will stay right. Results are still from the mock
backend.

## 2026-12-07 — Run 5: Streamlit results dashboard

Added an interactive dashboard so a PM or interviewer can explore results
without reading Markdown or code (`python -m evalharness dashboard`). It has
four tabs: a scorecard with 95% interval whiskers, a Compare tab (pick
"before" and "after", see whether each change is real by the same paired
test as the CLI, and which questions were fixed or broken), a breakdown by
question type, and a case browser that shows any answer next to the
expected one with its missing facts and retrieved documents. The design
keeps the page dumb: every number comes from a small data layer that runs
named SQL queries (two new ones, `run_cases` and `paired_cases`) and is
unit-tested on its own, so the dashboard, the report and the CLI can never
disagree. Tests check that the paired test computed from SQL matches the
Python comparison to the last decimal, and Streamlit's test runner checks
that every tab renders. Getting that match exact surfaced a subtle point:
the bootstrap interval depends on case order, so the SQL keeps the run's
original order instead of sorting by id. Two product decisions: the
Compare tab defaults to two configurations on the same model and warns when
they differ (otherwise a model swap masquerades as a prompt win), and mock
rows carry a notice and can be hidden from the sidebar. The dashboard
already shows the real llama3.2 runs added on 2026-12-06. On those, adding
retrieval and the grounded prompt cuts hallucination from 44.6% to 2.7% but
raises false refusals to 31%, a real regression that only the paired view
makes obvious.

## 2026-12-07 — Run 5 (cont.): CI with a quality gate

Added continuous integration so the eval runs itself on every push. The
`run` command gained `--min-accuracy` and `--max-hallucination`: it exits
with an error when a run misses either threshold, which turns an evaluation
into a release check rather than a report someone has to remember to read.
The GitHub Actions workflow installs the project on Python 3.10 and 3.12,
runs a linter (ruff, limited to rules that catch real bugs such as unused
imports), the offline test suite, and then the gate on the shipping
configuration (RAG + prompt v2) with the mock backend: it must stay at or
above 75% accuracy and at or below 15% hallucination (today 82.0% and 9.5%,
so there is headroom for noise but not for a real slide). The eval run is
uploaded with each build so a failure can be inspected. No API keys are
needed, so this works for forks and costs nothing; the README explains how
the same step would gate real-model changes with a key held as a repository
secret. The first CI run passed on both Python versions.

## 2026-12-07 — Run 6: scorer fixes, re-score, real-model results, lessons learned

Final milestone. First I acted on the LLM-judge audit: the rule scorer now
checks numbers against the documents relevant to each question instead of
the whole knowledge base (so "a 14-day trial" is caught even though 14
appears in the refund policy), and nine yes/no questions that accepted any
"no" or "not" now need a denial about the right topic. Then I added a
`rescore` command that re-applies the scorer to saved answers without
calling a model, which isolates what a scoring change does. Re-scoring the
llama3.2 runs turned up two bugs that only a real model exposes: the old
scorer didn't know "Plus" is a plan (the knowledge base only uses it as a
heading), which made up all of the grounded prompt's earlier 2.7%
hallucination rate, and my first fix read citation markers like "[1]" as
invented numbers, briefly showing 25.7%. Both are fixed and tested. Final
llama3.2 picture: retrieval takes accuracy from 23% to 95%; the grounded
prompt takes hallucination from 16% to 0% but wrongly declines 31% of
answerable questions, and 11 of those 19 "refusals" actually contain the
right answer after a boilerplate "I don't know", which points to a prompt
fix rather than a model limit. The README results section now leads with
the real model (rows are labelled by model name and real models are listed
first), the grid reports were rebuilt from the saved runs with a new
`grid --from-saved` option, judge/rule disagreements fell from 16 to 8, and
the lessons-learned section is final. The interview point: the scorer is
itself a product with bugs, and you only find them by reading the flagged
answers before you report a number.
