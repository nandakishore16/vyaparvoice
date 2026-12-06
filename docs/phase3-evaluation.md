# VyaparVoice 2.0 Phase 3 evaluation

## Run the evaluation

The scope is a kirana counter sale with catalogue lookup, a quantity correction during readback, explicit approval, and a receipt linked to the ledger and audit record. The checkout noise scenario mixes overlapping synthetic chatter, periodic scanner beeps, and seeded residual noise at +10 dB speech-to-noise RMS. Noise overlays the utterance. It does not model room reverberation, very crowded shops, or prolonged background conversations.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts/evaluate_live.py --case all --language auto
```

The evaluation uses the installed Windows synthesizer by default. On other systems, pass `--fixtures <directory>` with the named phrases from the script as mono, 16-bit, 16 kHz WAV files. The default evaluation targets the local app and cancels the sales it prepares. A separate disposable API and database can run `--case correction --commit-isolated --origin <isolated-origin>` to verify a native committed receipt and spoken duplicate against live Gemini. The test compares stock, aggregate sales, transaction count, audit count and receipt identity. A duplicate receipt is scoped to the current Live session. The ledger dashboard remains the historical record after disconnect.

## Recorded verification on December 5, 2026

The backend suite passed 29 tests using isolated PostgreSQL schemas for counter transactions. The frontend suite passed five microphone tests and two timing tests. The production build typechecked and compiled.

| Actual live synthetic case | Result and measurement |
| --- | --- |
| Sale preparation, correction, stale confirmation and cancellation | Passed with a 5 kg draft corrected to 3 kg, rejection of the old proposal, and native cancellation audio |
| Interruption during readback | 257.74 ms from injected speech onset to receipt of the interruption event in the isolated run, with a 224.45 ms speech-start event. The earlier cancel run measured 365.19 ms to the interruption event. |
| Missing quantity | Native response, zero proposals, 1,756.70 ms to first non-silent PCM |
| Insufficient stock | Catalogue or validation evidence, native response, zero proposals, 1,690.39 ms to first non-silent PCM |
| Controlled checkout noise | Correct 2 kg draft at +10 dB speech-to-noise ratio, 1,994.18 ms to first non-silent PCM |
| Tools across the missing, stock and noise cases | Median 17.96 ms across 6 calls, range 1.10–157.89 ms |
| Native receipt and spoken duplicate | Passed against disposable PostgreSQL. One 3 kg sale, one stock decrement and one audit entry. The spoken repeat returned the same receipt. |
| Transaction completion | 19,908.21 ms from speech start to commit across the isolated workflow, including the correction and explicit approval |

The initial synthetic run without microphone pre-roll did not produce provider turns in three cases. The fixture now primes the stream before the first utterance. Both validation probes verified the absence of an invalid draft. Exact clarification wording remains a listening check. Sample counts are below the p95 threshold. Speaker-level barge-in remains unmeasured. The maintainer verified the physical microphone, native responses, and six manual retail cases in Phase 2.

### Measured usage and estimated cost

| Session | Audio input | Audio output | Text input | Text output | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Missing quantity | 224 | 77 | 1,195 | 119 | 0.003028 |
| Insufficient stock | 318 | 171 | 1,285 | 77 | 0.004316 |
| Noisy sale, cancelled | 349 | 194 | 2,896 | 295 | 0.006875 |
| Isolated commit and spoken receipt replay | 1,993 | 417 | 6,739 | 597 | 0.018724 |

These four sessions produced 2,884 audio input, 859 audio output, 12,115 text input and 1,088 text output tokens. Estimated inference cost was $0.03294225 across all four sessions and one successful sale. Applying that observed mix and cost to 100, 1,000 and 10,000 successful sales gives $3.29, $32.94 and $329.42, respectively. This is a small synthetic evaluation cohort with a deliberately high share of unsuccessful work. It does not establish a production forecast.

## What each timing measures

| Metric | Start and end points |
| --- | --- |
| Browser response estimate | Last locally detected above-threshold speech frame to estimated first device playback, mapped with the browser audio clock when available |
| Provider response | Gemini activity-end signal received at the API to first PCM relayed to the browser |
| Browser barge-in estimate | Locally estimated microphone onset during queued playback to completion of the browser stop calls |
| Server event to stop estimate | API interruption timestamp to completion of the browser stop calls, aligned with the lowest-RTT clock probe |
| Browser interruption handler | Arrival of the interruption event in the browser to completion of the stop calls |
| Early speech-start stop | A separate set of measurements when Gemini's speech-start event stops queued audio before the interruption event arrives |
| Synthetic interruption | Start of injected PCM speech to arrival of the server interruption event at the test client |
| Tool execution | Receipt of a function call to its validated result, including database work and application events |
| Transaction | First provider speech-start signal for the draft through the committed receipt, including any correction and merchant decision time. Preparation time is the fallback when the provider sends no speech-start signal. |

Browser onset estimates can be influenced by ambient noise and echo. Stop calls do not measure sound leaving the speaker. The synthetic WebSocket harness has no speaker or browser audio queue. The panel reports a median from five observations and a nearest-rank p95 from twenty. Percentiles from different measurement points are never pooled.

## Pricing and business assumptions

Google Cloud lists these non-global Gemini 3.8 Live API standard rates in USD per million tokens. Checked December 5, 2026. [Official Google Cloud pricing](https://cloud.google.com/model-garden/pricing)

| Usage | USD per million |
| --- | ---: |
| Text input | 0.75 |
| Audio input | 3.00 |
| Text output, including reasoning | 4.50 |
| Audio output | 12.00 |

Override the four rates with `LIVE_*_USD_PER_MILLION` in Compose. Session estimates multiply classified provider tokens by their corresponding rates. The input counts include tool-result tokens where Gemini supplies the breakdown. Prompt counts can include previous turns and system instructions. Unclassified usage stays visible and is excluded from the estimate. Any reported cache usage or missing breakdown marks coverage partial. The estimate uses standard rates for classified tokens. It excludes taxes, credits and infrastructure. Other Gemini models have a separate price schedule and show no estimate under these rates. [Google Cloud Live usage accounting](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api/best-practices)

The dashboard divides priced usage across all observed sessions, including rejected, abandoned and cancelled work, by successful sales in the priced sessions. It scales that ratio to 100, 1,000 and 10,000 successful sales per month. Sessions without usable provider data are reported as incomplete coverage. Counters and timings are tab-local. Langfuse receives metadata separately. Enter a deployment budget through `LIVE_PROJECTED_INFRASTRUCTURE_USD_MONTH` to show it separately. The application makes no infrastructure purchases and assumes no hosting tariff.

For illustration, manual entry taking 45 seconds and voice taking 25 seconds would save 20 seconds per transaction. At 1,000 transactions and ₹150 per hour, that is 5.56 hours and about ₹833 in staff time before inference and infrastructure. These assumed durations and labor rates are independent of the benchmark. Time saved is not necessarily cash saved.

## Physical microphone and language checks

1. Open [the local counter](http://localhost:8080), choose **Governed sales** and **Auto**, and allow microphone access. Request a small sale in your language, then listen for the product, quantity and total.
2. Interrupt during the readback, give a different quantity, and verify that the first proposal disappears. The evaluation panel separates speech-onset, server-event and browser-handler timings.
3. Tap the localized confirmation button once. Listen to the native Gemini receipt and inspect the ledger ID, audit ID, inventory and total. Say “Confirm the same sale again.” Verify that Gemini announces the sale was already recorded, the original receipt reappears, and inventory and totals stay the same.
4. Ask for a genuinely new sale, cancel with its button, and listen for the cancellation. Try an unspecified quantity and a quantity above stock.
5. Repeat the confirmation, replay and cancellation with English, Hindi and Telugu selected. Start another Auto session and code-switch while keeping the same primary language. For an acoustic latency claim, capture the microphone and speaker in a shared recording and measure the waveform boundaries. Repeat with controlled checkout noise and document the setup.

Google lists English, Hindi and Telugu as supported. Auto locks to the first substantive utterance as classified by Gemini and falls back to English for uncertainty. Fixed selections use persistent system instructions. Internal catalogue names, units and authorization remain language-independent. [Google Cloud language and voice support](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api/configure-language-voice)

A live native cancellation announcement probe produced 12 PCM chunks in English, 11 in Hindi and 11 in Telugu. In-memory Gemini output transcription provided matching language evidence for each. The probe retained no audio or transcript. The separate automated tests verify that language selection preserves the confirmation gate and that a receipt replay leaves the ledger, stock and audit count intact.

The final Phase 4 physical checks passed for English, Hindi and Telugu on a microphone and speaker. They were qualitative product checks. No synchronized physical waveform, acoustic interruption latency, or physical p95 was recorded. Separately, Chrome's offline audio renderer verified that 5,419 injected PCM samples played contiguously and in order after a timing gap, an advisory voice-activity event, and disconnect. The offline result measures browser scheduling under a synthetic fixture.

Langfuse stores session, tool, timing, usage and outcome metadata. The panel shows a trace ID if one was created and a direct link when `LANGFUSE_PROJECT_ID` is configured. An ID proves local trace creation. Remote ingestion requires a separate check. The trace contains no audio, transcripts, receipt contents or credentials.

The Langfuse Observations API v2 returned 10 recent Live session spans and 9 transaction outcome spans. A retrieved outcome trace also contained tool and provider-usage spans. [Langfuse Observations API](https://langfuse.com/docs/api-and-data-platform/features/public-api)
