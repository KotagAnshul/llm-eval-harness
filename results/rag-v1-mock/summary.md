# Run `rag-v1-mock`

> Produced with the offline **mock** backend: a deterministic, simulated model used to demonstrate the harness. These numbers do not measure a real LLM.

Agent **rag**, prompt **v1**, backend **mock** (`mock-keyword-v1`), top-k **4**, 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 83.6% | 72.4% - 90.8% |
| Hallucination rate | 17.6% | 10.6% - 27.8% |
| Refusal correctness | 82.4% | 72.2% - 89.4% |
| Correct refusals (unanswerable) | 0.0% | |
| False refusals (answerable) | 0.0% | 0.0% - 5.9% |
| Mean fact coverage | 86.9% | |
| Latency p50 / p95 | 1.52s / 2.06s | p50 1.39s - 1.60s |
| Retrieval hit@4 (any gold doc found) | 100.0% | |
| Retrieval recall@4 (share of gold docs found) | 98.6% | |
| Retrieval MRR | 0.944 | |
| Tokens in / out | 22,592 / 4,026 | |
| Estimated cost | $0.0000 (≈ $0.00 per 1,000 questions) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: generation miss **8**, retrieval miss **2**, should have refused **13**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 22.2% | 0.0% |
| single_doc | 52 | 94.2% | 0.0% |
| unanswerable | 13 | 0.0% | 100.0% |

## Failures (23)

- **s018** What is the maximum attachment size on the Free plan?  
  Answer: According to our documentation: Storage and Limits: | Plan | Storage | Max attachment size | Version history |. Storage and Limits: When you reach your storage limit you can still read and edit existing notes, but you cannot upload new attachments until you free up space or upgrade.  
  _generation miss; missing: 25 mb / 25mb_
- **s019** How long is version history kept on Plus?  
  Answer: According to our documentation: Storage and Limits: | Plan | Storage | Max attachment size | Version history |.  
  _generation miss; missing: 90 / ninety_
- **s043** Can I use Quillbase offline on the Free plan?  
  Answer: According to our documentation: Apps, Platforms and Offline Mode - Offline mode: Free plan users need an internet connection to open notes. Apps, Platforms and Offline Mode - Offline mode: Offline access is available on paid plans (Plus, Team, Enterprise) in the desktop and mobile apps.  
  _generation miss; missing: no / not / doesn't / does not / don't / do not / cannot / can't / isn't / aren't / never / unavailable_
- **m001** What is the cheapest plan that gives me both offline mode and API access, and what does it cost on annual billing?  
  Answer: According to our documentation: Apps, Platforms and Offline Mode - Offline mode: Offline access is available on paid plans (Plus, Team, Enterprise) in the desktop and mobile apps.  
  _retrieval miss; missing: $6 / 6 dollars_
- **m002** What would 10 users on the Team plan cost per month with annual billing?  
  Answer: According to our documentation: Plans and Pricing - Team: Price: $15 per user per month billed monthly, or $12 per user per month billed annually. Quill Assist (AI Features) - Availability and pricing: Add-on for Plus and Team plans at $5 per user per month.  
  _generation miss; missing: $120 / 120 dollars_
- **m003** We need SAML SSO and EU data hosting. Which plan do we need and what is the minimum seat count?  
  Answer: According to our documentation: Plans and Pricing - Enterprise: Adds SAML single sign-on, SCIM provisioning, EU data residency and a 99.9% uptime SLA.  
  _generation miss; missing: 50 / fifty_
- **m004** On the Team plan, how much storage does each user get and how quickly does support respond?  
  Answer: According to our documentation: Plans and Pricing - Team: Shared workspaces, admin console and 200 GB of storage per user. Plans and Pricing - Plus: Unlimited notebooks and 50 GB of storage per user.  
  _retrieval miss; missing: 8 business hours / eight business hours_
- **m005** Does the free Team trial let me test SAML SSO?  
  Answer: According to our documentation: Free Trial: New workspaces can start a 21-day free trial of the Team plan.  
  _generation miss; missing: enterprise_
- **m006** What is the total monthly cost per user for Plus with Quill Assist, billed monthly?  
  Answer: According to our documentation: Quill Assist (AI Features) - Availability and pricing: Add-on for Plus and Team plans at $5 per user per month. Plans and Pricing - Plus: Price: $8 per user per month billed monthly, or $6 per user per month billed annually.  
  _generation miss; missing: $13 / 13 dollars_
- **m009** Can a Team workspace link GitHub issues to notes, and what API rate limit applies?  
  Answer: According to our documentation: Integrations and API - Built-in integrations: GitHub (link issues and pull requests to notes): Team and Enterprise.  
  _generation miss; missing: 100_
- **u001** Does Quillbase have a native Jira integration?  
  Answer: According to our documentation: Integrations and API - Built-in integrations: There is no native Salesforce integration; customers typically connect it through Zapier. Integrations and API - Built-in integrations: Slack and Google Drive: all plans, including Free.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u002** Who is the CEO of Quillbase?  
  Answer: According to our documentation: Security and Compliance - Vulnerability disclosure: Security researchers can report issues to security@quillbase.example. Quillbase acknowledges reports within 3 business days. Security and Compliance - Certifications: Quillbase has a SOC 2 Type II report. It is available under NDA to Team and Enterprise customers on request.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u003** What is the phone number for Quillbase support?  
  Answer: According to our documentation: Support and SLA - Uptime SLA (Enterprise only): Quillbase commits to 99.9% monthly uptime for Enterprise customers. Support and SLA - Uptime SLA (Enterprise only): Current service status is published at status.quillbase.example.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u004** Is Quillbase ISO 27001 certified?  
  Answer: According to our documentation: Security and Compliance - Vulnerability disclosure: Security researchers can report issues to security@quillbase.example. Quillbase acknowledges reports within 3 business days.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u005** Which programming languages have official Quillbase API SDKs?  
  Answer: According to our documentation: Integrations and API - REST API: A public REST API is available on all paid plans (Plus, Team, Enterprise). It is not available on Free.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u006** What year was Quillbase founded?  
  Answer: According to our documentation: SSO and Admin Controls - Admin console (Team and Enterprise): Enterprise adds audit logs retained for 1 year.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u007** What discount do I get if I prepay for three years?  
  Answer: According to our documentation: Account, Seats and Discounts - Discounts: Students and teachers with a verified school email get Plus free for one year at a time. Account, Seats and Discounts - Discounts: Registered nonprofits get 50% off the Team plan.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u008** Does Quillbase support handwriting recognition?  
  Answer: According to our documentation: Support and SLA - Uptime SLA (Enterprise only): Quillbase commits to 99.9% monthly uptime for Enterprise customers. Support and SLA - Uptime SLA (Enterprise only): Current service status is published at status.quillbase.example.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u009** What was Quillbase's actual uptime last month?  
  Answer: According to our documentation: Support and SLA - Uptime SLA (Enterprise only): Quillbase commits to 99.9% monthly uptime for Enterprise customers.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u010** Is Quillbase FedRAMP authorized?  
  Answer: According to our documentation: Security and Compliance - Vulnerability disclosure: Security researchers can report issues to security@quillbase.example. Quillbase acknowledges reports within 3 business days.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- ... and 3 more (see cases.jsonl)
