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
