# AI Lead Qualification | n8n + Gemma

**Portfolio case study.** A sales team receives inquiries of uneven quality. This workflow ranks them, records them in a Google Sheets CRM, and notifies the team through Gmail. Gemma runs locally in Ollama and receives only the inquiry text, not the separate contact fields. The text itself may still contain personal information. Google Sheets and Gmail are cloud services.

```mermaid
flowchart LR
    A["Authenticated POST"] --> B["Validate and normalize"]
    B --> C["Find email in Sheets"]
    C -->|Duplicate| D["409"]
    C -->|New| E["Gemma: clarity and service fit"]
    E --> F["JavaScript score: HOT, WARM, or COLD"]
    F --> G["Save to CRM: pending"]
    G --> H["Notify through Gmail"]
    H --> I["Update status: sent"]
    I --> J["201"]
```

The model assesses **clarity** and **service fit** independently and returns structured JSON. The JavaScript score is deterministic: budget /40, clarity /25, service fit /20, and urgency /15. Scores of 80+ are HOT and scores of 45–79 are WARM; lower scores are COLD. Vague or out-of-scope requests are always COLD, regardless of score.

| Synthetic example | Expected model assessment | Outcome |
| --- | --- | --- |
| Sync two CRMs, €5,000, 14 days | Clear, strong fit | 100 · HOT |
| Automate invoices, €1,500, unknown deadline | Clear, strong fit | 70 · WARM |
| Build a video game, €4,000, 7 days | Clear, no fit | 80 · COLD |

## Demo

[27-second demo video (MP4)](docs/demo/portfolio-demo.mp4) · [Recorded webhook response (JSON)](docs/demo/http-example.json)

![n8n canvas: authenticated webhook, Gemma classification, routing, and notifications](docs/demo/n8n-workflow.png)

![Recorded test run: all 17 HTTP checks passed](docs/demo/webhook-tests.png)

These screenshots are from an isolated n8n instance. The webhook call and status codes are real. The leads are synthetic, and the CRM, Gmail, and model responses are mocked for the demo. The three classifications were also checked separately using the real local Gemma model.

## Setup

1. Import [the workflow](workflows/ai-lead-qualification.json) into n8n 2.x. The test suite uses n8n 2.49.9.
2. On **Lead Webhook**, choose a **Header Auth** credential with the header name `X-API-Key`. Generate the value with `openssl rand -hex 32` and store it in n8n or a secrets manager.
3. On **Ollama Chat Model**, select an Ollama server and an available Gemma model. The export uses `gemma4:e4b-mlx`, the model from the original Mac setup. If n8n runs in a container, use an Ollama address reachable from the container, not the container’s own `localhost`.
4. Create a test spreadsheet with a **Leads** tab and the [20 column headers](examples/crm-headers.csv). On **Look Up Lead**, **Save Qualified Lead**, and **Mark Notification Sent**, choose that spreadsheet and the same Sheets OAuth credential. Use **email** as the matching column. Check that the last node updates only `notification_status`. If reusing a 19-column CRM, add `notification_status` at the end.
5. On **Notify Sales Team**, select a Gmail credential and replace `sales@example.invalid` with an internal test inbox. The email contains a summary, not the lead’s contact details.
6. Publish the workflow in your own n8n instance only when ready to test. Restrict access to a private network or use an HTTPS proxy with rate and request-size limits. Publishing this Git repository does not expose a webhook endpoint.

## API

Send `POST /webhook/ai-lead-qualification` with `Content-Type: application/json` and `X-API-Key`. Required fields: `name`, `email`, `company`, `budget` (number in EUR, ≥ 0), `request`, and `deadline_days` (positive integer or `null`). See the [synthetic inputs](examples/leads.json).

| HTTP | Result |
| --- | --- |
| 201 | Lead saved, Gmail accepted the notification, and the CRM status was updated. |
| 202 | Lead saved, but the notification or its status update could not be confirmed. |
| 400 | Invalid input. |
| 401/403 | Missing or rejected API key. |
| 409 | Email already found in the CRM; the model is not called. |
| 502/503 | Qualification, CRM lookup, or CRM write failed or could not be confirmed. |

The workflow writes to the CRM **before** sending the email. After a 202, review `pending` rows and Gmail’s Sent folder before retrying: an error can occur after Gmail accepts the message. The workflow does not automatically retry writes. After a CRM write error, inspect the CRM before resubmitting the request. Error responses omit lead data and provider details. Execution data saving is disabled in the export; review the n8n and proxy settings before handling real leads.

**Known limitation:** the lookup and append in Sheets are not atomic. Simultaneous requests for the same email can create two rows. For production, use a database uniqueness constraint and idempotent notification delivery.

## Run the tests

```bash
docker pull n8nio/n8n:2.49.9
./tests/run-smoke.sh
```

The test suite starts a disposable n8n instance whose port is bound to the local loopback interface. It exercises authentication, validation, normalization, scoring, all three routes, and error responses through HTTP. Ollama, Google Sheets, and Gmail are mocked. No real email is sent and no real CRM is modified.

**Verified:** all 17 HTTP checks passed in isolation, and a separate run against local Ollama confirmed the three expected Gemma classifications. The new webhook has not been tested end to end against a live spreadsheet and inbox.
