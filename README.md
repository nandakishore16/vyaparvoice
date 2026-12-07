# VyaparVoice 2.0 — Governed Multilingual Agentic AI for Retail Operations

<img src="docs/assets/banner.svg" alt="VyaparVoice 2.0. Governed Multilingual Agentic AI. Voice-driven retail operations." width="960">

VyaparVoice is a cloud-deployed, voice-first prototype for Indian kirana shops. Merchants speak a sale in English, Hindi or Telugu, correct it during readback and approve the exact amount before PostgreSQL records it. Gemini Live handles native audio, LangGraph orchestrates the separate intent workflow, and Google ADK powers a read-only supervisor agent.

[Hosted prototype](https://vyaparvoice-review-694412715054.asia-south1.run.app) · [Demo walkthrough](docs/phase4-submission.md) · [Run locally](#quick-start) · [Pinned hackathon submission](https://github.com/nandakishore16/vyaparvoice/tree/43e7d41b9af4b666c672016aacf8fe81e03b02e9)

The hosted prototype requires private reviewer access and may have limited availability after evaluation.

[<img src="docs/assets/demo-thumbnail.jpg" alt="Watch the VyaparVoice 2.0 demo on YouTube" width="600">](https://youtu.be/2nbCaCogCUI)

## Engineering highlights

- **Human authorization at the write boundary.** Gemini can look up products and prepare a sale. The merchant commits the exact proposal with a separate browser confirmation.
- **Interruptible native audio.** The browser streams 16 kHz PCM and schedules 24 kHz replies. Provider interruptions clear playback and invalidate stale proposals.
- **Auditable writes.** Integer paise, stock validation, expiring confirmation, idempotency and atomic inventory, ledger and audit updates.
- **Read-only supervision.** Six verified ADK tools use an IAM-protected Operations API with an isolated database.

## Business problem

Typing into a ledger slows down a busy kirana checkout. VyaparVoice lets the merchant use voice for stock checks, sale preparation and corrections while keeping control over the final amount.

## Solution and capabilities

| Surface | Implemented capabilities |
| --- | --- |
| Gemini Live counter | English, Hindi and Telugu, inventory lookup, sale preparation and correction, confirmation and cancellation |
| Manual sandbox | Keyless structured sales, expenses and restocking using real PostgreSQL |
| Gemini interpretation | Optional structured intent extraction and clarification through LangGraph |
| Supervisor agent | Inventory, low stock, sales totals, aggregate audits, workflow outcomes and historical inference estimates |

## Application screenshots

| Gemini Live counter | Seeded inventory |
| --- | --- |
| [![Gemini Live counter in the keyless sandbox](docs/assets/gemini-live-counter.png)](docs/assets/gemini-live-counter.png) | [![Seeded inventory in the local shop](docs/assets/inventory.png)](docs/assets/inventory.png) |

The local captures include a real manual sale of 3 kg of rice for ₹180, from proposal through confirmation and the PostgreSQL ledger. [Full screenshot gallery](docs/assets/README.md)

## System architecture

```mermaid
flowchart LR
    M[Merchant] --> W[React browser]
    W <-->|WebSocket audio and events| A[Cloud Run FastAPI reviewer service]
    A <-->|Native audio and tool calls| L[Gemini Live on Vertex AI]
    A --> T[Sale tools and confirmation gate]
    T --> B[Deterministic transaction services]
    G[LangGraph intent workflow] --> B
    B --> P[(Reviewer PostgreSQL shops)]
    A -.-> F[Optional Langfuse metadata]
    S[Supervisor] --> E[Gemini Enterprise registration]
    E -. Registered runtime reference .-> R[Managed Google ADK Agent Runtime]
    R -->|IAM and scoped token| O[Cloud Run Operations API]
    O --> D[(Isolated read-only supervisor database)]
    K[Secret Manager] -.-> A
    K -.-> O
```

[Architecture and source map](docs/architecture.md)

## Agentic workflow

**Speak → Understand → Validate → Clarify → Confirm → Execute → Inform.**

For the proposed sale of 5 kg of rice, interrupt the readback and request 3 kg instead. The replacement quote supersedes the first. After the corrected readback, tap **Confirm sale** and verify the receipt and audit reference.

## Real-time audio architecture

An AudioWorklet emits mono PCM16 at 16 kHz. FastAPI relays audio to Gemini Live over a realtime session and sends 24 kHz PCM16 replies to the browser. The Web Audio schedule drains buffered audio on a normal close and drops old-turn audio on interruption. [Audio pipeline](docs/architecture.md#native-audio-pipeline)

## Transaction governance

Preparation validates the product, quantity and stock and computes integer paise totals. The latest proposal is tied to the live session and a server-side confirmation token. The final write revalidates stock, stores the ledger and audit atomically and returns the committed receipt. Duplicate confirmation replays the result. [Transaction sequence](docs/architecture.md#governed-sale-sequence)

## Gemini Enterprise integration

The ADK agent was deployed to managed Agent Runtime and directly verified with six read-only tools. Gemini Enterprise registration was enabled. Signed-in execution through Gemini Enterprise is blocked by the standalone organization's missing Cloud Identity customer association. [Verification details](docs/phase4-enterprise.md)

## Evaluation and benchmarks

| Recorded evidence | Result |
| --- | ---: |
| Portfolio regression run | 46 backend tests with PostgreSQL available and 12 frontend tests passed |
| Qualitative language checks | English, Hindi and Telugu |
| Synthetic speech onset → server speech-start | 224 ms |
| Synthetic speech onset → interruption event at test client | 258 ms |
| Speech end → first non-silent PCM under simulated checkout noise | 1.99 s |
| Median tool latency across six calls | 18 ms |
| Measured corrected sale workflow | 19.91 s |
| Chrome offline playback regression | 5,419 synthetic samples with no missing, duplicate or reordered samples |

The latency results come from a synthetic checkout harness. Physical microphone-to-speaker barge-in latency remains unmeasured. [Method and reproduction](docs/phase3-evaluation.md)

## Observability and unit economics

The tab-local evaluation panel shows timings, outcomes and available model usage. Optional Langfuse traces capture operational metadata. The estimated inference cost was **approximately $0.03294 per successful sale**, based on four measured sessions with one successful sale. Infrastructure is excluded. [Method and pricing assumptions](docs/phase3-evaluation.md)

## Technology stack

![Python 3.12](https://img.shields.io/badge/Python-3.12-306998) ![Node.js 24](https://img.shields.io/badge/Node.js-24-417E38)

| Layer | Stack |
| --- | --- |
| Browser | React, TypeScript, Vite, Tailwind CSS, Web Audio |
| API and AI | Python 3.12, FastAPI, Pydantic, Gemini Live, LangGraph, Google ADK |
| Data | PostgreSQL, SQLAlchemy, Alembic |
| Operations | Docker Compose, Cloud Run, Cloud SQL, Secret Manager, Langfuse |

## Repository structure

| Path | Purpose |
| --- | --- |
| [backend/app](backend/app) | API, agent workflows, integrations and transaction services |
| [backend/alembic](backend/alembic) | Database migrations and demo seed |
| [backend/enterprise_agent](backend/enterprise_agent) | Read-only ADK supervisor |
| [frontend](frontend) | Merchant UI and audio pipeline |
| [deploy](deploy) | Cloud manifests and managed runtime configuration |
| [docs](docs/README.md) | Architecture, setup, evaluation and release evidence |

## Quick Start

From a portfolio branch or reviewed release checkout with Docker Compose v2:

```sh
docker compose --env-file .env.example up --build --wait
```

A clean checkout also supports `docker compose up --build` without a `.env`. Open [localhost:8080](http://localhost:8080) and use **Manual sandbox** to prepare and confirm a sale against seeded inventory. [API health](http://localhost:8000/api/health) · [Developer guide](docs/development.md)

## Configuration and environment variables

[.env.example](.env.example) shows local defaults. Gemini Live uses Vertex AI application default credentials. `GEMINI_API_KEY` enables the separate intent path. Sarvam and Langfuse are optional. [Provider configuration](docs/development.md#optional-provider-setup)

## Testing and continuous integration

The [CI workflow](.github/workflows/ci.yml) defines isolated PostgreSQL-backed Pytest, frontend tests, TypeScript, a Vite build, Compose validation and redacted secret scanning. Standard checks use fixtures and require no cloud credentials. [Local regression commands](docs/development.md#regression-checks)

## Cloud deployment

The reviewer prototype uses Cloud Run in Mumbai and Cloud SQL PostgreSQL. The supervisor path runs on managed ADK and a separate restricted Operations API. [Deployment runbook](docs/phase4-deployment.md)

## Security architecture

Scoped reviewer sessions, secure cookies, origin checks and database-backed admission controls protect the hosted checkout. The Operations API requires IAM access and a scoped application token and connects with a read-only role. [Trust boundaries](docs/architecture.md#security-boundaries) · [Private reporting](SECURITY.md)

## Known limitations

This production-oriented prototype serves synthetic shops. Gemini Live governs sales, while expenses and restocking use the structured workflow. Hosted sessions are bounded. Sarvam verification was limited by provider credits. GST filing, payments and bank integration are outside the current scope.

## Future roadmap

- Broader multilingual clarification and hands-free approval with explicit authorization.
- Multi-merchant identity, onboarding and Udhaar.
- Physical microphone-to-speaker interruption measurements across devices and network conditions.

## Author and acknowledgements

Built by [Nanda Kishore Balla](https://github.com/nandakishore16), AgenticForge AI, for the Build with Google Gemini Hackathon. [Submission handoff](docs/phase4-submission.md)
