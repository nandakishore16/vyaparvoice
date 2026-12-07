# Developer guide

Use Docker Compose v2 for the complete keyless sandbox. Use Python 3.12 for the API and Node.js 24 for the frontend when working outside containers. Check out the portfolio branch or the reviewed release before following this guide.

## Compose and seed data

From the repository root:

```sh
docker compose --env-file .env.example up --build --wait
```

Open [the application](http://localhost:8080), [API health](http://localhost:8000/api/health) or [FastAPI documentation](http://localhost:8000/docs). The API container runs Alembic and loads the demo inventory. The seed catalogue includes rice, sugar, milk, biscuits and cooking oil. Use **Manual sandbox** to prepare, inspect and confirm a real local action. Stop the stack with `docker compose down`. The named volume keeps confirmed records.

Compose publishes the web, API and database ports to the host. Use a trusted development network. The local database account and single-shop sandbox are intended for synthetic data.

## Run API and frontend directly

Start local PostgreSQL with `docker compose --env-file .env.example up -d --wait postgres`. In `backend/`, create and activate a Python 3.12 virtual environment:

```sh
python -m venv .venv
# POSIX
. .venv/bin/activate
# PowerShell equivalent: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt -r requirements-adk.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --port 8000
```

Alembic loads the baseline demo catalogue through the migration history. The default database URL matches local Compose. To use another disposable database, set `DATABASE_URL` in the API shell before migrations and startup.

In a separate terminal, from `frontend/`:

```sh
npm ci
npm run dev
```

Vite serves port 5173 and proxies HTTP and WebSocket API traffic to port 8000. On PowerShell systems that restrict scripts, use `npm.cmd` and invoke the virtual environment interpreter directly.

## Regression checks

In `backend/`, set `VYAPARVOICE_TEST_DATABASE_URL` to a dedicated disposable PostgreSQL database on an isolated service. Use a role permitted to create schemas. The fixtures create and drop tables or schemas, and the PostgreSQL cases skip when the URL is absent. The standard tests use fixtures in place of live providers.

```sh
python -m pytest -q
```

In `frontend/` with dependencies installed:

```sh
npm test
npm run typecheck
npm run build
```

Build output is written to `frontend/dist/`.

## Optional provider setup

| Setting | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Gemini intent interpretation through LangGraph |
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, `GEMINI_LIVE_MODEL` | Native audio through Vertex AI with Application Default Credentials |
| `SARVAM_API_KEY` | Optional speech endpoints |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `LANGFUSE_PROJECT_ID` | Optional workflow and Live metadata tracing |
| `LIVE_*_USD_PER_MILLION` | Inference estimates for the documented pricing scenario |
| `LIVE_PROJECTED_INFRASTRUCTURE_USD_MONTH` | Optional separate infrastructure scenario input |

### Authenticated Gemini Live

Use an authorized project with Vertex AI enabled and a principal with inference permissions. Authenticate with `gcloud auth application-default login`. If prompted, set the quota project with `gcloud auth application-default set-quota-project PROJECT_ID`. Set project, region and model in your shell or local `.env`. The submission used `asia-south1` and `gemini-3.8-live`. The handshake checks entitlement for the configured model and region.

Set `VYAPARVOICE_ADC_FILE` in the shell to the absolute path of the local ADC file outside the repo, then run:

```sh
docker compose -f docker-compose.yml -f docker-compose.adc.yml up --build --wait
```

The override mounts ADC read-only. Open localhost or HTTPS in a browser and grant microphone permission. **Audio test** exercises conversation. **Governed sales** exposes inventory and sale preparation. Live audio is sent to Google Cloud and can incur inference charges. The [evaluation harness](phase3-evaluation.md) is an explicitly authenticated, optional check.

### ADK operations agent

From `backend/`, install `requirements-adk.txt` in the virtual environment. The [agent module](../backend/enterprise_agent/agent.py) exposes six bounded tools. Local tests inject an Operations reader and use a disposable database. For interactive development, the Operations API can listen on loopback with a read-only synthetic database and a private application token. Set `VYAPARVOICE_OPERATIONS_ORIGIN` and `VYAPARVOICE_OPERATIONS_TOKEN` for the local agent, then run `adk web --host 127.0.0.1` from `backend/`. Set `VYAPARVOICE_OPERATIONS_MODEL` to an entitled model and configure the ADK model provider for interactive inference. For a managed origin, the client also needs credentials able to obtain an audience-bound identity token. [Local and managed verification guide](phase4-enterprise.md)

## Troubleshooting

- For connection errors, check `docker compose ps` and `docker compose logs api postgres`. Confirm that local ports 5432, 8000 and 8080 are free.
- If the database is empty after a direct start, verify the database URL and run `python -m alembic upgrade head` from `backend/`.
- If the microphone is unavailable, use HTTPS or localhost and check browser permissions. If Live rejects the handshake, check ADC, Vertex model entitlement and region.
- If backend cases skip, check the test database URL and the ADK dependency installation.
