# Experiment grid

74 golden cases, backend `local`, top-k 4 for RAG.

| Config | Accuracy | Hallucination | Refusal correctness | False refusals | Retrieval recall | p50 | p95 |
|---|---|---|---|---|---|---|---|
| no_rag-v1-local | 24.6% [16%-37%] | 44.6% [34%-56%] | 82.4% [72%-89%] | 0.0% [0%-6%] | n/a | 2.24s | 4.32s |
| no_rag-v2-local | 0.0% [0%-6%] | 0.0% [0%-5%] | 17.6% [11%-28%] | 100.0% [94%-100%] | n/a | 0.43s | 0.49s |
| rag-v1-local | 95.1% [87%-98%] | 21.6% [14%-32%] | 85.1% [75%-91%] | 1.6% [0%-9%] | 98.6% | 1.96s | 4.87s |
| rag-v2-local | 63.9% [51%-75%] | 2.7% [1%-9%] | 74.3% [63%-83%] | 31.1% [21%-44%] | 98.6% | 1.45s | 2.99s |

Rates show the value with its 95% Wilson interval in brackets. Whether a *difference* between two configurations is real is answered by the paired tests in the comparison sections below.

Failure stages (incorrect cases by cause):

- no_rag-v1-local: no retrieval 46, should have refused 13
- no_rag-v2-local: no retrieval 61
- rag-v1-local: generation miss 1, retrieval miss 2, should have refused 10
- rag-v2-local: generation miss 20, retrieval miss 2

# Effect of adding retrieval (RAG)

## `no_rag-v1-local` → `rag-v1-local`

| Metric | no_rag-v1-local | rag-v1-local | Change |
|---|---|---|---|
| Accuracy (answerable) | 24.6% | 95.1% | +70.5 pts ✅ |
| Hallucination rate | 44.6% | 21.6% | -23.0 pts ✅ |
| Refusal correctness | 82.4% | 85.1% | +2.7 pts ✅ |
| False refusals | 0.0% | 1.6% | +1.6 pts ⚠️ |
| Latency p50 (s) | 2.24 | 1.96 | -0.28s ✅ |
| Latency p95 (s) | 4.32 | 4.87 | +0.56s ⚠️ |

| Category (correct) | no_rag-v1-local | rag-v1-local | Change |
|---|---|---|---|
| multi_doc | 0.0% | 66.7% | +66.7 pts |
| single_doc | 28.8% | 100.0% | +71.2 pts |
| unanswerable | 0.0% | 23.1% | +23.1 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | +70.5 pts | +59.0 to +82.0 pts | 0 / 43 | <0.001 | real improvement |
| Hallucination rate | -23.0 pts | -33.8 to -13.5 pts | 17 / 0 | <0.001 | real improvement |
| Refusal correctness | +2.7 pts | -2.7 to +8.1 pts | 1 / 3 | 0.625 | could be noise |
| False refusals | +1.6 pts | +0.0 to +6.6 pts | 0 / 1 | 1.000 | could be noise |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 0**

**Fixes (wrong → right): 46**
- `s001` (single_doc) How much does the Plus plan cost if I pay monthly?
- `s003` (single_doc) What is the minimum number of seats on the Team plan?
- `s004` (single_doc) How many seats do I need to buy Enterprise?
- `s005` (single_doc) How many notebooks can I create on the Free plan?
- `s006` (single_doc) How much storage comes with the Free plan?
- `s007` (single_doc) How much storage does a Plus user get?
- `s008` (single_doc) Can I pay for Quillbase with PayPal?
- `s009` (single_doc) Can Enterprise customers pay by bank transfer, and on what terms?
- `s011` (single_doc) How long do I have to get a refund on a new annual plan?
- `s012` (single_doc) Can I get a refund on a monthly plan?
- ... and 36 more

**New hallucinations: 0**

# Effect of the grounded prompt, with RAG

## `rag-v1-local` → `rag-v2-local`

| Metric | rag-v1-local | rag-v2-local | Change |
|---|---|---|---|
| Accuracy (answerable) | 95.1% | 63.9% | -31.1 pts ⚠️ |
| Hallucination rate | 21.6% | 2.7% | -18.9 pts ✅ |
| Refusal correctness | 85.1% | 74.3% | -10.8 pts ⚠️ |
| False refusals | 1.6% | 31.1% | +29.5 pts ⚠️ |
| Latency p50 (s) | 1.96 | 1.45 | -0.51s ✅ |
| Latency p95 (s) | 4.87 | 2.99 | -1.89s ✅ |

| Category (correct) | rag-v1-local | rag-v2-local | Change |
|---|---|---|---|
| multi_doc | 66.7% | 11.1% | -55.6 pts |
| single_doc | 100.0% | 73.1% | -26.9 pts |
| unanswerable | 23.1% | 100.0% | +76.9 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | -31.1 pts | -42.6 to -19.7 pts | 19 / 0 | <0.001 | real regression |
| Hallucination rate | -18.9 pts | -28.4 to -10.8 pts | 14 / 0 | <0.001 | real improvement |
| Refusal correctness | -10.8 pts | -24.3 to +2.7 pts | 18 / 10 | 0.185 | could be noise |
| False refusals | +29.5 pts | +18.0 to +41.0 pts | 0 / 18 | <0.001 | real regression |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 19**
- `s003` (single_doc) What is the minimum number of seats on the Team plan?
- `s004` (single_doc) How many seats do I need to buy Enterprise?
- `s008` (single_doc) Can I pay for Quillbase with PayPal?
- `s012` (single_doc) Can I get a refund on a monthly plan?
- `s013` (single_doc) If I downgrade from Team to Plus mid-cycle, what happens to the unused amount?
- `s020` (single_doc) Can I buy extra storage on the Plus plan?
- `s023` (single_doc) Will Quillbase sign a HIPAA BAA?
- `s028` (single_doc) Is SCIM provisioning available on the Team plan?
- `s031` (single_doc) Is there a Salesforce integration?
- `s032` (single_doc) What is the API rate limit on the Team plan?
- ... and 9 more

**Fixes (wrong → right): 10**
- `u001` (unanswerable) Does Quillbase have a native Jira integration?
- `u002` (unanswerable) Who is the CEO of Quillbase?
- `u003` (unanswerable) What is the phone number for Quillbase support?
- `u004` (unanswerable) Is Quillbase ISO 27001 certified?
- `u005` (unanswerable) Which programming languages have official Quillbase API SDKs?
- `u008` (unanswerable) Does Quillbase support handwriting recognition?
- `u009` (unanswerable) What was Quillbase's actual uptime last month?
- `u011` (unanswerable) Which AI model provider powers Quill Assist?
- `u012` (unanswerable) How many customers use Quillbase?
- `u013` (unanswerable) Is there an Apple Watch app?

**New hallucinations: 0**

# Baseline vs best configuration

## `no_rag-v1-local` → `rag-v2-local`

| Metric | no_rag-v1-local | rag-v2-local | Change |
|---|---|---|---|
| Accuracy (answerable) | 24.6% | 63.9% | +39.3 pts ✅ |
| Hallucination rate | 44.6% | 2.7% | -41.9 pts ✅ |
| Refusal correctness | 82.4% | 74.3% | -8.1 pts ⚠️ |
| False refusals | 0.0% | 31.1% | +31.1 pts ⚠️ |
| Latency p50 (s) | 2.24 | 1.45 | -0.79s ✅ |
| Latency p95 (s) | 4.32 | 2.99 | -1.33s ✅ |

| Category (correct) | no_rag-v1-local | rag-v2-local | Change |
|---|---|---|---|
| multi_doc | 0.0% | 11.1% | +11.1 pts |
| single_doc | 28.8% | 73.1% | +44.2 pts |
| unanswerable | 0.0% | 100.0% | +100.0 pts |

**Is the difference real?** Paired test on the same cases (95% interval on the change; exact McNemar p-value).

| Metric | Change | 95% interval | Only A / only B | p-value | Verdict |
|---|---|---|---|---|---|
| Accuracy (answerable) | +39.3 pts | +24.6 to +54.1 pts | 3 / 27 | <0.001 | real improvement |
| Hallucination rate | -41.9 pts | -52.7 to -31.1 pts | 31 / 0 | <0.001 | real improvement |
| Refusal correctness | -8.1 pts | -21.7 to +6.8 pts | 19 / 13 | 0.377 | could be noise |
| False refusals | +31.1 pts | +19.7 to +42.6 pts | 0 / 19 | <0.001 | real regression |

_The verdict follows the exact test. When only a handful of cases differ, the bootstrap interval can be over-confident and exclude zero while the exact test does not; treat such a result as a signal to collect more cases._

**Regressions (right → wrong): 3**
- `s020` (single_doc) Can I buy extra storage on the Plus plan?
- `s032` (single_doc) What is the API rate limit on the Team plan?
- `s033` (single_doc) Can I use the REST API on the Free plan?

**Fixes (wrong → right): 40**
- `s001` (single_doc) How much does the Plus plan cost if I pay monthly?
- `s005` (single_doc) How many notebooks can I create on the Free plan?
- `s006` (single_doc) How much storage comes with the Free plan?
- `s007` (single_doc) How much storage does a Plus user get?
- `s009` (single_doc) Can Enterprise customers pay by bank transfer, and on what terms?
- `s011` (single_doc) How long do I have to get a refund on a new annual plan?
- `s014` (single_doc) How long is the free trial?
- `s018` (single_doc) What is the maximum attachment size on the Free plan?
- `s019` (single_doc) How long is version history kept on Plus?
- `s022` (single_doc) Do you have a SOC 2 report, and how can I get it?
- ... and 30 more

**New hallucinations: 0**
