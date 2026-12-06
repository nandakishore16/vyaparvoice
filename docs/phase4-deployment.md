# Phase 4 public prototype runbook

The provisioning and early acceptance notes below are historical. The current release, physical listening results, and signed-in Enterprise limitation are recorded in the [submission handoff](phase4-submission.md).

## Approval status and cloud readiness

**P0 approved through December 13, 2026.** The Mumbai PostgreSQL instance `vyaparvoice-demo-pg`, registry `vyaparvoice-demo`, runtime identity `vyaparvoice-review`, and three Secret Manager entries were created. All four reviewer databases reached Alembic head. Each reviewer login read five seeded products and lacked CONNECT on the peer database checked.

The approved Cloud Build fallback published both images using the default `E2_STANDARD_2` worker. Build `6266397a-dd7f-4b01-9295-a61fa35da2f1` took approximately 87 seconds with a 540-second timeout. The temporary build bucket and source archive were removed and the dedicated build identity was disabled.

The reviewer prototype is at [VyaparVoice reviewer access](https://vyaparvoice-review-694412715054.asia-south1.run.app). The service is running revision `vyaparvoice-review-00001-gpm` in Mumbai. Open the link and enter the code provided privately by the organizer. No Google Cloud account or API key is required. Codes are in the ignored operator directory. The first code was used for deployment acceptance, including one synthetic sale, so use one of the other codes to start with an untouched shop.

Public HTTPS checks verified the sign-in gate, secure cookie, microphone permissions header, and Cloud SQL health. An English synthetic PCM test verified both inventory tools against PostgreSQL, corrected a two-kilogram proposal to three kilograms, rejected stale confirmation, committed one sale after explicit confirmation, replayed the same receipt, and left the peer shop unchanged. The model emitted native audio and Langfuse received the public session smoke trace. The physical microphone and speaker check remains manual. In a fresh browser, sign in, start the Live counter, allow microphone access, and ask how much rice is in stock. Listen to the answer and interrupt it with a correction.

Public Hindi and Telugu synthetic sessions connected and returned native PCM. The expected inventory and product lookup events did not arrive within the acceptance deadlines. The earlier local multilingual results are recorded separately. Remote Langfuse confirmed the deployed session smoke trace and setup span. The remote tool and checkout outcome spans are still unverified.

Read-only checks on December 5, 2026 found an active, organization-linked project named `project-0ce2fdf8-a138-469b-b17` and an open linked billing account. Vertex AI and Cloud Storage were enabled. Cloud Run Admin, Cloud SQL Admin, Secret Manager, Artifact Registry, and Discovery Engine were disabled. Project IAM's permission test returned create permissions for Cloud Run services/jobs, Cloud SQL, Artifact Registry, Secret Manager, service accounts, API enablement, Agent Runtime, and Enterprise agents. Actual deployment is still subject to organization policies and service quotas.

Cloud Service Usage reported a Mumbai Cloud Run instance quota of 100 and an Agent Platform environment CPU quota of 200. Cloud SQL quota metadata was readable, with a Developer-edition instance metric visible. The proposed Enterprise-tier capacity and dynamic Gemini Live capacity still require deployment-time preflight. Discovery Engine returned `SERVICE_DISABLED` when listing Enterprise apps in global, US and EU. The Enterprise subscription, assigned licenses, and app visibility are unverified. The Budgets API was unavailable. The selected billing account's [Credits page](https://console.cloud.google.com/billing/credits) is where a billing viewer can confirm any promotional balance, expiration, and covered SKUs. The budget assumes no credits. Alerts are notifications.

Mumbai is a supported Cloud Run, Cloud SQL for PostgreSQL, Artifact Registry, Agent Runtime and Gemini Live location. The working local Gemini 3.8 Live session already uses `asia-south1`. The design uses regional images and co-located PostgreSQL. Secret Manager automatic replication is used for the few demo secrets. [Cloud Run](https://docs.cloud.google.com/run/docs/locations) [Cloud SQL](https://docs.cloud.google.com/sql/docs/postgres/locations) [Artifact Registry](https://docs.cloud.google.com/artifact-registry/docs/repositories/repo-locations) [Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-locations) [Gemini 3.8 Live](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-live)

## Architecture and approval scope

```mermaid
flowchart LR
    R[Reviewer with private code] -->|HTTPS and WSS| N[Nginx and React ingress]
    N -->|localhost| F[FastAPI sidecar]
    F -->|Runtime identity and native audio| G[Gemini 3.8 Live in Mumbai]
    F -->|Cloud SQL proxy socket| P[(One PostgreSQL instance, separate reviewer databases)]
    F -->|Metadata only| L[Langfuse]
```

| Component | Name and location | Settings |
| --- | --- | --- |
| Cloud Run | `vyaparvoice-review`, `asia-south1` | Nginx ingress and FastAPI sidecar in one service. Zero minimum instances, one maximum at service and revision levels, 12 HTTP requests per instance, 165-second request timeout. |
| Cloud SQL | `vyaparvoice-demo-pg`, `asia-south1` | PostgreSQL 16 Enterprise, zonal `db-f1-micro`, 10 GiB SSD, no automatic storage growth. Separate databases and logins for four reviewer codes. |
| Artifact Registry | `vyaparvoice-demo`, `asia-south1` | Two Linux amd64 image digests, built locally. Cloud Build is unnecessary. |
| Secret Manager | `vyaparvoice-reviewer-accounts`, `vyaparvoice-langfuse-public`, `vyaparvoice-langfuse-secret` | Three pinned versions, automatic replication. |
| Runtime service identity | `vyaparvoice-review@PROJECT_ID.iam.gserviceaccount.com` | Vertex AI User for Gemini, Cloud SQL Client for socket connections, Secret Accessor on those three secrets. Cloud Run obtains ADC from its runtime identity. |
| Existing integrations | Vertex AI and Langfuse | Existing project and Langfuse account. Provider secrets are available only in the server container. |

Use the same origin for the UI, API, and WebSocket so the browser sends the reviewer cookie without custom WebSocket authorization. The app tracks prepared actions and receipts in PostgreSQL. A live proposal token is bound to its WebSocket session. After a disconnect, start a new session and check the ledger if a confirm command was in flight. A new connection starts with a clean proposal state.

Cloud SQL has no authorized public networks. The public address is the transport for the IAM-authenticated, encrypted built-in Cloud SQL Auth Proxy. Application connections use per-database passwords through the Unix socket. A private IP path would require a VPC and egress setup. If the organization disallows this connection setup, pause for a revised network plan. [Cloud SQL connection options](https://docs.cloud.google.com/sql/docs/postgres/connection-options) [Cloud Run socket setup](https://docs.cloud.google.com/sql/docs/postgres/connect-run) [Cloud Run WebSockets](https://docs.cloud.google.com/run/docs/triggering/websockets)

Four high-entropy review codes grant four distinct synthetic shops. The gate sets a Secure, HttpOnly, SameSite Strict cookie and checks the configured HTTPS Origin on every WebSocket and write. Login attempts and normal requests are rate-limited in process. A PostgreSQL advisory lock allows one active Live socket per reviewer database. A durable counter permits eight admissions per code. The instance permits two Live sockets, each with 120 seconds of relay time, bounded audio speed and output, and a bounded number of text commands. Failed provider connections consume an admission once granted. The local Compose profile keeps the earlier sandbox and legacy adapters.

For deployed credential diagnostics, read the account payload into process memory and report only allowlisted fields such as the reviewer database name, secret version number, and pass or fail status. Suppress raw parser and connection exceptions, request headers, command output that contains secret payloads, and shell tracing. Pass secret material through process input or through the runtime's Secret Manager reference. Use the version pinned on the serving revision when identifying deployed credentials. Remove local database credential inputs once Secret Manager is verified.

Reviewer routes expose only the governed counter, shop summary, own ledger, stock and guarded transaction actions. The reviewer service has no operations, legacy model, Sarvam or API schema routes. Application-instance capacity and admission controls bound the demo workload. Revisions may overlap briefly during rollouts, so keep one serving revision and remove superseded revisions after verification. These controls do not turn Google billing alerts into a hard spend limit.

## Cost approval

USD list prices checked on December 5, 2026 using the official Cloud Billing Catalog and service pricing pages. Estimates assume 730 hours per month, no applied credits, at most 2 GiB of images, up to 10 GiB of charged backups, and a short review window. [Cloud Billing Catalog](https://docs.cloud.google.com/billing/v1/how-tos/catalog-api) [Cloud SQL](https://cloud.google.com/sql/pricing) [Cloud Run](https://cloud.google.com/run/pricing) [Artifact Registry](https://cloud.google.com/artifact-registry/pricing) [Secret Manager](https://cloud.google.com/secret-manager/pricing)

| Charge | Assumption | Estimate |
| --- | --- | ---: |
| Cloud SQL micro compute | $0.0126/hour, SKU `68AA-006F-9952` | $9.20/month |
| Cloud SQL SSD | 10 GiB at $0.204/GiB-month, SKU `42A1-880A-9B0F` | $2.04/month |
| Cloud SQL backup allowance | 0–10 GiB at $0.096/GiB-month, SKU `D737-A9D2-80AB` | $0–$0.96/month |
| Cloud Run idle | Zero minimum instances and no requests | $0 compute while scaled to zero |
| Cloud Run active example | At most 32 admissions × 180 billed seconds, two vCPUs and 0.75 GiB across both containers. Mumbai active-instance rates are $0.000018/vCPU-second and $0.000002/GiB-second. A request-tier estimate uses $0.0000336 and $0.0000035. | $0.22–$0.40 for this allocation before cold starts, retries, idle intervals, and free tier. Plan $1. |
| Artifact Registry | 2 GiB at $0.10/GiB-month before free storage | $0.20/month |
| Secret Manager | 3 active versions within account free allowances, then $0.06 per version-month and $0.03 per 10,000 accesses | $0 with available allowances |

Cloud SQL and images are about **$11.24–$12.40/month idle**, before tax, cross-region traffic, logging overages or account-wide allowance consumption. The approved P0 window runs through **December 13, 2026**, with a **$20 planning allowance** and manual cleanup after the review window. Eight days of database and registry costs prorate to about **$2.96–$3.26**. The project owner confirmed ₹9,228.69 in hackathon credits expiring January 3, 2027 and ₹27,732.38 in Welcome credits expiring March 5, 2027. Verify applied credits and covered SKUs in Billing reports. The estimates use gross prices.

Gemini inference is separate. The Phase 3 sample cost $0.03294 per successful sale at four sessions per success. Applying that mix to 32 admissions gives about eight successes and $0.26 in inference. Longer conversations and larger token counts can raise charges. The $20 allowance includes $5 reserved for inference and headroom for platform usage. It excludes Enterprise licensing and Agent Runtime. No permanent infrastructure or paid subscription is proposed for this approval. [Gemini Live pay-as-you-go rates](https://cloud.google.com/model-garden/pricing)

Neon is a PostgreSQL-compatible fallback if the team prefers a third-party account. Its Free plan advertises 100 CU-hours and 1 GB of storage per project. Singapore would add a cross-region hop, new credentials, and possible database wake latency. Use direct PostgreSQL connections with certificate verification for the session-level locking design. Cloud SQL avoids the additional provider and keeps the database in Mumbai. [Neon Free plan](https://neon.com/blog/how-to-make-the-most-of-neons-free-plan) [Neon regions](https://neon.com/demos/regional-latency)

## Deployment after approval

1. Verify the billing credit scope in the console and check the public Cloud Run IAM policy, Cloud SQL public-IP constraint, Mumbai regional quota, and runtime identity policy. Enable `run.googleapis.com`, `artifactregistry.googleapis.com`, `sqladmin.googleapis.com`, `secretmanager.googleapis.com`, and `iam.googleapis.com` if needed. `aiplatform.googleapis.com` is already enabled. Leave Discovery Engine disabled for a P0-only deployment.
2. Create `vyaparvoice-demo` as a Docker repository in Mumbai. Create the reviewer service account without keys. Grant `roles/cloudsql.client` and `roles/aiplatform.user` on the project and `roles/secretmanager.secretAccessor` individually on the three reviewer secrets. Grant the deployment principal `roles/iam.serviceAccountUser` on this account.
3. Create Cloud SQL Enterprise PostgreSQL 16, `db-f1-micro`, `ZONAL`, `10 GiB SSD` in Mumbai. Keep authorized networks empty, require connector access if policy and selected edition support it, enable daily backups with short retention, keep deletion protection during review, and cap storage. Use the existing Google identity to run the official Cloud SQL Auth Proxy on loopback port 5433. Set `VYAPARVOICE_PROVISION_DSN` for the migration operator privately and run the following from `backend`. The script uses Alembic before granting the reviewer role DML and writes private input files without printing their contents.

   ```powershell
   .\.venv\Scripts\python.exe scripts/provision_demo.py --approve-fresh-demo-databases --connection-name project-0ce2fdf8-a138-469b-b17:asia-south1:vyaparvoice-demo-pg --reviewers 4
   ```

4. Add `deploy/generated/reviewer-accounts.json` as a version of `vyaparvoice-reviewer-accounts` and import the existing Langfuse keys into the two scoped secrets. Share each value from `review-codes.json` privately with its intended reviewer. Keep both files out of Git, screenshots and submissions.
5. Build and push the backend and reviewer frontend as separate images to Artifact Registry. For the frontend, use `--build-arg NGINX_CONFIG=nginx.cloud.conf --build-arg VITE_REVIEWER_MODE=true`. Both builds must target Linux amd64. Use immutable digests in `deploy/cloud-run-reviewer.yaml`. Resolve the HTTPS origin from Cloud Run's [deterministic URL format](https://docs.cloud.google.com/run/docs/triggering/https-request) and verify the service's actual URL on creation. Substitute the real Langfuse host and pinned secret versions. Keep rendered configuration under `deploy/generated/`.
6. Apply the rendered configuration with `gcloud run services replace deploy/generated/reviewer.yaml --region asia-south1 --project project-0ce2fdf8-a138-469b-b17`. Check startup, revision readiness, and the service URL. Grant `roles/run.invoker` to `allUsers` on the reviewer service only after the application gate is verified. The Enterprise operations service stays private.
7. Run the acceptance checks below and capture the actual public URL and outcomes. If the public policy is blocked, stop and report the organization constraint before changing security settings.

## Acceptance and reviewer walkthrough

- Open the actual HTTPS URL in a fresh browser profile. Verify that the code is required, sign in, and check that the shop shows seeded stock and an empty ledger. Use a second profile with a different code. Verify that each shop has its own inventory and ledger and that one code's pending action cannot confirm in the other shop.
- Start **Governed sales**. Grant microphone permission and ask “How much rice is in stock?” and “What do we have in stock?” Compare the answers with the dashboard. Run this in English, Hindi and Telugu. In Hindi say “चावल” and in Telugu say “బియ్యం”.
- Ask to sell 5 kg of rice. While Gemini is speaking, interrupt with “Make it 3 kg.” Listen for the revised quote. Check that stock and the ledger stay unchanged before confirmation. Confirm once, check that the receipt and audit appear, then say “Confirm the same sale again.” Confirm the same receipt ID returns with a single stock change and audit row. Prepare and cancel a new draft and check that stock stays unchanged.
- Close the browser and sign back in. Confirm persisted records and stock. Start a new session if a reviewer Live window expires. Check that two simultaneous codes are isolated, one code cannot hold two Live sessions, and a code at its admission limit cannot start a new provider session.
- Verify in Langfuse that the session produced tool, usage, and outcome spans. Search publicly served files and responses using secret fingerprints only, and check startup output and headers for credential exposure. The evaluation panel separates estimates, synthetic interruption, and physical playback evidence.
- Bounded automation can verify the HTTPS handshake, signed-out status, WebSocket and response PCM, normalized identifiers, DB-backed totals, stale and duplicate confirmations, quotas, and isolation. The physical microphone, playback, and end-to-end acoustic interruption steps require a real browser and audio environment. Physical latency remains unmeasured until a synchronized mic/speaker test is recorded.

## Cleanup

At the approved cutoff, remove public invoker access and delete `vyaparvoice-review`. If the optional Enterprise path was provisioned, delete the registration, runtime and `vyaparvoice-operations` service. Stop the operator proxy. With retention approved, remove deletion protection and delete only `vyaparvoice-demo-pg`. Check for retained demo backups and delete them only when no retention is needed. Remove the demo Artifact Registry repository, dedicated Secret Manager versions, runtime service accounts, their project bindings, and any temporary agent staging bucket. Keep the project's existing billing account, APIs used elsewhere, and unrelated resources. Confirm that billing no longer shows ongoing demo usage.
