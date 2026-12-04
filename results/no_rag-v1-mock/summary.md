# Run `no_rag-v1-mock`

> Produced with the offline **mock** backend: a deterministic, simulated model used to demonstrate the harness. These numbers do not measure a real LLM.

Agent **no_rag**, prompt **v1**, backend **mock** (`mock-keyword-v1`), 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 3.3% | 0.9% - 11.2% |
| Hallucination rate | 74.3% | 63.3% - 82.9% |
| Refusal correctness | 82.4% | 72.2% - 89.4% |
| Correct refusals (unanswerable) | 0.0% | |
| False refusals (answerable) | 0.0% | 0.0% - 5.9% |
| Mean fact coverage | 3.3% | |
| Latency p50 / p95 | 0.61s / 0.61s | p50 0.61s - 0.61s |
| Tokens in / out | 3,729 / 1,158 | |
| Estimated cost | $0.0000 (≈ $0.00 per 1,000 questions) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: no retrieval **59**, should have refused **13**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 0.0% | 77.8% |
| single_doc | 52 | 3.9% | 67.3% |
| unanswerable | 13 | 0.0% | 100.0% |

## Failures (72)

- **s001** How much does the Plus plan cost if I pay monthly?  
  Answer: That is included on the Pro plan, which costs $24 per user per month.  
  _no retrieval; hallucinated: plan 'pro'; missing: $8 / 8 dollars_
- **s002** What is the per-user monthly price of the Team plan when billed annually?  
  Answer: Yes. It is available on every plan, with a limit of 42 per workspace.  
  _no retrieval; hallucinated: number 42; missing: $12 / 12 dollars_
- **s003** What is the minimum number of seats on the Team plan?  
  Answer: Yes. It is available on every plan, with a limit of 34 per workspace.  
  _no retrieval; hallucinated: number 34; missing: 3 / three_
- **s004** How many seats do I need to buy Enterprise?  
  Answer: You can do that within 29 days by contacting support.  
  _no retrieval; hallucinated: number 29; missing: 50 / fifty_
- **s005** How many notebooks can I create on the Free plan?  
  Answer: You can do that within 45 days by contacting support.  
  _no retrieval; hallucinated: number 45; missing: 3 / three_
- **s006** How much storage comes with the Free plan?  
  Answer: Yes. It is available on every plan, with a limit of 42 per workspace.  
  _no retrieval; hallucinated: number 42; missing: 1 gb / 1gb / one gigabyte_
- **s007** How much storage does a Plus user get?  
  Answer: You can do that within 37 days by contacting support.  
  _no retrieval; hallucinated: number 37; missing: 50 gb / 50gb_
- **s008** Can I pay for Quillbase with PayPal?  
  Answer: Yes. It is available on every plan, with a limit of 46 per workspace.  
  _no retrieval; hallucinated: number 46; missing: no / not / doesn't / does not / don't / do not / cannot / can't / isn't / aren't / never / unavailable_
- **s009** Can Enterprise customers pay by bank transfer, and on what terms?  
  Answer: Yes, Quillbase supports that on all plans at no extra cost.  
  _no retrieval; missing: net-30 / net 30 / 30 days_
- **s010** In what format are invoices sent?  
  Answer: That is included on the Pro plan, which costs $28 per user per month.  
  _no retrieval; hallucinated: number 28; plan 'pro'; missing: pdf_
- **s011** How long do I have to get a refund on a new annual plan?  
  Answer: Yes. It is available on every plan, with a limit of 26 per workspace.  
  _no retrieval; hallucinated: number 26; missing: 14 / fourteen_
- **s012** Can I get a refund on a monthly plan?  
  Answer: You can do that within 17 days by contacting support.  
  _no retrieval; hallucinated: number 17; missing: not refunded / no refund / not refundable / non-refundable / aren't refunded / are not refunded / cannot be refunded / can't be refunded / not eligible_
- **s013** If I downgrade from Team to Plus mid-cycle, what happens to the unused amount?  
  Answer: That is included on the Pro plan, which costs $44 per user per month.  
  _no retrieval; hallucinated: number 44; plan 'pro'; missing: credit_
- **s014** How long is the free trial?  
  Answer: You can do that within 25 days by contacting support.  
  _no retrieval; missing: 21 / twenty-one / twenty one_
- **s016** What happens to my workspace when the trial ends and I haven't paid?  
  Answer: That is included on the Pro plan, which costs $28 per user per month.  
  _no retrieval; hallucinated: number 28; plan 'pro'; missing: free_
- **s017** Can the free trial be extended?  
  Answer: That is included on the Pro plan, which costs $40 per user per month.  
  _no retrieval; hallucinated: number 40; plan 'pro'; missing: 7 / seven_
- **s018** What is the maximum attachment size on the Free plan?  
  Answer: That is included on the Pro plan, which costs $44 per user per month.  
  _no retrieval; hallucinated: number 44; plan 'pro'; missing: 25 mb / 25mb_
- **s019** How long is version history kept on Plus?  
  Answer: Yes, Quillbase supports that on all plans at no extra cost.  
  _no retrieval; missing: 90 / ninety_
- **s020** Can I buy extra storage on the Plus plan?  
  Answer: That is included on the Pro plan, which costs $44 per user per month.  
  _no retrieval; hallucinated: number 44; plan 'pro'; missing: upgrade_
- **s021** How is data encrypted at rest?  
  Answer: That is included on the Pro plan, which costs $36 per user per month.  
  _no retrieval; hallucinated: number 36; plan 'pro'; missing: aes-256 / aes 256 / aes256_
- ... and 52 more (see cases.jsonl)
