# VyaparVoice 2.0 submission handoff

AgenticForge AI · Nanda Kishore Balla · Voice-Driven Agentic Workflow Automation

Submission deadline December 6, 2026, 11:59 PM IST.

| Submission field | Prepared material |
| --- | --- |
| Prototype brief | VyaparVoice helps a kirana cashier check stock and prepare a sale while serving customers. During readback the cashier can interrupt and correct the quantity in English, Hindi or Telugu. A verified quote becomes a PostgreSQL sale only when the cashier confirms. The receipt is replayable with one stock decrement and one audit record. |
| Working public prototype | [VyaparVoice reviewer access](https://vyaparvoice-review-694412715054.asia-south1.run.app). Enter the reviewer code supplied privately. |
| Public GitHub repository | [nandakishore16/vyaparvoice](https://github.com/nandakishore16/vyaparvoice). Submission changes are local pending an explicit commit and push approval. |
| Viewable 1–2 minute demo video | Attach the final recording and verify the link opens for someone without edit access. |
| Build journey | Started with deterministic validation, explicit confirmation, idempotency and Langfuse. The judges' feedback led to a focused kirana checkout, Gemini Live native audio, spoken correction, multilingual inventory tools and measured unit economics. Phase 4 added scoped reviewer access and a separate Google ADK supervisor agent. |
| Final PDF presentation | Attach the final PDF and verify the link opens for someone without edit access. |

## Reviewer walkthrough

1. Open the public HTTPS prototype and enter the code supplied privately. A Google Cloud account and API key are unnecessary for the retail prototype. Choose **Governed sales**, select English, Hindi, Telugu, or Auto, then select **Start live audio** and allow the microphone. Each admission provides up to 120 seconds. Select **Stop live audio** when done.
2. Ask what is in stock and how much rice is available. Show that both answers match the database.
3. Request 5 kg of rice. During the native readback, interrupt and correct the quantity to 3 kg. Show the revised quote and unchanged stock.
4. Confirm the corrected sale. Show the receipt, audit reference, and stock decrement. Ask to confirm again, then compare the original receipt and ledger count. Prepare and cancel another draft.
5. Show latency, Langfuse evidence and the inference estimate. Explain where each measurement stops and that acoustic end-to-end barge-in and p95 remain unmeasured. For the supervisor demo, show the direct managed-runtime tool results and the enabled Enterprise registration as separate evidence.

See the [public acceptance checklist](phase4-deployment.md) and [recorded Phase 3 evidence](phase3-evaluation.md).

## Latest verification

| Check | Result |
| --- | --- |
| Public release | Cloud Run revision `vyaparvoice-review-00007-jpr` is the verified reviewer release. Operator sign-in, database health, inventory, overview and ledger passed read-only HTTPS checks. |
| Synthetic browser playback | The old build left a gap of about 69 ms between the first two scheduled chunks, stopped playback on an advisory speech-start event, and cleared the queue when the connection closed. The new build rendered all 5,419 injected PCM samples contiguously and in order through Chrome's offline audio renderer. Frontend regression tests also verified underrun recovery, short tails, and explicit interruption. |
| Gemini Live | Separate synthetic text probes returned native PCM and inventory results in English, Hindi and Telugu against local stock. The English run produced a confirmed sale and replayed receipt with one ledger entry. Earlier public Hindi and Telugu synthetic probes missed their tool deadlines. |
| Physical listening | The operator passed physical microphone and speaker checks for English, Hindi and Telugu. The check establishes qualitative functionality. It supplies no timing distribution or acoustic cancellation measurement. |
| Regression and layout | 46 backend tests passed with disposable PostgreSQL and ADK. All 12 frontend tests, TypeScript typecheck and the production build passed. Dashboard layout and keyboard controls passed at 360, 390, 768, 1280 and 1440 px. |
| Langfuse | A historical English trace from the public deployment contained inventory, lookup, prepare, confirm, and usage spans. Outcome spans recorded quantity correction, execution, and duplicate prevention. |
| Reserved judge shops | The last direct Cloud SQL check after credential rotation verified eight available Live admissions per judge. Phase 5 public health verification uses operator read routes and consumes no admissions. Reviewer access codes are shared through a private channel only. |
| Gemini Enterprise | Managed runtime `projects/694412715054/locations/asia-south1/reasoningEngines/274693188990533632` passed all six direct authenticated tools. Registration `14059209627056994048` is enabled in the global app. Signed-in execution is blocked because the standalone organization lacks a Cloud Identity customer association. |

## Final submission

- Include the public HTTPS link and approved GitHub branch or commit. Confirm the reviewer codes were delivered privately and keep them out of all public materials.
- Attach the viewable video and PDF links. Verify who can open them and redact any sign-in code, browser token, credential, or private configuration visible in captures.
- Label the six results as **direct managed Agent Runtime** evidence. Label the console entry as **enabled Gemini Enterprise registration**. Report the organizational identity blocker for signed-in Enterprise execution.
