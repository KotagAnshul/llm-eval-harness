# Experiment grid

> Produced with the offline **mock** backend: a deterministic, simulated model used to demonstrate the harness. These numbers do not measure a real LLM.

74 golden cases, backend `mock`, top-k 4 for RAG.

| Config | Accuracy | Hallucination | Refusal correctness | False refusals | Retrieval recall | p50 | p95 |
|---|---|---|---|---|---|---|---|
| no_rag-v1-mock | 3.3% | 74.3% | 82.4% | 0.0% | n/a | 0.61s | 0.61s |
| no_rag-v2-mock | 0.0% | 0.0% | 17.6% | 100.0% | n/a | 0.86s | 0.86s |
| rag-v1-mock | 83.6% | 17.6% | 82.4% | 0.0% | 98.6% | 1.52s | 2.06s |
| rag-v2-mock | 82.0% | 9.5% | 83.8% | 8.2% | 98.6% | 1.54s | 2.09s |

Failure stages (incorrect cases by cause):

- no_rag-v1-mock: no retrieval 59, should have refused 13
- no_rag-v2-mock: no retrieval 61
- rag-v1-mock: generation miss 8, retrieval miss 2, should have refused 13
- rag-v2-mock: generation miss 9, retrieval miss 2, should have refused 7

# Effect of adding retrieval (RAG)

## `no_rag-v1-mock` → `rag-v1-mock`

| Metric | no_rag-v1-mock | rag-v1-mock | Change |
|---|---|---|---|
| Accuracy (answerable) | 3.3% | 83.6% | +80.3 pts ✅ |
| Hallucination rate | 74.3% | 17.6% | -56.8 pts ✅ |
| Refusal correctness | 82.4% | 82.4% | +0.0 pts |
| False refusals | 0.0% | 0.0% | +0.0 pts |
| Latency p50 (s) | 0.61 | 1.52 | +0.91s ⚠️ |
| Latency p95 (s) | 0.61 | 2.06 | +1.45s ⚠️ |

| Category (correct) | no_rag-v1-mock | rag-v1-mock | Change |
|---|---|---|---|
| multi_doc | 0.0% | 22.2% | +22.2 pts |
| single_doc | 3.9% | 94.2% | +90.4 pts |
| unanswerable | 0.0% | 0.0% | +0.0 pts |

**Regressions (right → wrong): 0**

**Fixes (wrong → right): 49**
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
- ... and 39 more

**New hallucinations: 0**

# Effect of the grounded prompt, with RAG

## `rag-v1-mock` → `rag-v2-mock`

| Metric | rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| Accuracy (answerable) | 83.6% | 82.0% | -1.6 pts ⚠️ |
| Hallucination rate | 17.6% | 9.5% | -8.1 pts ✅ |
| Refusal correctness | 82.4% | 83.8% | +1.4 pts ✅ |
| False refusals | 0.0% | 8.2% | +8.2 pts ⚠️ |
| Latency p50 (s) | 1.52 | 1.54 | +0.03s ⚠️ |
| Latency p95 (s) | 2.06 | 2.09 | +0.03s ⚠️ |

| Category (correct) | rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| multi_doc | 22.2% | 22.2% | +0.0 pts |
| single_doc | 94.2% | 92.3% | -1.9 pts |
| unanswerable | 0.0% | 46.2% | +46.2 pts |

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
| Accuracy (answerable) | 3.3% | 82.0% | +78.7 pts ✅ |
| Hallucination rate | 74.3% | 9.5% | -64.9 pts ✅ |
| Refusal correctness | 82.4% | 83.8% | +1.4 pts ✅ |
| False refusals | 0.0% | 8.2% | +8.2 pts ⚠️ |
| Latency p50 (s) | 0.61 | 1.54 | +0.94s ⚠️ |
| Latency p95 (s) | 0.61 | 2.09 | +1.48s ⚠️ |

| Category (correct) | no_rag-v1-mock | rag-v2-mock | Change |
|---|---|---|---|
| multi_doc | 0.0% | 22.2% | +22.2 pts |
| single_doc | 3.9% | 92.3% | +88.5 pts |
| unanswerable | 0.0% | 46.2% | +46.2 pts |

**Regressions (right → wrong): 0**

**Fixes (wrong → right): 54**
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
- ... and 44 more

**New hallucinations: 0**
