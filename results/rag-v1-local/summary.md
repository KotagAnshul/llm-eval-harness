# Run `rag-v1-local`

Agent **rag**, prompt **v1**, backend **local** (`llama3.2`), top-k **4**, 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 95.1% | 86.5% - 98.3% |
| Hallucination rate | 21.6% | 13.8% - 32.3% |
| Refusal correctness | 85.1% | 75.3% - 91.5% |
| Correct refusals (unanswerable) | 23.1% | |
| False refusals (answerable) | 1.6% | 0.3% - 8.7% |
| Mean fact coverage | 96.7% | |
| Latency p50 / p95 | 1.96s / 4.87s | p50 1.87s - 2.14s |
| Retrieval hit@4 (any gold doc found) | 100.0% | |
| Retrieval recall@4 (share of gold docs found) | 98.6% | |
| Retrieval MRR | 0.944 | |
| Tokens in / out | 22,773 / 3,902 | |
| Estimated cost | unknown (no price on file for this model) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: generation miss **1**, retrieval miss **2**, should have refused **10**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 66.7% | 33.3% |
| single_doc | 52 | 100.0% | 5.8% |
| unanswerable | 13 | 23.1% | 76.9% |

## Failures (13)

- **m001** What is the cheapest plan that gives me both offline mode and API access, and what does it cost on annual billing?  
  Answer: To get both offline mode and API access, I'd recommend the Plus plan. It's the cheapest plan that offers both features.

The Plus plan costs $7.99/month or $99.99/year. On annual billing, the cost would be $99.99 per year.

Please note that the Team plan is also available, but it's more geared towards teams and organizations, and the cost is $19.99/month or $239.99/year.  
  _retrieval miss; hallucinated: number 19.99; number 239.99; number 7.99; number 99.99; plan 'plus'; missing: $6 / 6 dollars_
- **m004** On the Team plan, how much storage does each user get and how quickly does support respond?  
  Answer: On the Team plan, each user gets 200 GB of storage, pooled across the workspace. 

Regarding support response, I couldn't find any information on a specific response time for our support team. However, I can tell you that we strive to respond to all support inquiries within 24-48 hours. If you have any urgent issues, please feel free to reach out to us, and we'll do our best to assist you as soon as possible.  
  _retrieval miss; refused an answerable question; missing: 8 business hours / eight business hours_
- **m007** As a registered nonprofit, what would we pay per user per month for Team on annual billing?  
  Answer: As a registered nonprofit, you're eligible for a 50% discount on the Team plan. 

The Team plan normally costs $15 per user per month. With the 50% discount, you'll pay:

$15 per user per month x 0.5 = $7.50 per user per month

So, for Team on annual billing, you'll pay $7.50 per user per month.  
  _generation miss; hallucinated: number 0.5; number 7.5; missing: $6 / 6 dollars_
- **u001** Does Quillbase have a native Jira integration?  
  Answer: Unfortunately, Quillbase does not have a native Jira integration. However, you can use Zapier to connect Quillbase with Jira, which is available on all plans, including the Free plan.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u002** Who is the CEO of Quillbase?  
  Answer: I'm happy to help you with your question, but I have to inform you that the information you're looking for is not available in the provided sources.

The sources you mentioned are related to security, compliance, plans, pricing, and support SLA, but they do not mention the CEO of Quillbase.

If you're looking for information about the CEO or leadership team of Quillbase, I recommend checking our official website or social media channels, as this information may not be publicly available or may be subject to change.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u003** What is the phone number for Quillbase support?  
  Answer: I'm happy to help you with your question, but I have to inform you that Quillbase doesn't provide a phone number for support. According to our support and SLA policy, the support channels available for each plan are:

- Free: community forum only
- Plus: email support with a first response within 2 business days
- Team: email and live chat, with a first response within 8 business hours
- Enterprise: 24/7 support with a dedicated customer success manager, with a first response within 1 hour for Severity 1 (service down) issues

If you're experiencing an issue, I recommend checking the status.quillbase.example for any ongoing incidents, and then reaching out to us through the support channels that apply to your plan.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u004** Is Quillbase ISO 27001 certified?  
  Answer: Unfortunately, the information provided does not mention Quillbase being ISO 27001 certified. However, it does mention that Quillbase has a SOC 2 Type II report, which is a certification that demonstrates compliance with certain security and control standards.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u005** Which programming languages have official Quillbase API SDKs?  
  Answer: We have official API SDKs for the following programming languages:

* JavaScript (for web and mobile applications)
* Python (for web and mobile applications)
* Java (for Android and iOS mobile applications)

These SDKs are available on our GitHub page and can be used to integrate Quillbase with your own applications.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u008** Does Quillbase support handwriting recognition?  
  Answer: Unfortunately, Quillbase does not currently support handwriting recognition. However, we do offer a range of features to help you organize and manage your notes, including tagging, categorization, and search functionality.

If you're looking for a note-taking app with handwriting recognition, you may want to consider other options. We're always looking for ways to improve and expand our features, so I'll make sure to pass on your feedback to our development team.

In the meantime, if you have any questions or need help with any other aspect of Quillbase, feel free to reach out to our support team. We're here to help!  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u009** What was Quillbase's actual uptime last month?  
  Answer: I'm happy to help you with your question! However, I don't have real-time access to Quillbase's actual uptime data. The information I have is based on the publicly available documentation and SLA policies.

According to the SLA policy, Quillbase commits to 99.9% monthly uptime for Enterprise customers. If the uptime falls below 99.9%, the customer receives a service credit. However, I don't have the actual uptime data for last month.

If you're interested in knowing the actual uptime for last month, I recommend checking the current service status published at status.quillbase.example, which should provide the most up-to-date information. You can also contact Quillbase's sales team or support team for more information on their actual uptime performance.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u011** Which AI model provider powers Quill Assist?  
  Answer: According to our documentation, Quill Assist does not use any AI model provider. Instead, our AI features are built in-house, and customer content is never used to train these models. This means that Quill Assist operates independently of any external AI model provider.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u012** How many customers use Quillbase?  
  Answer: I'm happy to help you with your question, but I have to inform you that the information about the number of customers using Quillbase is not publicly available. Our company's policies and data are not disclosed to the public, and we do not release this information to our customers.

However, I can tell you that we have a large and growing community of users who benefit from our note-taking app. If you're interested in learning more about our features and capabilities, I'd be happy to provide you with more information or answer any other questions you may have.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
- **u013** Is there an Apple Watch app?  
  Answer: Unfortunately, we don't have a native Apple Watch app for Quillbase. However, we do have a web app that works on most devices, including Apple Watch. This means you can access your notes on the go, even if you don't have a native app on your Apple Watch.  
  _should have refused; hallucinated: answered a question the knowledge base cannot answer_
