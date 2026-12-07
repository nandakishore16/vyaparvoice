# VyaparVoice Enterprise Operations

## Status

| Gate | Result |
| --- | --- |
| Google ADK agent implemented | Six read-only supervisor tools with a fixed service origin |
| Local ADK execution tested | Yes. The ADK runner dispatched all six requests into the authenticated FastAPI service against disposable PostgreSQL. The model's tool choices were scripted for a deterministic, non-billable test. |
| Managed Agent Runtime deployed and directly verified | `projects/694412715054/locations/asia-south1/reasoningEngines/274693188990533632` |
| Gemini Enterprise custom agent registered | Agent `14059209627056994048` is enabled in global app `vyaparvoice-enterprise-ope_1796535157402`. |
| Signed-in Gemini Enterprise execution | Blocked by Google Identity setup. The standalone organization lacks a Cloud Identity directory customer association. |

Authenticated direct invocation returned five products including 50 kg of rice, no products at or below 10 in their respective units, ₹0 in sales, zero transactions, no seven-day audit or workflow events, and the historical synthetic estimate of US$0.03294225 per successful sale. These six tool responses came from the isolated supervisor database and the dated evaluation endpoint. Anonymous API requests, one-credential requests, and transaction writes were rejected.

Console **Agents → Preview** opens the signed-in Enterprise app and depends on the same identity configuration. StreamAssist excludes registered ADK agents, and this registration advertises no A2A interface. The direct runtime result and enabled registration are verified independently. [Identity setup](https://docs.cloud.google.com/gemini/enterprise/docs/configure-identity-provider) · [Agent preview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview) · [StreamAssist coverage](https://docs.cloud.google.com/gemini/enterprise/docs/invoke-agent-streamassist)

Gemini 3.8 Live serves the merchant counter and has its own native audio integration. The ADK agent serves an operations supervisor. It reads inventory, low-stock items, sales totals in paise, aggregate audit counts, current action outcomes, and the dated synthetic latency and inference baseline.

The agent calls a separate private Operations API. That service uses one server-configured synthetic supervisor database and a least-privilege read-only PostgreSQL role. Its reads run in read-only transactions. No tool accepts a shop, database, customer, or session selector. Audit reads omit actor, raw details, idempotency keys and receipt contents. Performance results label the dated latency benchmark and show current database workflow counts separately. An upstream error produces an unavailable result.

## Local verification

From `backend`, install the optional `requirements-adk.txt` in a dedicated working environment if ADK is absent. Keep the normal retail install on `requirements.txt`; ADK can select different transitive WebSockets and OpenTelemetry versions. Set `VYAPARVOICE_TEST_DATABASE_URL` to an isolated disposable PostgreSQL test server and run `python -m pytest tests/test_operations.py`. The tests exercise the authenticated API through the ADK runner, compare seeded data, reject unauthorized requests, omit private fields, and verify that PostgreSQL rejects writes in an operations transaction.

For local interactive use, start `uvicorn app.api.operations:app --host 127.0.0.1 --port 8090` with a read-only synthetic database DSN and a private `OPERATIONS_TOKEN` of at least 32 characters. Set `VYAPARVOICE_OPERATIONS_ORIGIN=http://127.0.0.1:8090` and the matching `VYAPARVOICE_OPERATIONS_TOKEN` for the agent. Run `adk web --host 127.0.0.1` from `backend`. An interactive hosted model query can consume Gemini tokens. The local tests run without model billing.

## Managed deployment runbook

Discovery Engine is enabled. Registration used an assigned seat from the existing Gemini Enterprise Plus trial, which showed an end date of January 5, 2027. The trial entitlement covers registration. Web-app authentication requires a separate supported identity configuration. [Edition comparison](https://docs.cloud.google.com/gemini/enterprise/docs/editions) · [Licensing](https://docs.cloud.google.com/gemini/enterprise/docs/licenses)

The optional Mumbai resources are `vyaparvoice-operations` Cloud Run, `vyaparvoice-ops-api` and `vyaparvoice-agent` runtime identities, the read-only `vv_ops_demo` database on the already approved Cloud SQL instance, Secret Manager versions `vyaparvoice-ops-database` and `vyaparvoice-ops-token`, the `VyaparVoice Enterprise Operations` Agent Runtime and the private staging bucket `vyaparvoice-agent-stage-694412715054`. Configure the operations database before publishing the agent. The bootstrap script can create the dedicated reader using `--include-operations` during a fresh approved provisioning. For a later operations deployment, create only the additional database and reader through the same SQL grants, leaving reviewer shops intact.

Deploy [the Operations API manifest](../deploy/cloud-run-operations.yaml) as a private service. Its runtime identity gets Cloud SQL Client and access only to its two secrets. The agent's dedicated account gets Vertex AI User, Cloud Run Invoker only on this API, and Secret Accessor only on the scoped operations token. Use the managed service account delegation required by Agent Runtime. The client obtains the Cloud Run ID token from its runtime identity and sends a separate scoped application token. Confirm that a request from an unrelated principal is rejected. [Agent Runtime service identity setup](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/setup) [Cloud Run service authentication](https://docs.cloud.google.com/run/docs/authenticating/service-to-service)

Use `deploy/requirements-runtime.txt` in a dedicated packaging environment and preview `deploy/agent_runtime.py` without `--apply`. The script targets `agentplatform.Client().runtimes` in Mumbai with `AdkApp`, zero minimum instances and a pinned secret reference. Only pass `--apply` after explicit approval. An approved global Gemini Enterprise app can register a Mumbai runtime. For a US or EU app, revisit compatible regions before deploying. Use `deploy/enterprise-registration.json` with the actual runtime resource name and the authorized app, or register through **Agents → Add agent → Custom agent via Agent Runtime**. [ADK quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk) [Runtime SDK migration](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/sdk-migration) [Custom agent registration](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)

For an illustrative active hour at 1 vCPU and 1 GiB, the list-rate Agent Runtime example is $0.094 before model tokens, session operations, private API usage and license charges. The official rates are $0.085 per vCPU-hour and $0.009 per GiB-hour. The Runtime pricing page excludes waiting time between prompts. The proposed zero-minimum configuration and staging storage must be verified in the account after approval. [Agent Runtime pricing](https://cloud.google.com/products/gemini-enterprise-agent-platform/pricing)

Verify direct managed-runtime invocation first. Then sign in to Gemini Enterprise as an authorized supervisor, ask for inventory, recent audit counts and cost assumptions, and verify tool spans and values against the supervisor database. Try to create a sale, request customer records, and reference another user's sessions. Confirm only tool-backed reads are available and no record changes. Record runtime, registered agent and app identifiers only after those operations succeed.
