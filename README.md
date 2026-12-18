# Support Inbox Copilot

A Python project for drafting support email replies from service-ticket records. It includes a rule-based demo, optional DeepSeek drafting, and a local dashboard for reviewing and editing replies. All messages and ticket records in the included sample are invented.

## Run the demo

Python 3.10 or newer is required. No packages need to be installed. The commands below use Windows PowerShell; on macOS or Linux, use `python3` instead of `py`.

```powershell
py run_demo.py
```

Processes all 24 sample emails without an API key and replaces [deterministic_demo.txt](deterministic_demo.txt) with the results: 9 ticket-status drafts, 14 messages flagged for investigation, and 1 acknowledgement draft. Every reply needs review; nothing is sent.

## Review dashboard

```powershell
py app.py
```

Open <http://127.0.0.1:8766>. Search and filter messages, inspect ticket details, edit replies, and add reviewer notes. Replies start with the rule-based results or previously saved edits.

- **Generate AI draft** appears on eligible service-status messages when a DeepSeek key is configured. It generates a reply for that message and places it in the editable box. It does not load `ai_demo.txt` or save the draft automatically.
- **Save and mark reviewed** saves the reply and reviewer note locally to `review-state.json`, which Git ignores.
- The counts show processed messages, status drafts, acknowledgements, cases flagged for investigation, reviewed messages, and messages sent. The sent count stays at zero because this demo has no email sender.

## Optional AI demo

Provide your own DeepSeek API key through an environment variable:

```powershell
$env:DEEPSEEK_API_KEY = "your-key"
py run_ai_demo.py
```

This processes the sample and replaces [ai_demo.txt](ai_demo.txt). That file includes output from a previous DeepSeek run so it can be inspected without a key. Without a key, the command exits with a setup message. If an API request fails, the remaining messages use rule-based drafts and the command exits with a nonzero status.

To enable AI drafting in the dashboard, set the same variable before running `py app.py`. A key set after the server starts requires restarting the server.

The AI uses a system prompt, one worked example, and a read-only `lookup_ticket` tool against `open_tickets_export`. One clear ticket ID is extracted locally and included in the request. Otherwise, the model can identify ticket numbers in the email, and the code checks the quoted evidence before looking them up. IDs are matched exactly; missing records fall back to a request to provide or verify the ticket number.

The default model is `deepseek-flash`; use `py run_ai_demo.py --model MODEL_NAME` or set `DEEPSEEK_MODEL` to change it. See the [DeepSeek API documentation](https://api-docs.deepseek.com/guides/tool_calls/) for the tool-call format. Keep keys out of the repository. Eligible message text is sent to DeepSeek, with phone and identity-number patterns removed from the body.

## Tests

```powershell
py -m unittest -v
```

[test_support_agent.py](test_support_agent.py) checks exact ticket matching, coverage of all 24 messages, missing and ambiguous IDs, refund replies, and review rules for sensitive or safety-related messages. AI tests simulate API responses while exercising the real ticket lookup code; they require no key and make no network requests.

## Limits and next steps

The dashboard and reports use one inbox extract and a ticket snapshot. Keyword rules are demo assumptions, not approved company policy. They are not a general safety or privacy classifier. AI replies still require review; a successful lookup does not guarantee every sentence is correct. Refunds, cancellations, complaints, and sensitive cases stay with the team.

1. **Prompt, ticket lookup, and dashboard:** the current demo, with rule-based replies and optional AI drafting. See [CLIENT_NOTE.md](CLIENT_NOTE.md) for the proposed client rollout.
2. **Live integrations and RAG:** periodically pull inbox messages, read current ticket records, and retrieve approved policies and FAQs. Add reliable sending, conversation tracking, duplicate prevention, and retries before piloting on live messages.
3. **Feedback and improvement:** store reviewer corrections and outcomes, review them in batches, and improve the examples in the prompt. Consider fine-tuning if enough reviewed examples demonstrate a benefit.

With more time, I would connect the live inbox and ticket system and evaluate drafts on additional days of messages before enabling automatic replies.
