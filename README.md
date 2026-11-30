# VyaparVoice

Voice-first AI business operating assistant for Indian kirana merchants. A shopkeeper speaks a task. VyaparVoice understands it, checks the details, asks when something is unclear, and changes the books only after an explicit confirmation.

This repository is a Scaler × Wispr Flow Build for Bharat entry (Livelihoods and small business). Deadline: 30 November 2026, 11:59 PM IST.

## Phase 1

The running app is the branded VyaparVoice screen plus a real API health check backed by PostgreSQL. Ledger writes, speech recognition, and model calls are not wired yet. The health payload says `execution: "disabled"` so the screen cannot be mistaken for a completed sale or stock change.

No `.env` file and no API keys are required.

## Run with Docker

```bash
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080).

- Web UI: port 8080
- API: port 8000, including [http://localhost:8000/api/health](http://localhost:8000/api/health) and [http://localhost:8000/docs](http://localhost:8000/docs)
- PostgreSQL: port 5432, database `vyaparvoice`, user `vyaparvoice`, password `vyaparvoice`

Those database values are local sandbox defaults baked into `docker-compose.yml`. They are not production credentials. Optional provider keys belong only in an untracked `.env`, using `.env.example` as the template. Leaving them blank keeps the keyless sandbox.

## Local development

Start PostgreSQL with `docker compose up postgres -d`, then:

```bash
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\alembic upgrade head
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm ci
npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`. Open [http://localhost:5173](http://localhost:5173).

On Unix, call `.venv/bin/python`, `.venv/bin/alembic`, and `.venv/bin/uvicorn`.

## Checks

```bash
cd backend && .venv\Scripts\python -m pytest
cd frontend && npm run build
```

## Stack

React, TypeScript, Vite, Tailwind CSS, FastAPI, Python 3.12, PostgreSQL, SQLAlchemy, Alembic, Pydantic, LangGraph, Gemini, Sarvam AI, Langfuse, Docker Compose, Pytest.

Speech, Gemini, and Langfuse packages are installed and reported by `/api/health`. Without keys they stay in sandbox mode and are not called.
