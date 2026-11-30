# VyaparVoice

### Your voice. Your shop. Your control.

A voice-first agentic AI business assistant designed for Indian
kirana merchants and small businesses.

Built for the Scaler x Wispr Flow Hackathon — India Runs on Voice.

**Theme:** Livelihoods and Small Business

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

- Voice-first interaction using browser speech recognition.
- English, Hindi, Telugu and Tamil language selection.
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
| Active voice interface | Browser Web Speech API |
| Optional speech integration | Sarvam AI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Observability | Langfuse |
| Deployment | Docker Compose, Nginx |

## System Architecture

```mermaid
flowchart LR
    A[Merchant] --> B[React Voice Interface]
    B --> C[FastAPI]
    C --> D[LangGraph]
    D --> E[Gemini]
    D --> F[Business Validation]
    C --> F
    F --> G[Confirmation Gate]
    G --> H[Transaction Engine]
    H --> I[(PostgreSQL)]
    D -. Telemetry .-> J[Langfuse]
    I --> K[Dashboard and Audit Ledger]
    K --> B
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

The development environment successfully recorded:

| Metric | Result |
|---|---:|
| Total sales | INR 240 |
| Total expenses | INR 500 |
| Restock costs | INR 500 |
| Confirmed transactions | 4 |
| Audit records | 4 |

These are demonstration transactions, not real merchant revenue.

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

- Single-merchant demonstration environment.
- No production authentication or multi-tenant isolation.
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

## Author

Nanda Kishore

Solo hackathon submission.

GitHub: https://github.com/nandakishore16
