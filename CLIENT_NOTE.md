# Note to Kelvin Home Appliances

**Subject: Support inbox demo and proposed rollout**

Hi Kelvin team,

I've prepared a working demo using the 24 emails and service records you shared. Your team can read each message, check its suggested reply against the ticket details, and see which cases need attention in a simple dashboard.

**Phase 1 - prompt, ticket lookup, and dashboard (built).** The demo runs without an API key using rule-based replies. With your own DeepSeek key, the team can generate AI drafts for service-status questions. The AI has a short set of instructions, a worked example, and a tool to read the supplied ticket records. Those records are a snapshot, not a connection to your live system. Unclear or unsupported questions get a cautious draft or a request for clarification rather than an invented answer.

The sample produces 9 supported status drafts, 14 messages flagged for investigation, and 1 installation acknowledgement. Human review means checking the original email and ticket evidence, editing the draft, and saving it as reviewed; flagged cases also require investigation or a decision. The dashboard saves edits and notes and shows processed, flagged, reviewed, and sent counts. All replies remain drafts, so sent stays at zero.

**Phase 2 - live integrations and a searchable knowledge base.** Connect the inbox and current ticket system, pull new messages periodically, and add retrieval from approved policies and FAQs (RAG). This would let answers use company guidance beyond the initial prompt. Live operation also needs customer/ticket verification, conversation tracking, duplicate prevention, retries, staff access controls, and reliable sending with failure alerts.

The 9 status drafts are the first automation candidates. Of the remaining 15, the installation enquiry could become answerable with approved guidance; the 2 refund questions also need returns/payment records. The 2 unmatched tickets need verification. The other 10 should initially stay with the appropriate team. These are potential gains, not a promised automation rate; a knowledge base alone cannot confirm a refund or resolve a complaint.

**Phase 3 - feedback and improvement.** Store reviewer corrections and outcomes, review them in batches, and use them to refine the examples in the prompt. Consider fine-tuning later if enough reviewed examples demonstrate a benefit.

For adoption, start with a small group reviewing drafts alongside their normal work, then enable approved sending before automating selected status replies. Existing checks cover matching and sensitive cases, but we have only exercised one inbox extract; AI tool tests use simulated responses. Before live sending, evaluate additional days and test stale records, repeated threads, outages, and duplicate delivery. Track incorrect answers, missed escalations, edits, and time saved. I recommend a walkthrough on Monday rather than automatic replies to every email, with wider automation following evidence from the pilot.

Best,
Aman Jain
