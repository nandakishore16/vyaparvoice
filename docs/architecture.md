# Architecture

The [system diagram](../README.md#system-architecture) shows the deployed service topology. The local sandbox uses the same transaction services on Compose PostgreSQL. [LangGraph](../backend/app/agents/workflow.py) routes the optional intent endpoint through structured interpretation and validation. [LiveCounter](../backend/app/agents/live_counter.py) owns native-audio tool dispatch and proposal state. Both paths use the [transaction service](../backend/app/services/transactions.py).

## Governed sale sequence

```mermaid
sequenceDiagram
    actor M as Merchant
    participant U as Browser
    participant C as FastAPI LiveCounter
    participant L as Gemini Live
    participant P as PostgreSQL
    M->>U: Speak sale instruction
    U->>C: Stream PCM
    C->>L: Relay audio for interpretation
    L->>C: Look up product and prepare sale
    C->>P: Resolve catalogue and validate quantity and stock
    alt Missing or ambiguous details
        C-->>U: Clarification with available facts
        M->>U: Provide specific details
    else Valid proposal
        C->>P: Save pending action
        C-->>U: Present proposal and readback
        opt New utterance or interruption
            C->>P: Cancel superseded pending action
            C-->>U: Clear proposal
            Note over M,C: Correction starts a new preparation
        end
        alt Cancel current proposal
            U->>C: Cancel with proposal ID
            C->>P: Cancel pending action
        else Confirm current proposal
            U->>C: Confirm with proposal ID
            alt Previously committed
                C-->>U: Replay receipt
            else Stale or missing proposal
                C-->>U: Reject confirmation
            else Readback completed and confirmation valid
                C->>P: Revalidate and commit stock, ledger and audit atomically
                P-->>C: Committed result
                C-->>U: Receipt with audit reference
            end
        end
    end
```

The model can look up inventory and prepare a sale. The browser sends a proposal ID, while the confirmation token stays server-side. An in-progress readback prevents early approval. The ledger and audit share the same commit, so a failed write cannot produce a successful receipt.

## Native audio pipeline

```mermaid
flowchart LR
    M[Microphone] --> W[AudioWorklet and resampling]
    W --> I[Mono 16 kHz PCM16]
    I --> S[Browser WebSocket]
    S <-->|Binary PCM and JSON events| A[FastAPI WebSocket bridge]
    A <-->|Realtime audio and tool events| G[Gemini Live]
    S --> B[24 kHz PCM16 playback queue]
    B --> C[Web Audio clock]
    C --> P[Speaker]
    S -. Interruption event .-> F[Stop scheduled sources and clear queued frames]
    F -.-> B
```

The [worklet](../frontend/src/audio/live-mic.js) emits fixed 640-byte PCM frames. The [playback queue](../frontend/src/audio/livePlayback.ts) buffers irregular output chunks and schedules against the audio clock. Its target adapts between 100 and 220 ms after underruns. Turn completion flushes short tails and a normal socket close drains buffered playback. An interruption stops scheduled sources and clears pending frames. The [browser client](../frontend/src/api/liveAudio.ts) manages session teardown and microphone resources.

## Security boundaries

```mermaid
flowchart LR
    R[Reviewer browser] -->|Private code then scoped cookie| G[Reviewer gateway]
    subgraph Reviewer boundary
        G --> C[Cloud Run API and WebSocket]
        C --> B[(Reviewer shop databases)]
    end
    C -->|Reviewer runtime identity| V[Vertex AI]
    subgraph Operations boundary
        A[Managed ADK runtime] -->|Service identity and scoped token| O[Private Operations API]
        O -->|Read-only role| D[(Isolated supervisor database)]
    end
    S[Secret Manager] -. Runtime secret bindings .-> C
    S -. Runtime secret bindings .-> O
```

Reviewer cookies are Secure, HttpOnly and SameSite Strict. The gateway pairs origin checks and rate limits with PostgreSQL-backed admission limits and a per-shop concurrency lock. Each reviewer code maps to a synthetic shop. Reviewer service identity accesses Vertex AI and the configured database resources. The ADK runtime uses an audience-bound identity token for Cloud Run along with the scoped application token. The Operations API exposes bounded reads using a distinct database role and returns aggregate evidence. [Deployment controls](phase4-deployment.md) · [Operations tool verification](phase4-enterprise.md)
