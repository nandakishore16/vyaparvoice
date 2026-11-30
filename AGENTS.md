# VyaparVoice agent guide

VyaparVoice is a solo entry in the Scaler × Wispr Flow Build for Bharat hackathon. Deadline: 30 November 2026, 11:59 PM IST. Theme: Livelihoods and small business.

This file is the source of truth for implementation decisions. Follow it on every change.

## Product

VyaparVoice is a voice-first AI business operating assistant for Indian kirana merchants. A shopkeeper should be able to speak a business action, hear what the system understood, correct it, confirm it, and only then have the books change.

The core workflow is mandatory:

**Speak → Understand → Validate → Clarify → Confirm → Execute → Inform.**

- Speak: voice is the primary interaction. Typing may exist later as a fallback, not as the main path.
- Understand: interpret the utterance into a structured business intent.
- Validate: check amounts, units, stock, and party details with deterministic rules.
- Clarify: ask a specific question when required data is missing or ambiguous. Do not guess money, quantities, or parties.
- Confirm: repeat the exact action and wait for an explicit confirmation before any mutation.
- Execute: persist the change in PostgreSQL with transaction integrity and idempotency.
- Inform: tell the merchant the result in plain language. The spoken result must match the database.

Financial calculations and mutations must be deterministic, validated, and explicitly confirmed. Never fake a successful execution. If a provider, database, or confirmation is missing, say so and leave the books unchanged.

## Stack

- Frontend: React, TypeScript, Vite, Tailwind CSS
- Backend: FastAPI, Python 3.12, Pydantic
- Data: PostgreSQL, SQLAlchemy, Alembic
- Agent runtime: LangGraph
- Model: Gemini
- Speech: Sarvam AI speech-to-text and text-to-speech
- Observability: Langfuse
- Runtime: Docker Compose
- Tests: Pytest, plus frontend typecheck and production build

## Hackathon constraints

- The repository must be safe to make public. Write original, meaningful code. Do not vendor a template and rename it.
- `docker compose up` must show the actual application without a `.env` file and without secret keys.
- `.env.example` contains placeholders only. Never commit real credentials, tokens, or `.env`.
- The keyless sandbox is a real mode. Missing Gemini, Sarvam, or Langfuse credentials must not crash the app and must not be described as a live provider call.
- Local PostgreSQL credentials in Compose (`vyaparvoice` / `vyaparvoice`) are sandbox defaults so the demo boots. They are not production secrets. Do not reuse them outside local Compose.
- Do not deploy, open a pull request, or push remotely unless the maintainer explicitly asks.

## Engineering bar

- Modular boundaries: API, schemas, persistence, integrations, and UI stay separate.
- Accessible, mobile-first UI. The merchant is on a phone, often one-handed. Large targets, visible focus, semantic text, and honest status.
- Persistent PostgreSQL. Schema changes go through Alembic.
- Transaction integrity and idempotency for every ledger mutation.
- Audit logs for confirmed business actions: who, what, when, and the idempotency key.
- Graceful degradation. A down database or an unconfigured provider is reported. It is not papered over with sample success.
- Pin compatible dependency versions. Frontend installs from `package-lock.json`. Backend installs from pinned requirements. Dockerfiles pin base image tags.
- Prefer a small, clear design over extra frameworks. Do not drop the quality bar to keep the diff small.
- Tests cover health, validation, confirmation gates, and money behavior as those features appear. Do not add tests that assert a fake success.

## Repository map

```
backend/     FastAPI application, Alembic, Pytest
frontend/    React application
docker-compose.yml
.env.example
```

Phase 1 delivers the branded main screen, `GET /api/health`, PostgreSQL, and Compose. The health payload includes `execution: "disabled"` until a confirmed ledger workflow exists. Later work adds shop data, the voice loop, and confirmed mutations on top of this base.

## Rules for later phases

- Provider adapters live under `backend/app/integrations/`. They must no-op or return a structured "not configured" result in the sandbox. They must not invent transcripts, model output, or balances.
- Money is integer paise, or another exact decimal type. Never binary floating point for ledger math.
- A mutation endpoint requires a confirmation token and an idempotency key. Repeating the same key returns the original result and does not post twice.
- Write the audit record in the same database transaction as the business write.
- The UI confirms the action in the merchant's language before execute, then reports only what the API committed.
- Keep the seven-step workflow visible. Do not skip Clarify or Confirm to make a demo look faster.

## Checks

From a clean tree, with Docker available and no `.env`:

```bash
docker compose up --build
```

Open `http://localhost:8080`. The page must load VyaparVoice and show the live health payload from the API.

Local checks:

```bash
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest

cd ../frontend
npm ci
npm run build
```

On Unix, use `.venv/bin/python` instead of `.venv\Scripts\python`.
