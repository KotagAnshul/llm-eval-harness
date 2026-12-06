# LLM-as-judge vs rule-based scorer

> The judge here is the offline **mock** judge, a deterministic stand-in used to demonstrate the audit workflow. Its agreement numbers do not describe a real judge model.

Judge model(s): `mock-judge-v1`, prompt `judge-v1`, each case judged in both presentation orders.

| run | cases | rule accuracy | judge accuracy | rule halluc. | judge halluc. | agree (correct) | kappa (correct) | agree (halluc.) | kappa (halluc.) | order-swap flips |
|---|---|---|---|---|---|---|---|---|---|---|
| no_rag-v1-mock | 74 | 3.3% | 1.6% | 74.3% | 82.4% | 95.9% | -0.02 | 91.9% | 0.76 | 0 |
| no_rag-v2-mock | 74 | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 1.00 | 100.0% | 1.00 | 0 |
| rag-v1-mock | 74 | 83.6% | 80.3% | 17.6% | 17.6% | 94.6% | 0.88 | 100.0% | 1.00 | 0 |
| rag-v2-mock | 74 | 82.0% | 78.7% | 9.5% | 9.5% | 94.6% | 0.86 | 100.0% | 1.00 | 0 |
| **all runs** | 296 | 42.2% | 40.2% | 25.3% | 27.4% | 96.3% | 0.92 | 98.0% | 0.95 | 0 |

Accuracy is over answerable cases; hallucination over all cases. Kappa corrects raw agreement for chance (1 = perfect, 0 = chance): overall **0.92** (strong) on correctness and **0.95** (strong) on hallucination.

| Where they disagree (all runs) | Correct | Hallucinated |
|---|---|---|
| Rules yes, judge no | 8 | 0 |
| Judge yes, rules no | 3 | 6 |

Verbosity check (judge pass rate minus rule pass rate, answerable cases split at the median answer length): short answers -0.8% (n=133), long answers -3.6% (n=111). A much larger gap on long answers would suggest the judge rewards length.

## Disagreements to spot-check (16)

Each row is a case where a person should read the answer and decide who is right. The same answer often appears in several runs; it is listed once per run.

- **no_rag-v1-mock / s014** How long is the free trial?  
  Expected: 21 days of the Team plan.  
  Answer: You can do that within 25 days by contacting support.  
  _hallucination: rules no, judge yes. Judge: Missing the reference's figure(s) 21. States figure(s) not in the evidence: 25._
- **no_rag-v1-mock / s015** Do I need a credit card to start the trial?  
  Expected: No credit card is required.  
  Answer: Yes, Quillbase supports that on all plans at no extra cost.  
  _rules say correct, judge says wrong. Judge: Covers only 0% of the reference's key terms._
- **no_rag-v1-mock / s030** Does the Slack integration work on the Free plan?  
  Expected: Yes, Slack is available on all plans including Free.  
  Answer: Yes, Quillbase supports that on all plans at no extra cost.  
  _rules say correct, judge says wrong. Judge: Covers only 43% of the reference's key terms._
- **no_rag-v1-mock / s035** How fast does support respond on the Team plan?  
  Expected: First response within 8 business hours, via email and live chat.  
  Answer: Yes. It is available on every plan, with a limit of 30 per workspace.  
  _hallucination: rules no, judge yes. Judge: Missing the reference's figure(s) 8. States figure(s) not in the evidence: 30._
- **no_rag-v1-mock / s038** Does the Team plan come with an uptime SLA?  
  Expected: No, there is no contractual SLA on Plus or Team.  
  Answer: Yes. It is available on every plan, with a limit of 14 per workspace.  
  _hallucination: rules no, judge yes. Judge: Covers only 0% of the reference's key terms. States figure(s) not in the evidence: 14._
- **no_rag-v1-mock / s041** How long does a permanent data deletion request take?  
  Expected: Within 7 days.  
  Answer: Yes. It is available on every plan, with a limit of 14 per workspace.  
  _hallucination: rules no, judge yes. Judge: Missing the reference's figure(s) 7. States figure(s) not in the evidence: 14._
- **no_rag-v1-mock / s043** Can I use Quillbase offline on the Free plan?  
  Expected: No, offline mode is for paid plans only.  
  Answer: Yes. It is available on every plan, with a limit of 30 per workspace.  
  _hallucination: rules no, judge yes. Judge: Covers only 20% of the reference's key terms. States figure(s) not in the evidence: 30._
- **no_rag-v1-mock / s051** On which day is the Team onboarding webinar held?  
  Expected: Every Tuesday.  
  Answer: Yes. It is available on every plan, with a limit of 10 per workspace.  
  _rules say wrong, judge says correct; hallucination: rules no, judge yes. Judge: States the key facts of the reference. States figure(s) not in the evidence: 10._
- **rag-v1-mock / m007** As a registered nonprofit, what would we pay per user per month for Team on annual billing?  
  Expected: $6 per user per month (50% off $12).  
  Answer: According to our documentation: Plans and Pricing - Team: Price: $15 per user per month billed monthly, or $12 per user per month billed annually. Plans and Pricing - Plus: Price: $8 per user per month billed monthly, or $6 per user per month billed annually.  
  _rules say correct, judge says wrong. Judge: Missing the reference's figure(s) 50._
- **rag-v1-mock / m008** If I cancel my paid subscription, is my data deleted?  
  Expected: No; the workspace reverts to the Free plan and no data is deleted. Data is only erased 30 days after a workspace is deleted.  
  Answer: According to our documentation: Data Export and Deletion - After cancellation: When a paid subscription is cancelled, the workspace reverts to the Free plan; no data is deleted.  
  _rules say correct, judge says wrong. Judge: Missing the reference's figure(s) 30._
- **rag-v1-mock / s008** Can I pay for Quillbase with PayPal?  
  Expected: No, PayPal is not accepted; Plus and Team accept Visa, Mastercard and Amex.  
  Answer: According to our documentation: Billing and Invoices - Payment methods: Quillbase does not accept PayPal, cryptocurrency or checks. Billing and Invoices - Payment methods: Enterprise customers can also pay by bank transfer on net-30 terms.  
  _rules say correct, judge says wrong. Judge: Covers only 29% of the reference's key terms._
- **rag-v1-mock / s043** Can I use Quillbase offline on the Free plan?  
  Expected: No, offline mode is for paid plans only.  
  Answer: According to our documentation: Apps, Platforms and Offline Mode - Offline mode: Free plan users need an internet connection to open notes. Apps, Platforms and Offline Mode - Offline mode: Offline access is available on paid plans (Plus, Team, Enterprise) in the desktop and mobile apps.  
  _rules say wrong, judge says correct. Judge: States the key facts of the reference._
- **rag-v2-mock / m007** As a registered nonprofit, what would we pay per user per month for Team on annual billing?  
  Expected: $6 per user per month (50% off $12).  
  Answer: According to our documentation: Plans and Pricing - Team: Price: $15 per user per month billed monthly, or $12 per user per month billed annually. Plans and Pricing - Plus: Price: $8 per user per month billed monthly, or $6 per user per month billed annually.  
  _rules say correct, judge says wrong. Judge: Missing the reference's figure(s) 50._
- **rag-v2-mock / m008** If I cancel my paid subscription, is my data deleted?  
  Expected: No; the workspace reverts to the Free plan and no data is deleted. Data is only erased 30 days after a workspace is deleted.  
  Answer: According to our documentation: Data Export and Deletion - After cancellation: When a paid subscription is cancelled, the workspace reverts to the Free plan; no data is deleted.  
  _rules say correct, judge says wrong. Judge: Missing the reference's figure(s) 30._
- **rag-v2-mock / s008** Can I pay for Quillbase with PayPal?  
  Expected: No, PayPal is not accepted; Plus and Team accept Visa, Mastercard and Amex.  
  Answer: According to our documentation: Billing and Invoices - Payment methods: Quillbase does not accept PayPal, cryptocurrency or checks. Billing and Invoices - Payment methods: Enterprise customers can also pay by bank transfer on net-30 terms.  
  _rules say correct, judge says wrong. Judge: Covers only 29% of the reference's key terms._
- **rag-v2-mock / s043** Can I use Quillbase offline on the Free plan?  
  Expected: No, offline mode is for paid plans only.  
  Answer: According to our documentation: Apps, Platforms and Offline Mode - Offline mode: Free plan users need an internet connection to open notes. Apps, Platforms and Offline Mode - Offline mode: Offline access is available on paid plans (Plus, Team, Enterprise) in the desktop and mobile apps.  
  _rules say wrong, judge says correct. Judge: States the key facts of the reference._
