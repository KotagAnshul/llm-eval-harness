# LLM-as-judge vs rule-based scorer

> The judge here is the offline **mock** judge, a deterministic stand-in used to demonstrate the audit workflow. Its agreement numbers do not describe a real judge model.

Judge model(s): `mock-judge-v1`, prompt `judge-v1`, each case judged in both presentation orders.

| run | cases | rule accuracy | judge accuracy | rule halluc. | judge halluc. | agree (correct) | kappa (correct) | agree (halluc.) | kappa (halluc.) | order-swap flips |
|---|---|---|---|---|---|---|---|---|---|---|
| no_rag-v1-mock | 74 | 1.6% | 1.6% | 82.4% | 82.4% | 97.3% | -0.01 | 100.0% | 1.00 | 0 |
| no_rag-v2-mock | 74 | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 1.00 | 100.0% | 1.00 | 0 |
| rag-v1-mock | 74 | 85.2% | 80.3% | 17.6% | 17.6% | 95.9% | 0.91 | 100.0% | 1.00 | 0 |
| rag-v2-mock | 74 | 83.6% | 78.7% | 9.5% | 9.5% | 95.9% | 0.89 | 100.0% | 1.00 | 0 |
| **all runs** | 296 | 42.6% | 40.2% | 27.4% | 27.4% | 97.3% | 0.94 | 100.0% | 1.00 | 0 |

Accuracy is over answerable cases; hallucination over all cases. Kappa corrects raw agreement for chance (1 = perfect, 0 = chance): overall **0.94** (strong) on correctness and **1.00** (strong) on hallucination.

| Where they disagree (all runs) | Correct | Hallucinated |
|---|---|---|
| Rules yes, judge no | 7 | 0 |
| Judge yes, rules no | 1 | 0 |

Verbosity check (judge pass rate minus rule pass rate, answerable cases split at the median answer length): short answers +0.0% (n=133), long answers -5.4% (n=111). A much larger gap on long answers would suggest the judge rewards length.

## Disagreements to spot-check (8)

Each row is a case where a person should read the answer and decide who is right. The same answer often appears in several runs; it is listed once per run.

- **no_rag-v1-mock / s030** Does the Slack integration work on the Free plan?  
  Expected: Yes, Slack is available on all plans including Free.  
  Answer: Yes, Quillbase supports that on all plans at no extra cost.  
  _rules say correct, judge says wrong. Judge: Covers only 43% of the reference's key terms._
- **no_rag-v1-mock / s051** On which day is the Team onboarding webinar held?  
  Expected: Every Tuesday.  
  Answer: Yes. It is available on every plan, with a limit of 10 per workspace.  
  _rules say wrong, judge says correct. Judge: States the key facts of the reference. States figure(s) not in the evidence: 10._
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
