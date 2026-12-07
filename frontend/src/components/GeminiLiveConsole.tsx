import { useEffect, useRef, useState, type ReactNode } from "react";
import { microphoneFrame } from "../api/liveAudio";
import { eventToStopEstimate } from "../audio/liveTiming";
import { LivePlayback } from "../audio/livePlayback";
import { money } from "../api/business";
import { counterCopy, type CounterLanguage } from "./counterCopy";
import { LiveEvaluation, type Metric, type SessionEvidence, type TraceReference } from "./LiveEvaluation";
import microphoneModule from "../audio/live-mic.js?url&no-inline";

const emptyAudio = { microphone: false, rms: 0, sent: 0, received: 0 };

type Unit = "kg" | "litre" | "piece";
type Sale = { product_name: string; quantity: string; unit: Unit; unit_price_paise: number; amount_paise: number };
type Proposal = { proposal_id: string; action: Sale; expires_at: string; ready: boolean };
type Receipt = {
  transaction_id: string; description: string; amount_paise: number;
  sale: Sale; replayed: boolean;
  audit: { id: string; actor: string; created_at: string; confirmation_method: string };
};
type Lookup = { product_name: string; stock: string; unit: Unit };
const emptyEvidence: SessionEvidence = { usage: null, outcomes: {} };

export function GeminiLiveConsole({ onTransaction, children }: {
  onTransaction: () => void;
  children: ReactNode;
}) {
  const [status, setStatus] = useState("Ready to start");
  const [active, setActive] = useState(false);
  const [session, setSession] = useState("Disconnected");
  const [audio, setAudio] = useState(emptyAudio);
  const [retail, setRetail] = useState(true);
  const [selectedLanguage, setSelectedLanguage] = useState<CounterLanguage | "auto">("auto");
  const [language, setLanguage] = useState<CounterLanguage>("en");
  const [metrics, setMetrics] = useState<Metric[]>([]);
  const [evidence, setEvidence] = useState<SessionEvidence>(emptyEvidence);
  const [completedSessions, setCompletedSessions] = useState<SessionEvidence[]>([]);
  const [trace, setTrace] = useState<TraceReference | null>(null);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [product, setProduct] = useState<Lookup | null>(null);
  const [activity, setActivity] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const counterSocket = useRef<WebSocket | null>(null);
  const commandPending = useRef(false);
  const stop = useRef<(() => void) | null>(null);
  const copy = counterCopy[language];
  useEffect(() => () => stop.current?.(), []);

  function addActivity(message: string) {
    setActivity(previous => [...previous.slice(-4), message]);
  }

  function command(type: "confirm" | "cancel") {
    const connection = counterSocket.current;
    if (!proposal || commandPending.current || connection?.readyState !== WebSocket.OPEN) return;
    if (type === "confirm" && (!proposal.ready || playing)) return;
    commandPending.current = true;
    setBusy(true);
    setNotice("");
    try {
      connection.send(JSON.stringify({ type, proposal_id: proposal.proposal_id }));
    } catch {
      commandPending.current = false;
      setBusy(false);
      setNotice(copy.sendFailed);
    }
  }

  async function start() {
    if (stop.current) return;
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext) {
      setStatus(language === "en" ? "Microphone access requires a supported browser on HTTPS or localhost." : copy.microphoneError);
      return;
    }

    let context: AudioContext | undefined;
    let socket: WebSocket | undefined;
    let microphone: MediaStream | undefined;
    let worklet: AudioWorkletNode | undefined;
    let playback: LivePlayback | undefined;
    let meter: number | undefined;
    let captureStartedAt = 0;
    let lastFrameAt = 0;
    let lastVoiceAt = 0;
    let bargeOnset = 0;
    let responseFrom = 0;
    const clockProbes = new Map<number, number>();
    let clockEstimate: { offset: number; rtt: number } | undefined;
    let awaitingResponse = false;
    let transportEnd: string | undefined;
    let draftOutstanding = false;
    let activeLanguage: CounterLanguage = selectedLanguage === "auto" ? "en" : selectedLanguage;
    let sessionEvidence = emptyEvidence;
    let quietHint = false;
    const diagnostics = { ...emptyAudio };
    let stopped = false;
    const audioError = (message: string) => activeLanguage === "en" ? message : counterCopy[activeLanguage].audioError;
    const micError = (message: string) => activeLanguage === "en" ? message : counterCopy[activeLanguage].microphoneError;

    function addMetric(metric: Metric, send = false) {
      setMetrics(previous => [...previous.slice(-499), metric]);
      if (send && retail && socket?.readyState === WebSocket.OPEN) {
        try {
          socket.send(JSON.stringify({ type: "metric", ...metric }));
        } catch {
          // Local timing stays available if the optional trace sample cannot be sent.
        }
      }
    }

    function stopForInterruption(serverMs: number) {
      const receivedAt = performance.now();
      const hadAudio = playback?.pending;
      playback?.interrupt();
      const stoppedAt = performance.now();
      if (!retail || !hadAudio) return;
      addMetric({ name: "browser_event_to_stop",
        ms: stoppedAt - receivedAt }, true);
      if (clockEstimate) {
        const calibrated = eventToStopEstimate(stoppedAt, serverMs, clockEstimate.offset, clockEstimate.rtt);
        if (calibrated !== null) {
          addMetric({ name: "server_event_to_stop_estimate",
            ms: calibrated }, true);
        }
      }
      if (bargeOnset && stoppedAt - bargeOnset <= 3_000) {
        addMetric({ name: "browser_barge_in_estimate", ms: stoppedAt - bargeOnset }, true);
      }
      bargeOnset = 0;
    }

    function stopCapture() {
      window.clearInterval(meter);
      worklet?.port.close();
      worklet?.disconnect();
      worklet = undefined;
      microphone?.getTracks().forEach(track => track.stop());
      microphone = undefined;
    }

    function cleanup() {
      stopped = true;
      stop.current = null;
      counterSocket.current = null;
      playback?.interrupt();
      stopCapture();
      socket?.close();
      void context?.close().catch(() => undefined);
    }

    function finish(message: string) {
      if (stopped) return;
      cleanup();
      setActive(false);
      setSession("Disconnected");
      setProposal(null);
      setBusy(false);
      if (commandPending.current) setNotice(counterCopy[activeLanguage].uncertain);
      commandPending.current = false;
      const finalUsage = sessionEvidence.usage;
      if (finalUsage) {
        if (draftOutstanding) sessionEvidence = { ...sessionEvidence,
          outcomes: { ...sessionEvidence.outcomes, abandoned: (sessionEvidence.outcomes.abandoned ?? 0) + 1 } };
        if (awaitingResponse && !finalUsage.partial) {
          sessionEvidence = { ...sessionEvidence, usage: { ...finalUsage, partial: true } };
        }
        setCompletedSessions(previous => [...previous, sessionEvidence]);
        setEvidence(emptyEvidence);
      }
      setAudio({ ...diagnostics, microphone: false, rms: 0 });
      setStatus(message);
    }

    function drain(message: string) {
      if (stopped || transportEnd) return;
      transportEnd = message;
      counterSocket.current = null;
      stopCapture();
      playback?.endTurn();
      if (!playback?.pending) finish(message);
    }

    stop.current = () => finish("Session stopped.");
    setActive(true);
    setSession("Connecting");
    setAudio(emptyAudio);
    setReceipt(null);
    setProduct(null);
    setProposal(null);
    setActivity([]);
    setLanguage(activeLanguage);
    setTrace(null);
    setNotice("");
    setStatus("Connecting to Gemini Live…");

    try {
      // Keep the media graph at the browser's native rate. The worklet emits 16 kHz PCM.
      const output = context = new AudioContext();
      await output.resume();
      if (stopped) return;
      if (!output.audioWorklet) {
        finish(audioError("AudioWorklet is unavailable. Try a current browser on HTTPS or localhost."));
        return;
      }
      output.onstatechange = () => {
        if (!stopped && output.state !== "running") {
          finish(audioError("Browser audio was suspended. Keep this tab active and start live audio again."));
        }
      };
      playback = new LivePlayback(output, playingNow => {
        setPlaying(playingNow);
        if (stopped) return;
        if (!playingNow && transportEnd) finish(transportEnd);
        else setStatus(playingNow ? "Speaking. Talk over Gemini to interrupt." : "Listening…");
      }, audibleAt => {
        if (!responseFrom) return;
        const timestamp: AudioTimestamp = output.getOutputTimestamp?.() ?? {};
        const outputAt = timestamp.performanceTime && timestamp.contextTime !== undefined
          ? timestamp.performanceTime + (audibleAt - timestamp.contextTime) * 1000
          : performance.now() + (audibleAt - output.currentTime + output.baseLatency) * 1000;
        if (Number.isFinite(outputAt) && outputAt >= responseFrom) {
          addMetric({ name: "browser_response_estimate", ms: outputAt - responseFrom }, true);
        }
        responseFrom = 0;
      });

      const url = new URL(retail ? "/api/voice/counter" : "/api/voice/live", window.location.href);
      if (retail) url.searchParams.set("language", selectedLanguage);
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
      const connection = socket = new WebSocket(url);
      if (retail) counterSocket.current = connection;
      connection.binaryType = "arraybuffer";
      connection.onclose = () => drain(counterCopy[activeLanguage].connectionLost);
      connection.onerror = () => drain(counterCopy[activeLanguage].connectionLost);
      connection.onmessage = async ({ data }) => {
        if (stopped || transportEnd) return;
        if (typeof data === "string") {
          const event = JSON.parse(data);
          if (event.type === "error") {
            drain(event.message);
          } else if (event.type === "counter_language") {
            activeLanguage = event.language;
            setLanguage(activeLanguage);
          } else if (event.type === "counter_clock") {
            const sentAt = clockProbes.get(event.id);
            if (sentAt !== undefined) {
              const rtt = performance.now() - sentAt;
              if (!clockEstimate || rtt < clockEstimate.rtt) {
                clockEstimate = { offset: event.server_ms - sentAt - rtt / 2, rtt };
              }
              clockProbes.delete(event.id);
            }
          } else if (event.type === "counter_metric") {
            addMetric(event);
          } else if (event.type === "counter_usage") {
            sessionEvidence = { ...sessionEvidence, usage: event.usage };
            setEvidence(sessionEvidence);
          } else if (event.type === "counter_outcome") {
            sessionEvidence = { ...sessionEvidence, outcomes: event.counts };
            setEvidence(sessionEvidence);
          } else if (event.type === "counter_vad") {
            if (event.activity === "start") {
              responseFrom = 0;
              awaitingResponse = true;
            } else {
              const gap = performance.now() - lastVoiceAt;
              responseFrom = lastVoiceAt && gap < 1_500 ? lastVoiceAt : 0;
            }
          } else if (event.type === "counter_lookup") {
            setProduct(event.product);
            addActivity("Catalogue and stock checked");
          } else if (event.type === "counter_proposal") {
            draftOutstanding = true;
            setProposal({ ...event, ready: false });
            setNotice("");
            addActivity("Sale validated and prepared");
          } else if (event.type === "counter_review") {
            setProposal(current => current && current.proposal_id === event.proposal_id ? { ...current, ready: true } : current);
            addActivity(counterCopy[activeLanguage].ready);
          } else if (event.type === "counter_update" || event.type === "counter_error" || event.type === "counter_notice") {
            if (event.type === "counter_update") {
              draftOutstanding = false;
              setProposal(null);
            }
            commandPending.current = false;
            setBusy(false);
            const note = event.message ?? ({
              correcting: counterCopy[activeLanguage].correcting,
              replaced: counterCopy[activeLanguage].replaced,
              cancelled: counterCopy[activeLanguage].cancelled,
            } as Record<string, string>)[event.status];
            if (note) {
              setNotice(note);
              addActivity(note);
            }
          } else if (event.type === "counter_receipt") {
            if (!event.replayed) {
              draftOutstanding = false;
              setProposal(null);
              setProduct(null);
            }
            onTransaction();
            setReceipt({ ...event.receipt, sale: event.action, replayed: Boolean(event.replayed) });
            commandPending.current = false;
            setBusy(false);
            setNotice("");
            addActivity(event.replayed ? counterCopy[activeLanguage].replayed : counterCopy[activeLanguage].recorded);
          } else if (event.type === "interrupted") {
            stopForInterruption(event.server_ms);
            if (retail) {
              draftOutstanding = false;
              setProposal(null);
              bargeOnset = 0;
            }
            setStatus("Interrupted. Listening for your next request.");
          } else if (event.type === "turn_complete") {
            awaitingResponse = false;
            playback?.endTurn();
            if (!playback?.pending) setStatus("Listening. Address Gemini directly and pause after speaking.");
          } else if (event.type === "ready") {
            if (retail) {
              activeLanguage = event.language;
              setLanguage(activeLanguage);
              setTrace(event.trace);
              sessionEvidence = { usage: event.usage, outcomes: {} };
              setEvidence(sessionEvidence);
              for (let id = 0; id < 3; id++) {
                clockProbes.set(id, performance.now());
                connection.send(JSON.stringify({ type: "clock", id }));
              }
            }
            setSession("Connected");
            setStatus("Connected. Allow microphone access to speak.");
            try {
              const stream = await navigator.mediaDevices.getUserMedia({
                audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
              });
              if (stopped || transportEnd) {
                stream.getTracks().forEach(track => track.stop());
                return;
              }
              microphone = stream;
              const track = stream.getAudioTracks()[0];
              if (!track) {
                finish(micError("No microphone track was available. Check the selected input device."));
                return;
              }
              track.onended = () => finish(micError("Microphone disconnected. Select an input device and restart."));
              await output.audioWorklet.addModule(microphoneModule);
              if (stopped || transportEnd) return;
              worklet = new AudioWorkletNode(output, "live-microphone", {
                channelCount: 1,
                channelCountMode: "explicit",
              });
              worklet.onprocessorerror = () => finish(micError("Microphone audio processing stopped. Reload the page and retry."));
              worklet.port.onmessage = ({ data }) => {
                if (connection.readyState !== WebSocket.OPEN) return;
                const frame = microphoneFrame(data?.pcm);
                if (!frame) {
                  finish(micError("The microphone processor produced an invalid audio frame. Reload the page and restart live audio."));
                  return;
                }
                if (connection.bufferedAmount > 16000) {
                  finish(micError("Microphone streaming stalled. Start a new session to retry."));
                  return;
                }
                try {
                  connection.send(frame);
                } catch {
                  finish(audioError("Could not queue microphone audio for sending. Restart the live session."));
                  return;
                }
                lastFrameAt = performance.now();
                diagnostics.rms = data.rms;
                diagnostics.sent++;
                if (diagnostics.sent === 1) {
                  diagnostics.microphone = true;
                  setStatus("Listening. Address Gemini directly, then pause for a reply.");
                }
                if (data.rms >= 0.005) {
                  if (lastFrameAt - lastVoiceAt > 100) {
                    if (playback?.pending) bargeOnset = lastFrameAt - 20;
                  }
                  lastVoiceAt = lastFrameAt;
                  if (quietHint) {
                    quietHint = false;
                    setStatus("Listening. Pause after speaking for Gemini to reply.");
                  }
                }
              };
              output.createMediaStreamSource(stream).connect(worklet);
              // The worklet writes no audio to its output.
              worklet.connect(output.destination);
              captureStartedAt = performance.now();
              setStatus("Starting microphone audio…");
              meter = window.setInterval(() => {
                const now = performance.now();
                if (now - (lastFrameAt || captureStartedAt) > 4000) {
                  finish(micError("No microphone audio reached the browser. Check input permissions and the selected device, then restart."));
                  return;
                }
                if (!quietHint && !diagnostics.received && now - (lastVoiceAt || captureStartedAt) > 8000) {
                  quietHint = true;
                  setStatus("Listening, but the input level is low. Check the microphone mute and input volume.");
                }
                setAudio({ ...diagnostics });
              }, 250);
            } catch (error) {
              if (stopped || transportEnd) return;
              const name = error instanceof DOMException ? error.name : "";
              if (name === "NotAllowedError") {
                finish(micError("Microphone permission was denied. Allow it in the browser’s site settings and retry."));
              } else if (name === "NotFoundError" || name === "NotReadableError") {
                finish(micError("The microphone is missing or busy. Check the selected device and close other apps using it."));
              } else {
                finish(micError("Could not load or connect the microphone audio processor. Reload the page and retry."));
              }
            }
          }
          return;
        }

        if (!(data instanceof ArrayBuffer) || !data.byteLength || data.byteLength % 2) {
          finish(audioError("Gemini Live returned an invalid audio frame."));
          return;
        }
        diagnostics.received++;
        playback?.append(data);
      };
    } catch {
      finish(audioError("Could not initialize live audio."));
    }
  }

  const counter = (
    <section aria-labelledby="gemini-live-heading" className="rounded-3xl border border-line bg-paper p-4 sm:p-5">
      <h2 id="gemini-live-heading" className="text-xl font-bold">Gemini Live counter</h2>
      <label className="mt-2 flex items-center gap-2 text-sm">
        Mode
        <select className="min-h-11 rounded-lg border border-current/30 px-2" disabled={active}
          value={retail ? "counter" : "test"} onChange={event => setRetail(event.target.value === "counter")}>
          <option value="counter">Governed sales</option>
          <option value="test">Audio test</option>
        </select>
      </label>
      {retail && <label className="mt-2 flex items-center gap-2 text-sm">
        Language
        <select className="min-h-11 rounded-lg border border-current/30 px-2" disabled={active}
          value={selectedLanguage} onChange={event => {
            const selected = event.target.value as CounterLanguage | "auto";
            setSelectedLanguage(selected);
            setLanguage(selected === "auto" ? "en" : selected);
          }}>
          <option value="auto">Auto</option>
          <option value="en">English</option>
          <option value="hi">हिन्दी · Hindi</option>
          <option value="te">తెలుగు · Telugu</option>
        </select>
      </label>}
      <p className="mt-2 text-sm text-muted">
        {retail ? "Speak a sale, review the total, then tap Confirm sale to record it." : "Test native Gemini audio without shop access."}
      </p>
      <button
        type="button"
        className="mt-3 min-h-11 rounded-lg border border-current/30 px-4 font-semibold focus-visible:outline-2"
        onClick={() => {
          if (!active) {
            void start();
            return;
          }
          stop.current?.();
        }}
      >
        {active ? "Stop live audio" : "Start live audio"}
      </button>
      <p className="mt-2 text-sm" role="status">{status}</p>
      {retail && (
        <div className="mt-4 space-y-3" lang={language}>
          {product && <p className="text-sm">{copy.inStock} · {product.product_name} · {product.stock} {copy.units[product.unit]}</p>}
          {proposal && (
            <div className="rounded-lg border border-current/20 p-3">
              <h3 className="font-semibold">{proposal.action.product_name} · {proposal.action.quantity} {copy.units[proposal.action.unit]}</h3>
              <p className="text-sm">{money(proposal.action.unit_price_paise)} / {copy.units[proposal.action.unit]}</p>
              <p className="mt-1 text-lg font-semibold">{copy.total} {money(proposal.action.amount_paise)}</p>
              <p className="text-sm text-muted">{copy.expires} {new Date(proposal.expires_at).toLocaleTimeString(`${language}-IN`)}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" disabled={!proposal.ready || playing || busy}
                  className="min-h-11 rounded-lg bg-saffron px-4 font-semibold text-black disabled:opacity-50"
                  onClick={event => { if (event.isTrusted) command("confirm"); }}>{copy.confirm}</button>
                <button type="button" disabled={busy}
                  className="min-h-11 rounded-lg border border-current/30 px-4 disabled:opacity-50"
                  onClick={event => { if (event.isTrusted) command("cancel"); }}>{copy.cancel}</button>
              </div>
            </div>
          )}
          {notice && <p role="status" className="text-sm">{notice}</p>}
          {receipt && (
            <div className="rounded-lg border border-current/20 p-3 text-sm" role="status">
              <p className="font-semibold">{receipt.replayed ? copy.replayed : copy.recorded} · {money(receipt.amount_paise)}</p>
              <p>{receipt.sale.product_name} · {receipt.sale.quantity} {copy.units[receipt.sale.unit]}</p>
              <details className="mt-2">
                <summary>{copy.audit}</summary>
                <p className="break-all">Ledger entry {receipt.transaction_id}</p>
                <p className="break-all">Audit record {receipt.audit.id}</p>
                <p>{receipt.audit.actor} · Counter button · {new Date(receipt.audit.created_at).toLocaleString("en-IN")}</p>
              </details>
            </div>
          )}
          {activity.length > 0 && (
            <details className="text-sm">
              <summary>Agent activity</summary>
              <ol className="mt-1 list-inside list-disc">{activity.map((item, i) => <li key={i}>{item}</li>)}</ol>
            </details>
          )}
        </div>
      )}
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm md:grid-cols-5">
        <div><dt>Gemini session</dt><dd>{session}</dd></div>
        <div><dt>Microphone</dt><dd>{audio.microphone ? "Active" : "Inactive"}</dd></div>
        <div>
          <dt><label htmlFor="live-input-level">Audio input level</label></dt>
          <dd><meter id="live-input-level" min={0} max={1} value={Math.min(audio.rms * 5, 1)} /></dd>
        </div>
        <div><dt>Audio chunks sent</dt><dd>{audio.sent}</dd></div>
        <div><dt>Audio chunks received</dt><dd>{audio.received}</dd></div>
      </dl>
    </section>
  );

  return (
    <>
      {counter}
      {children}
      {retail && <LiveEvaluation metrics={metrics} current={evidence} finished={completedSessions} status={session} trace={trace} />}
    </>
  );
}
