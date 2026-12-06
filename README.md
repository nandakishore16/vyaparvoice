# VyaparVoice

### Your voice. Your shop. Your control.

A voice-first agentic AI business assistant designed for Indian
kirana merchants and small businesses.

AgenticForge AI, led by Nanda Kishore Balla, is building VyaparVoice 2.0 for the Build with Google Gemini Hackathon. The challenge is Voice-Driven Agentic Workflow Automation. The submission deadline is December 6, 2026 at 11:59 PM IST.

The demo follows one busy kirana checkout. A merchant checks stock, asks for a sale, interrupts the readback to correct its quantity, and reviews the final amount before confirming. The assistant uses Gemini Live native audio throughout this workflow.

[Open the public prototype](https://vyaparvoice-review-694412715054.asia-south1.run.app) · [Reviewer walkthrough and submission handoff](docs/phase4-submission.md)

## Problem

Small business owners frequently rely on handwritten records,
manual calculations and fragmented bookkeeping processes.

Traditional business software often requires extensive typing,
digital literacy and familiarity with complex interfaces.

VyaparVoice aims to reduce these barriers through conversational
business operations while preserving financial accuracy and
merchant control.

## Solution

Merchants can use natural-language instructions to prepare
business transactions, review the proposed action and explicitly
confirm execution.

Examples:

- I sold 2 kilograms of rice.
- I paid 500 rupees for electricity.
- I purchased 10 kilograms of rice for 500 rupees.
- I sold 5 litres of milk.

## Core Features

- Gemini 3.8 Live bidirectional native audio and barge-in in the retail counter.
- English, Hindi and Telugu with a session language lock and multilingual catalogue aliases.
- Read-only inventory listing and named product lookup from PostgreSQL.
- Natural-language business intent extraction using Gemini.
- Stateful agentic orchestration using LangGraph.
- Deterministic business validation.
- Clarification for incomplete or ambiguous instructions.
- Explicit confirmation before financial execution.
- Sales, expenses and inventory restocking.
- Real-time inventory and financial dashboard.
- PostgreSQL-backed transaction ledger.
- Audit records and idempotency protection.
- Langfuse workflow observability integration.
- Structured sandbox operation without API credentials.
- Automatic demonstration inventory initialization.
- Docker Compose deployment.

## Governed Agentic Workflow

```mermaid
flowchart TD
    A[Speak or Type] --> B[Understand Intent]
    B --> C[Deterministic Validation]
    C --> D{Valid and Complete?}
    D -->|No| E[Request Clarification]
    E --> A
    D -->|Yes| F[Present Proposed Action]
    F --> G{Merchant Confirmation}
    G -->|Cancel| H[No Financial Mutation]
    G -->|Confirm| I[Atomic Transaction]
    I --> J[Update Inventory and Ledger]
    J --> K[Create Audit Record]
    K --> L[Inform Merchant]
```

The language model interprets merchant instructions.
Deterministic business logic controls financial execution.

No financial transaction is committed without explicit
merchant confirmation.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Agent orchestration | LangGraph |
| Language model | Google Gemini |
| Active retail voice interface | Gemini Live native audio |
| Optional speech integration | Sarvam AI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Observability | Langfuse |
| Deployment | Docker Compose locally, Cloud Run and Cloud SQL for the public prototype |
| Supervisor agent | Google ADK on managed Agent Runtime, private read-only Operations API |

## System Architecture

```mermaid
flowchart LR
    Merchant --> UI[React merchant dashboard]
    UI <-->|PCM and counter events| API[FastAPI reviewer service]
    API <-->|Native audio and tool calls| Live[Gemini Live]
    API --> Gate[Deterministic validation and confirmation]
    Sandbox[Local structured or LangGraph workflow] --> Gate
    Gate --> Books[(Reviewer PostgreSQL databases)]
    API -. Metadata .-> Trace[Langfuse]
    ADK[Managed Google ADK runtime] -->|IAM and scoped token| Ops[Private Operations API]
    Ops --> Demo[(Isolated read-only supervisor database)]
    Enterprise[Enabled Gemini Enterprise registration] -. Runtime reference .-> ADK
```

## Quick Start

### Prerequisites

- Docker Desktop or Docker Engine
- Docker Compose
- Git

Clone this repository and enter the project directory.

```bash
git clone https://github.com/nandakishore16/vyaparvoice.git
cd vyaparvoice
docker compose up -d --build
```

Open:

- Application: http://localhost:8080
- API documentation: http://localhost:8000/docs
- API health: http://localhost:8000/api/health

Database migrations and demonstration inventory initialization
run during application startup.

## No API Keys Required

Open the Manual sandbox section in the application.

The structured sandbox supports sales, expenses and restocking
using the actual transaction engine and PostgreSQL database.

It does not simulate AI responses or financial transactions.

## Enable AI Interpretation

Copy `.env.example` to `.env`.

Configure the following optional environment variables:

```env
GEMINI_API_KEY=
SARVAM_API_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
```

Restart the application:

```bash
docker compose --env-file .env up -d --build
```

Gemini credentials enable natural-language interpretation.

Browser speech recognition and synthesis depend on browser,
device, language and service availability.

Sarvam adapters are included, but live Sarvam speech services
have not been validated because provider credits were unavailable.

Langfuse instrumentation is optional.

Never commit the `.env` file or API credentials.

## Try Gemini Live native audio

The **Gemini Live counter** streams microphone audio to Vertex AI and plays Gemini's native audio reply. Choose **Governed sales** for product lookup and sale preparation, or **Audio test** for conversation without shop access. The existing transaction console and Sarvam endpoints remain available.

1. Choose a Google Cloud project with billing and the Vertex AI API enabled. The ADC identity needs Vertex AI inference permissions, such as `roles/aiplatform.user` on the project.
2. Run `gcloud auth application-default login` on the machine that runs the local API. If prompted to set a quota project, run `gcloud auth application-default set-quota-project PROJECT_ID`.
3. Set these values in the API process environment or in the repository root `.env` for Compose.

   ```env
   GOOGLE_CLOUD_PROJECT=your-project-id
   GOOGLE_CLOUD_LOCATION=asia-south1
   GEMINI_LIVE_MODEL=gemini-3.8-live
   ```

   The live session handshake checks model access in the configured project and region. [Google Cloud Live model documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api)

For local Docker Compose, set `VYAPARVOICE_ADC_FILE` in your shell to the absolute path of the ADC JSON. The default is under `%APPDATA%/gcloud/` on Windows or `~/.config/gcloud/` on Unix, named `application_default_credentials.json`. Run:

```sh
docker compose -f docker-compose.yml -f docker-compose.adc.yml up -d --build --wait
```

The override mounts ADC read-only into the API container. Keep ADC outside the repository. Plain `docker compose up --build` still runs the keyless sandbox.

On `http://localhost:8080`, choose **Start live audio** and grant microphone access. Ask for a short spoken answer, then speak again while Gemini is replying. The prior reply should stop when Gemini detects the interruption. Use **Stop live audio** to release the microphone. Microphone capture requires HTTPS or localhost.

The WebSocket at `/api/voice/live` accepts binary mono little-endian PCM16 at 16 kHz and returns binary PCM16 at 24 kHz. JSON messages carry session readiness, errors and interruptions. Audio is sent to Google Cloud during a live session. [Gemini Live overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api) · [Audio streaming and interruptions](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api/send-audio-video-streams)

### Governed sales with Gemini 3.8 Live

Use `GEMINI_LIVE_MODEL=gemini-3.8-live` and `GOOGLE_CLOUD_LOCATION=asia-south1` in the ADC-enabled Compose configuration. Select **Governed sales** and **Start live audio**. Ask Gemini to sell 5 kg of rice. While it is reading back the quote, say “Make that 3 kg of rice.” Once the corrected quote appears and its readback finishes, tap **Confirm sale**. The dashboard refreshes after the database commits, and **Audit evidence** shows the ledger ID, audit ID, actor and confirmation method.

Gemini can call product lookup and sale preparation. The browser's counter socket accepts only confirm and cancel commands for its current proposal ID. The underlying confirmation token stays server-side and the pending record is scoped to the live session. A new utterance or interruption invalidates the old proposal. Unsupported transactions can use the existing form.

The API sends timings, outcomes and available provider usage to the counter panel. The optional Langfuse trace contains metadata. The counter remains a single-merchant local demo using the existing sandbox actor.

The Phase 3 evaluation panel tracks browser and provider latencies, governed sales outcomes, Gemini usage and estimated inference costs. See the [evaluation methodology and manual test procedure](docs/phase3-evaluation.md).

## Reviewer deployment and Enterprise Operations

The public prototype runs on Cloud Run in Mumbai, revision `vyaparvoice-review-00007-jpr`. Reviewers use a code delivered privately. The page leads with the Gemini Live Counter, followed by the business overview, inventory, ledger, and evaluation dashboard. [Open the public prototype](https://vyaparvoice-review-694412715054.asia-south1.run.app)

The browser sends mono 16 kHz PCM over a WebSocket. It buffers Gemini's 24 kHz output with a 100–220 ms target, schedules it on the audio clock, drains buffered audio on disconnect, and clears pending playback on a confirmed interruption. FastAPI validates catalogue, stock and exact paise totals. Cloud SQL PostgreSQL stores the confirmed ledger, stock update, and audit record in one transaction. Core local workflows use LangGraph, and optional Langfuse traces contain metadata. [Deployment runbook](docs/phase4-deployment.md)

Each reviewer code is scoped to an isolated synthetic shop. The authenticated gateway uses a Secure, HttpOnly, SameSite Strict cookie, Origin checks, and rate limits. PostgreSQL enforces the durable per-shop admission budget and one simultaneous Live session per shop. The service allows two concurrent Live sessions per instance and up to 120 seconds per session. Credentials and reviewer codes are distributed privately.

The separate supervisor path uses Google ADK on Mumbai Agent Runtime, an IAM-authenticated Operations API with a scoped application token, and a read-only PostgreSQL role on an isolated supervisor database. Direct authenticated runtime invocation verified six tools covering inventory, low stock, sales totals, aggregate audits, workflow outcomes, and historical inference estimates. Gemini Enterprise registration is enabled in the global app. **Signed-in execution through Gemini Enterprise remains blocked** because the standalone organization lacks the Cloud Identity customer association required for Google Identity setup. [Enterprise evidence and limitation](docs/phase4-enterprise.md)

### Reviewer demonstration

1. Open the public prototype, enter the code shared privately, and allow the microphone.
2. In **Governed sales**, ask for rice stock. Request 5 kg of rice, interrupt the readback, and correct it to 3 kg.
3. Review the new total and tap **Confirm sale**. Compare the receipt and audit reference with the ledger and stock. Ask to confirm the same sale again to demonstrate receipt replay. Prepare a separate draft and cancel it if time permits.
4. Open the evaluation panel for sample counts, method, and unit economics. Choose **Stop live audio** when finished.

See the [submission handoff](docs/phase4-submission.md) for the reviewer script and evidence checklist.

## Demonstration Inventory

| Product | Initial Stock | Unit Price |
|---|---:|---:|
| Rice | 50 kg | INR 60/kg |
| Sugar | 30 kg | INR 45/kg |
| Milk | 20 litres | INR 30/litre |
| Biscuits | 100 pieces | INR 10/piece |
| Cooking Oil | 25 litres | INR 150/litre |

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Application health |
| GET | /api/products | Inventory |
| POST | /api/agent/interpret | AI intent interpretation |
| POST | /api/actions/prepare | Prepare structured action |
| POST | /api/actions/confirm | Confirm and execute |
| POST | /api/actions/cancel | Cancel pending action |
| GET | /api/ledger | Transaction history |
| GET | /api/summary | Financial summary |
| POST | /api/voice/transcribe | Optional Sarvam STT |
| POST | /api/voice/speak | Optional Sarvam TTS |
| WS | /api/voice/live | Gemini Live audio test |

## Financial Safety and Governance

- Monetary values are represented as integer paise.
- Product quantities and stock levels are validated.
- Ambiguous instructions require clarification.
- Pending actions require explicit confirmation.
- Confirmation tokens expire.
- Idempotency keys protect against duplicate execution.
- Inventory, ledger and audit updates are transactional.
- Provider failures do not authorize financial mutations.

## Verified Demonstration Results

| Phase 3 synthetic measurement | Result |
|---|---:|
| Injected speech onset to server speech-start signal | 224 ms |
| Injected speech onset to interruption event received by the test client | 258 ms |
| Speech end to first non-silent PCM with +10 dB checkout noise | 1.99 s |
| Median tool time, 6 calls | 18 ms |
| Corrected sale from speech start to commit | 19.91 s |
| Estimated inference per successful sale, 4 sessions and 1 successful sale | $0.03294 |

The interruption measurement ends at event delivery. Physical microphone-to-speaker cancellation remains unmeasured. Sample counts were insufficient for p95. The cost cohort includes unsuccessful and cancelled work. It projects to $3.29, $32.94 and $329.42 for 100, 1,000 and 10,000 successful sales at the observed mix. Hosting and Enterprise licensing are separate.

Physical listening and functional playback verification passed in English, Hindi and Telugu. The physical check is qualitative. A separate Chrome offline-render test verified 5,419 synthetic PCM samples in order without an internal playback gap. The tab-local dashboard distinguishes missing samples from zero and keeps detailed measurement boundaries, assumptions and sample counts in collapsed sections. [Evaluation methods and limitations](docs/phase3-evaluation.md)

## Regression checks

Use Python 3.12 and Node.js 24. From `backend/`, activate a dedicated virtual environment and set `VYAPARVOICE_TEST_DATABASE_URL` to an isolated disposable PostgreSQL database for the PostgreSQL-specific checks.

```sh
python -m pip install -r requirements-dev.txt -r requirements-adk.txt
python -m pytest
```

From `frontend/`:

```sh
npm ci
node --test tests/*.test.mjs
npm run typecheck
npm run build
```

## Project Structure

```text
vyaparvoice/
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── integrations/
│   │   ├── schemas/
│   │   └── services/
│   └── tests/
├── frontend/
│   └── src/
├── docker-compose.yml
├── .env.example
├── AGENTS.md
└── README.md
```

## Current Limitations

This is a hackathon MVP, not a production accounting system.

- One synthetic shop per assigned reviewer code in the staged deployment. Local Compose remains a single-shop sandbox.
- The reviewer profile is designed for a short hackathon demonstration with bounded usage.
- Browser-dependent speech recognition.
- Sarvam live speech services require available credits.
- Limited transaction types.
- No GST filing, payment processing or bank integration.

## Future Roadmap

- Multilingual conversational clarification.
- Voice-based confirmation.
- Udhaar and customer credit management.
- GST-ready invoicing.
- WhatsApp integration.
- Offline-first mobile experience.
- Multi-merchant authentication.
- Advanced business analytics.

## Vision

Make digital business operations accessible to small merchants
through natural voice interaction, trustworthy AI and
deterministic financial execution.

## Team

AgenticForge AI. Team leader Nanda Kishore Balla.

GitHub: https://github.com/nandakishore16
