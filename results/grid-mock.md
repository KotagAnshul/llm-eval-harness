# Experiment grid

> Produced with the offline **mock** backend: a deterministic, simulated model used to demonstrate the harness. These numbers do not measure a real LLM.

74 golden cases, backend `mock` (model `mock-keyword-v1`), top-k 4 for RAG.

| Config | Accuracy | Hallucination | Refusal correctness | False refusals | Retrieval recall | p50 | p95 |
|---|---|---|---|---|---|---|---|
| no_rag-v1-mock | 1.6% [0%-9%] | 82.4% [72%-89%] | 82.4% [72%-89%] | 0.0% [0%-6%] | n/a | 0.61s | 0.61s |
| no_rag-v2-mock | 0.0% [0%-6%] | 0.0% [0%-5%] | 17.6% [11%-28%] | 100.0% [94%-100%] | n/a | 0.86s | 0.86s |
| rag-v1-mock | 85.2% [74%-92%] | 17.6% [11%-28%] | 82.4% [72%-89%] | 0.0% [0%-6%] | 98.6% | 1.52s | 2.06s |
| rag-v2-mock | 83.6% [72%-91%] | 9.5% [5%-18%] | 83.8% [74%-90%] | 8.2% [4%-18%] | 98.6% | 1.54s | 2.09s |

Rates show the value with its 95% Wilson interval in brackets. Whether a *difference* between two configurations is real is answered by the paired tests in the comparison sections below.

Failure stages (incorrect cases by cause):

- no_rag-v1-mock: no retrieval 60, should have refused 13
- no_rag-v2-mock: no retrieval 61
- rag-v1-mock: generation miss 7, retrieval miss 2, should have refused 13
- rag-v2-mock: generation miss 8, retrieval miss 2, should have refused 7

# Effect of adding retrieval (RAG)

## `no_rag-v1-mock` → `rag-v1-mock`

| Metric | no_rag-v1-mock | rag-v1-mock | Change |
|---|---|---|---|
| Accuracy (answerable) | 1.6% | 85.2% | +83.6 pts ✅ |
| Hallucination rate | 82.4% | 17.6% | -64.9 pts ✅ |
| Refusal correctness | 82.4% | 82.4% | +0.0 pts |
| False refusals | 0.0% | 0.0% | +0.0 pts |
| Latency p50 (s) | 0.61 | 1.52 | +0.91s ⚠️ |
| Latency p95 (s) | 0.61 | 2.06 | +1.45s ⚠️ |

| Category (correct) | no_rag-v1-mock | rag-v1-mock | Change |
|---|---|---|---|
| multi_doc | 0.0% | 22.2% | +22.2 pts |
| single_doc | 1.9% | 96.2% | +94.2 pts |
| unanswerable | 0.0% | 0.0% | +0.0 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | +83.6 pts | +73.8 to +93.4 pts | 0 / 51 | <0.001 | real improvement |
| Hallucination rate | -64.9 pts | -75.7 to -54.1 pts | 48 / 0 | <0.001 | real improvement |
| Refusal correctness | +0.0 pts | +0.0 to +0.0 pts | 0 / 0 | 1.000 | no change |
| False refusals | +0.0 pts | +0.0 to +0.0 pts | 0 / 0 | 1.000 | no change |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 0**

**Fixes (wrong → right): 51**
- `s001` (single_doc) How much does the Plus plan cost if I pay monthly?
- `s002` (single_doc) What is the per-user monthly price of the Team plan when billed annually?
- `s003` (single_doc) What is the minimum number of seats on the Team plan?
- `s004` (single_doc) How many seats do I need to buy Enterprise?
- `s005` (single_doc) How many notebooks can I create on the Free plan?
- `s006` (single_doc) How much storage comes with the Free plan?
- `s007` (single_doc) How much storage does a Plus user get?
- `s008` (single_doc) Can I pay for Quillbase with PayPal?
- `s009` (single_doc) Can Enterprise customers pay by bank transfer, and on what terms?
- `s010` (single_doc) In what format are invoices sent?
- ... and 41 more

**New hallucinations: 0**

# Effect of the grounded prompt, with RAG

## `rag-v1-mock` → `rag-v2-mock`

| Metric | rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| Accuracy (answerable) | 85.2% | 83.6% | -1.6 pts ⚠️ |
| Hallucination rate | 17.6% | 9.5% | -8.1 pts ✅ |
| Refusal correctness | 82.4% | 83.8% | +1.4 pts ✅ |
| False refusals | 0.0% | 8.2% | +8.2 pts ⚠️ |
| Latency p50 (s) | 1.52 | 1.54 | +0.03s ⚠️ |
| Latency p95 (s) | 2.06 | 2.09 | +0.03s ⚠️ |

| Category (correct) | rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| multi_doc | 22.2% | 22.2% | +0.0 pts |
| single_doc | 96.2% | 94.2% | -1.9 pts |
| unanswerable | 0.0% | 46.2% | +46.2 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | -1.6 pts | -4.9 to +0.0 pts | 1 / 0 | 1.000 | could be noise |
| Hallucination rate | -8.1 pts | -14.9 to -2.7 pts | 6 / 0 | 0.031 | real improvement |
| Refusal correctness | +1.4 pts | -6.8 to +9.5 pts | 5 / 6 | 1.000 | could be noise |
| False refusals | +8.2 pts | +1.6 to +14.8 pts | 0 / 5 | 0.062 | could be noise |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 1**
- `s010` (single_doc) In what format are invoices sent?

**Fixes (wrong → right): 6**
- `u004` (unanswerable) Is Quillbase ISO 27001 certified?
- `u005` (unanswerable) Which programming languages have official Quillbase API SDKs?
- `u006` (unanswerable) What year was Quillbase founded?
- `u009` (unanswerable) What was Quillbase's actual uptime last month?
- `u010` (unanswerable) Is Quillbase FedRAMP authorized?
- `u013` (unanswerable) Is there an Apple Watch app?

**New hallucinations: 0**

# Baseline vs best configuration

## `no_rag-v1-mock` → `rag-v2-mock`

| Metric | no_rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| Accuracy (answerable) | 1.6% | 83.6% | +82.0 pts ✅ |
| Hallucination rate | 82.4% | 9.5% | -73.0 pts ✅ |
| Refusal correctness | 82.4% | 83.8% | +1.4 pts ✅ |
| False refusals | 0.0% | 8.2% | +8.2 pts ⚠️ |
| Latency p50 (s) | 0.61 | 1.54 | +0.94s ⚠️ |
| Latency p95 (s) | 0.61 | 2.09 | +1.48s ⚠️ |

| Category (correct) | no_rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| multi_doc | 0.0% | 22.2% | +22.2 pts |
| single_doc | 1.9% | 94.2% | +92.3 pts |
| unanswerable | 0.0% | 46.2% | +46.2 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | +82.0 pts | +72.1 to +91.8 pts | 0 / 50 | <0.001 | real improvement |
| Hallucination rate | -73.0 pts | -82.4 to -62.2 pts | 54 / 0 | <0.001 | real improvement |
| Refusal correctness | +1.4 pts | -6.8 to +9.5 pts | 5 / 6 | 1.000 | could be noise |
| False refusals | +8.2 pts | +1.6 to +14.8 pts | 0 / 5 | 0.062 | could be noise |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 0**

**Fixes (wrong → right): 56**
- `s001` (single_doc) How much does the Plus plan cost if I pay monthly?
- `s002` (single_doc) What is the per-user monthly price of the Team plan when billed annually?
- `s003` (single_doc) What is the minimum number of seats on the Team plan?
- `s004` (single_doc) How many seats do I need to buy Enterprise?
- `s005` (single_doc) How many notebooks can I create on the Free plan?
- `s006` (single_doc) How much storage comes with the Free plan?
- `s007` (single_doc) How much storage does a Plus user get?
- `s008` (single_doc) Can I pay for Quillbase with PayPal?
- `s009` (single_doc) Can Enterprise customers pay by bank transfer, and on what terms?
- `s011` (single_doc) How long do I have to get a refund on a new annual plan?
- ... and 46 more

**New hallucinations: 0**
