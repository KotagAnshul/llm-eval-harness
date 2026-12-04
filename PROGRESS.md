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
