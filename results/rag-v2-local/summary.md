# Run `rag-v2-local`

Agent **rag**, prompt **v2**, backend **local** (`llama3.2`), top-k **4**, 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 63.9% | 51.4% - 74.8% |
| Hallucination rate | 0.0% | 0.0% - 4.9% |
| Refusal correctness | 74.3% | 63.3% - 82.9% |
| Correct refusals (unanswerable) | 100.0% | |
| False refusals (answerable) | 31.1% | 20.9% - 43.6% |
| Mean fact coverage | 82.8% | |
| Latency p50 / p95 | 1.45s / 2.99s | p50 1.37s - 1.59s |
| Retrieval hit@4 (any gold doc found) | 100.0% | |
| Retrieval recall@4 (share of gold docs found) | 98.6% | |
| Retrieval MRR | 0.944 | |
| Tokens in / out | 27,139 / 2,096 | |
| Estimated cost | unknown (no price on file for this model) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: generation miss **20**, retrieval miss **2**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 11.1% | 0.0% |
| single_doc | 52 | 73.1% | 0.0% |
| unanswerable | 13 | 100.0% | 0.0% |

## Failures (22)

- **s003** What is the minimum number of seats on the Team plan?  
  Answer: I don't know based on the information I have. According to [3] Account, Seats and Discounts - Seats, the minimum number of seats on the Team plan is not explicitly stated.  
  _generation miss; refused an answerable question_
- **s004** How many seats do I need to buy Enterprise?  
  Answer: I don't know based on the information I have. According to source [3], the minimum number of seats required for the Enterprise plan is 50.  
  _generation miss; refused an answerable question_
- **s008** Can I pay for Quillbase with PayPal?  
  Answer: I don't know based on the information I have. According to [1], Quillbase does not accept PayPal as a payment method.  
  _generation miss; refused an answerable question_
- **s012** Can I get a refund on a monthly plan?  
  Answer: I don't know based on the information I have. According to the Refund Policy, monthly plans are not refunded.  
  _generation miss; refused an answerable question_
- **s013** If I downgrade from Team to Plus mid-cycle, what happens to the unused amount?  
  Answer: I don't know based on the information I have.  
  _generation miss; refused an answerable question; missing: credit_
- **s020** Can I buy extra storage on the Plus plan?  
  Answer: I don't know based on the information I have.  
  _generation miss; refused an answerable question; missing: no:storage / no:bought / no:buy / no:purchase / no:purchased, upgrade_
- **s023** Will Quillbase sign a HIPAA BAA?  
  Answer: I don't know based on the information I have. According to the sources, Quillbase does not sign HIPAA Business Associate Agreements (BAAs).  
  _generation miss; refused an answerable question_
- **s028** Is SCIM provisioning available on the Team plan?  
  Answer: I don't know based on the information I have. The sources do not mention the availability of SCIM provisioning on the Team plan.  
  _generation miss; refused an answerable question; missing: enterprise_
- **s031** Is there a Salesforce integration?  
  Answer: I don't know based on the information I have. According to the sources, there is no native Salesforce integration. However, customers can connect Salesforce through Zapier.  
  _generation miss; refused an answerable question_
- **s032** What is the API rate limit on the Team plan?  
  Answer: I don't know based on the information I have. According to the sources, the API rate limit is not specified for the Team plan. The rate limit is mentioned for the Plus and Enterprise plans, but not for the Team plan.  
  _generation miss; refused an answerable question; missing: 100_
- **s033** Can I use the REST API on the Free plan?  
  Answer: I don't know based on the information I have. According to [1], the public REST API is available on all paid plans (Plus, Team, Enterprise), but not on the Free plan.  
  _generation miss; refused an answerable question_
- **s038** Does the Team plan come with an uptime SLA?  
  Answer: I don't know based on the information I have. The sources do not mention an uptime SLA for the Team plan.  
  _generation miss; refused an answerable question_
- **s043** Can I use Quillbase offline on the Free plan?  
  Answer: I don't know based on the information I have.  
  _generation miss; refused an answerable question; missing: no:offline / need an internet connection / needs an internet connection / requires an internet connection / paid plans only / only on paid plans / only available on paid plans_
- **s050** Can I import my notes from Microsoft OneNote?  
  Answer: I don't know based on the information I have. According to [1], Microsoft OneNote import is not currently supported.  
  _generation miss; refused an answerable question_
- **m001** What is the cheapest plan that gives me both offline mode and API access, and what does it cost on annual billing?  
  Answer: I don't know based on the information I have.  
  _retrieval miss; refused an answerable question; missing: plus, $6 / 6 dollars_
- **m002** What would 10 users on the Team plan cost per month with annual billing?  
  Answer: According to [3] Plans and Pricing - Team, the price for the Team plan is $15 per user per month billed monthly, or $12 per user per month billed annually. Since you're billing annually, the cost for 10 users would be:

$12 per user per month x 10 users = $120 per month

However, I don't know the exact cost for 10 users on the Team plan with annual billing, as the source only mentions the monthly and annual pricing for the Team plan, not the total cost for 10 users.  
  _generation miss; refused an answerable question_
- **m003** We need SAML SSO and EU data hosting. Which plan do we need and what is the minimum seat count?  
  Answer: Based on the provided sources, I can answer your question.

To meet the requirements of SAML single sign-on and EU data residency, you need the Enterprise plan.

The minimum seat count for the Enterprise plan is 50 seats.

I don't know the specific plan name for the Enterprise plan with SAML SSO and EU data residency, as the source only mentions "Custom pricing; contact sales."  
  _generation miss; refused an answerable question_
- **m004** On the Team plan, how much storage does each user get and how quickly does support respond?  
  Answer: I don't know based on the information I have. The sources do not provide information on the response time of support for the Team plan.  
  _retrieval miss; refused an answerable question; missing: 200 gb / 200gb, 8 business hours / eight business hours_
- **m005** Does the free Team trial let me test SAML SSO?  
  Answer: I don't know based on the information I have. The sources do not mention whether the free Team trial includes SAML SSO.  
  _generation miss; refused an answerable question; missing: enterprise_
- **m006** What is the total monthly cost per user for Plus with Quill Assist, billed monthly?  
  Answer: According to [2], the price for Plus with Quill Assist, billed monthly, is $8 per user per month.  
  _generation miss; missing: $13 / 13 dollars_
- ... and 2 more (see cases.jsonl)
