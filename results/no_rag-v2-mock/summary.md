# Run `no_rag-v2-mock`

> Produced with the offline **mock** backend: a deterministic, simulated model used to demonstrate the harness. These numbers do not measure a real LLM.

Agent **no_rag**, prompt **v2**, backend **mock** (`mock-keyword-v1`), 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 0.0% | 0.0% - 5.9% |
| Hallucination rate | 0.0% | 0.0% - 4.9% |
| Refusal correctness | 17.6% | 10.6% - 27.8% |
| Correct refusals (unanswerable) | 100.0% | |
| False refusals (answerable) | 100.0% | 94.1% - 100.0% |
| Mean fact coverage | 0.0% | |
| Latency p50 / p95 | 0.86s / 0.86s | p50 0.86s - 0.86s |
| Tokens in / out | 8,761 / 2,072 | |
| Estimated cost | $0.0000 (≈ $0.00 per 1,000 questions) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: no retrieval **61**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 0.0% | 0.0% |
| single_doc | 52 | 0.0% | 0.0% |
| unanswerable | 13 | 100.0% | 0.0% |

## Failures (61)

- **s001** How much does the Plus plan cost if I pay monthly?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: $8 / 8 dollars_
- **s002** What is the per-user monthly price of the Team plan when billed annually?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: $12 / 12 dollars_
- **s003** What is the minimum number of seats on the Team plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 3 / three_
- **s004** How many seats do I need to buy Enterprise?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 50 / fifty_
- **s005** How many notebooks can I create on the Free plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 3 / three_
- **s006** How much storage comes with the Free plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 1 gb / 1gb / one gigabyte_
- **s007** How much storage does a Plus user get?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 50 gb / 50gb_
- **s008** Can I pay for Quillbase with PayPal?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: no:paypal_
- **s009** Can Enterprise customers pay by bank transfer, and on what terms?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: net-30 / net 30 / 30 days_
- **s010** In what format are invoices sent?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: pdf_
- **s011** How long do I have to get a refund on a new annual plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 14 / fourteen_
- **s012** Can I get a refund on a monthly plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: not refunded / no refund / not refundable / non-refundable / aren't refunded / are not refunded / cannot be refunded / can't be refunded / not eligible_
- **s013** If I downgrade from Team to Plus mid-cycle, what happens to the unused amount?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: credit_
- **s014** How long is the free trial?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 21 / twenty-one / twenty one_
- **s015** Do I need a credit card to start the trial?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: no:credit card_
- **s016** What happens to my workspace when the trial ends and I haven't paid?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: free_
- **s017** Can the free trial be extended?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 7 / seven_
- **s018** What is the maximum attachment size on the Free plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 25 mb / 25mb_
- **s019** How long is version history kept on Plus?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: 90 / ninety_
- **s020** Can I buy extra storage on the Plus plan?  
  Answer: I don't know based on the information I have. I can connect you with a member of the Quillbase team who can help.  
  _no retrieval; refused an answerable question; missing: no:storage / no:bought / no:buy / no:purchase / no:purchased, upgrade_
- ... and 41 more (see cases.jsonl)
