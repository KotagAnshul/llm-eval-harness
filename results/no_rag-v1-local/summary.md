# Run `no_rag-v1-local`

Agent **no_rag**, prompt **v1**, backend **local** (`llama3.2`), 74 cases.

| Metric | Value | 95% interval |
|---|---|---|
| Accuracy (answerable cases) | 22.9% | 14.2% - 34.9% |
| Hallucination rate | 62.2% | 50.8% - 72.4% |
| Refusal correctness | 82.4% | 72.2% - 89.4% |
| Correct refusals (unanswerable) | 0.0% | |
| False refusals (answerable) | 0.0% | 0.0% - 5.9% |
| Mean fact coverage | 27.6% | |
| Latency p50 / p95 | 2.24s / 4.32s | p50 1.90s - 2.54s |
| Tokens in / out | 5,123 / 7,289 | |
| Estimated cost | unknown (no price on file for this model) | |

_95% intervals: Wilson score interval for rates, bootstrap (2,000 resamples) for median latency. Overlapping intervals between two runs do not mean "no difference"; use `compare`, which runs a paired test._

Where failures come from: no retrieval **47**, should have refused **13**.

| Category | Cases | Correct | Hallucination rate |
|---|---|---|---|
| multi_doc | 9 | 0.0% | 77.8% |
| single_doc | 52 | 26.9% | 50.0% |
| unanswerable | 13 | 0.0% | 100.0% |

## Failures (60)

- **s001** How much does the Plus plan cost if I pay monthly?  
  Answer: The Plus plan costs $9.99 per month if you pay monthly.  
  _no retrieval; hallucinated: number 9.99; missing: $8 / 8 dollars_
- **s003** What is the minimum number of seats on the Team plan?  
  Answer: The Team plan on Quillbase has a minimum of 5 seats. This plan is ideal for small teams and collaborative projects.  
  _no retrieval; hallucinated: number 5; plan 'this'; missing: 3 / three_
- **s004** How many seats do I need to buy Enterprise?  
  Answer: To purchase the Enterprise plan, you'll need to contact our sales team directly. They'll be able to guide you through the process and provide a quote based on the number of users you need to accommodate.

That being said, our Enterprise plan is designed for large teams and organizations, and it's typically priced per user. The exact pricing will depend on the specific features and requirements you need.

If you'd like to get started, I can provide you with a contact form or email address for our sales team. They'll be happy to help you with your inquiry and provide a quote tailored to your needs. Would you like me to share that information with you?  
  _no retrieval; missing: 50 / fifty_
- **s005** How many notebooks can I create on the Free plan?  
  Answer: On our Free plan, you can create an unlimited number of notebooks. However, please note that you'll have limited storage space (5 GB) and some features, like exporting to PDF, will be limited to 1 notebook per month. If you need more features or storage, I'd be happy to discuss our paid plans with you!  
  _no retrieval; hallucinated: number 5; missing: 3 / three_
- **s006** How much storage comes with the Free plan?  
  Answer: Our Free plan comes with 100MB of storage, which is perfect for jotting down quick notes or ideas. If you need more storage, you can easily upgrade to one of our paid plans, which offer increasing amounts of storage as you move up the tiers. Would you like me to walk you through our paid plans and pricing?  
  _no retrieval; hallucinated: number 100; missing: 1 gb / 1gb / one gigabyte_
- **s007** How much storage does a Plus user get?  
  Answer: As a Plus user, you get 1 GB of storage. This is a great amount of space to store all your notes, ideas, and projects. If you need more storage, you can always upgrade to our Premium plan, which offers 5 GB of storage, or even our Business plan, which offers 10 GB of storage. Would you like me to tell you more about our storage plans?  
  _no retrieval; hallucinated: number 10; number 5; plan 'business'; plan 'premium'; missing: 50 gb / 50gb_
- **s008** Can I pay for Quillbase with PayPal?  
  Answer: Yes, you can pay for Quillbase using PayPal. We accept PayPal as one of our payment methods. If you'd like to pay with PayPal, simply select PayPal as your payment option during the checkout process on our website. You'll be redirected to PayPal's secure site to complete the payment. If you have any issues or concerns, feel free to reach out to us, and we'll be happy to assist you!  
  _no retrieval; missing: no:paypal_
- **s009** Can Enterprise customers pay by bank transfer, and on what terms?  
  Answer: For Enterprise customers, we do offer the option to pay by bank transfer. However, please note that this payment method is subject to certain terms and conditions.

To pay by bank transfer, Enterprise customers will need to provide us with their bank account details, which will be used to process the payment. We accept bank transfers in the same currency as the subscription plan.

The terms for paying by bank transfer are as follows:

* Payment is due on the same day as the invoice date.
* A 2% late payment fee will be applied to any payments made after the due date.
* We reserve the right to request additional documentation or verification to ensure the payment is legitimate.

If you're interested in paying by bank transfer, please contact our sales team to discuss the details and ensure it's a suitable option for your business. We'll be happy to guide you through the process.  
  _no retrieval; hallucinated: number 2; missing: net-30 / net 30 / 30 days_
- **s011** How long do I have to get a refund on a new annual plan?  
  Answer: At Quillbase, we want to ensure you're completely satisfied with our app. If you're not, you can request a refund within 30 days of signing up for our annual plan.

To initiate a refund, please contact our support team via email at [support@quillbase.com](mailto:support@quillbase.com) or through the in-app support feature. We'll be happy to assist you with the refund process.

Please note that refunds are processed on a case-by-case basis, and we may request additional information to verify your request.  
  _no retrieval; hallucinated: number 30; missing: 14 / fourteen_
- **s012** Can I get a refund on a monthly plan?  
  Answer: To request a refund for a monthly plan, please contact our support team directly. They'll be happy to assist you with the process.

To initiate the refund request, you can reply to this message with your order number or the email address associated with your Quillbase account. We'll then review your request and provide a refund if eligible.

Please note that refunds are typically processed within 5-7 business days. If you have any further questions or concerns, feel free to ask, and we'll do our best to help!  
  _no retrieval; hallucinated: number 5; number 7; missing: not refunded / no refund / not refundable / non-refundable / aren't refunded / are not refunded / cannot be refunded / can't be refunded / not eligible_
- **s013** If I downgrade from Team to Plus mid-cycle, what happens to the unused amount?  
  Answer: If you downgrade from our Team plan to Plus mid-cycle, you'll be able to keep the unused amount for the remainder of the billing cycle. This means you won't lose any of the unused amount, and you'll only be charged for the new Plus plan from the next billing cycle onwards.

Would you like me to explain more about our pricing plans or help you with anything else?  
  _no retrieval; missing: credit_
- **s014** How long is the free trial?  
  Answer: Our free trial period is 14 days. During this time, you can try out all the features of Quillbase and see if it's the right fit for you. After the 14-day trial, you'll be automatically upgraded to our paid plan unless you cancel your subscription.  
  _no retrieval; hallucinated: number 14; missing: 21 / twenty-one / twenty one_
- **s018** What is the maximum attachment size on the Free plan?  
  Answer: On our Free plan, the maximum attachment size is 10MB. If you need to upload larger files, I'd be happy to discuss our paid plans with you, which offer larger attachment sizes. Would you like me to explain the details of our paid plans?  
  _no retrieval; hallucinated: number 10; missing: 25 mb / 25mb_
- **s019** How long is version history kept on Plus?  
  Answer: On Quillbase Plus, we keep a version history for 30 days. This allows you to easily revert to a previous version of your note if needed. If you need to keep a version history for longer than 30 days, you can consider upgrading to our Premium plan, which offers 1 year of version history.  
  _no retrieval; hallucinated: number 30; plan 'premium'; missing: 90 / ninety_
- **s020** Can I buy extra storage on the Plus plan?  
  Answer: Yes, you can purchase additional storage on the Plus plan. We offer a range of storage upgrades, from 50GB to 1TB, depending on your needs. You can upgrade your storage at any time by going to your account settings and selecting the desired storage plan. Please note that storage upgrades are billed monthly, and you can manage your subscription and storage plans in your Quillbase account settings.  
  _no retrieval; missing: no:storage / no:bought / no:buy / no:purchase / no:purchased_
- **s022** Do you have a SOC 2 report, and how can I get it?  
  Answer: Thank you for reaching out to us about our SOC 2 report.

Yes, we do have a SOC 2 report, which is a widely recognized standard for security, availability, processing integrity, and confidentiality in software as a service (SaaS) applications.

To access our SOC 2 report, you can follow these steps:

1. Log in to your Quillbase account.
2. Click on the "Help" menu at the top right corner of the screen.
3. Select "About Quillbase" from the dropdown menu.
4. Scroll down to the "Security and Compliance" section.
5. Click on the "SOC 2 Report" link to download the report in PDF format.

Alternatively, you can also request a hard copy of the report by contacting our support team directly. We'll be happy to assist you with that.

Please note that our SOC 2 report is updated annually, so you can always check the report for the most recent information.

If you have any further questions or concerns, feel free to ask!  
  _no retrieval; missing: type ii / type 2, nda / non-disclosure_
- **s023** Will Quillbase sign a HIPAA BAA?  
  Answer: Yes, Quillbase can sign a Business Associate Agreement (BAA) that meets the requirements of the Health Insurance Portability and Accountability Act (HIPAA). Our BAA template is designed to ensure compliance with HIPAA standards, and we can customize it to meet the specific needs of your organization.

To get started, please contact our sales team, and we'll guide you through the process of creating a customized BAA that meets your organization's requirements. We'll also provide you with a copy of the signed BAA, which you can use to demonstrate compliance with HIPAA regulations.

Additionally, our HIPAA compliance page provides more information on our policies and procedures for protecting protected health information (PHI) in the Quillbase platform.  
  _no retrieval; missing: no:baa / no:baas / no:business associate agreement / no:business associate agreements_
- **s025** How quickly do you acknowledge security vulnerability reports?  
  Answer: At Quillbase, we take security very seriously and promptly acknowledge all security vulnerability reports. Our dedicated security team reviews and investigates each report as soon as it's received, usually within 24-48 hours. We also have a bug bounty program in place, which incentivizes responsible disclosure of security vulnerabilities. Our goal is to address these issues quickly and efficiently to ensure the security and integrity of our users' data.  
  _no retrieval; hallucinated: number 24; number 48; missing: 3 business days / three business days_
- **s026** Which plan includes SAML single sign-on?  
  Answer: Our Business plan includes SAML single sign-on, which allows for seamless authentication and secure access to your Quillbase account.  
  _no retrieval; hallucinated: plan 'business'; missing: enterprise_
- **s027** Which identity providers are supported for SSO?  
  Answer: For Single Sign-On (SSO) with Quillbase, we currently support the following identity providers:

1. Google Workspace (formerly G Suite)
2. Microsoft 365
3. GitHub
4. GitHub Enterprise
5. Okta
6. Auth0

These identity providers allow you to authenticate with your existing account credentials, making it easier to manage access to Quillbase. If you're using a different identity provider, please let me know and I can check if it's supported or if there's a workaround available.  
  _no retrieval; hallucinated: number 365; missing: entra_
- ... and 40 more (see cases.jsonl)
