import { useRef, useState } from "react";
import {
  interpret,
  confirm,
  cancel,
  money,
  type BusinessResult,
} from "../api/business";
import {
  createRecognition,
  speak,
  type Recognition,
} from "../api/speech";

const STEPS = [
  "Speak",
  "Understand",
  "Validate",
  "Clarify",
  "Confirm",
  "Execute",
  "Inform",
];

export function VoiceConsole({
  onTransaction,
}: {
  onTransaction: () => void;
}) {
  const [language, setLanguage] = useState("en-IN");
  const [transcript, setTranscript] = useState("");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BusinessResult | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [stage, setStage] = useState("Speak");
  const [uncertain, setUncertain] = useState(false);

  const recognitionRef = useRef<Recognition | null>(null);
  const idempotencyRef = useRef("");

  const pending =
    result?.status === "awaiting_confirmation" &&
    !result.executed;

  function startListening() {
    if (listening) {
      recognitionRef.current?.stop();
      return;
    }

    setError("");

    const recognition = createRecognition(language);

    if (!recognition) {
      setError(
        "Speech recognition is unavailable. Please type your instruction."
      );
      return;
    }

    window.speechSynthesis?.cancel();

    recognition.onresult = event => {
      setTranscript(event.results[0][0].transcript);
      setListening(false);
    };

    recognition.onerror = event => {
      setError(`Microphone: ${event.error}. You can type instead.`);
      setListening(false);
    };

    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;

    try {
      recognition.start();
      setListening(true);
      setStage("Speak");
    } catch {
      setError("Unable to start the microphone.");
    }
  }

  async function understand() {
    if (!transcript.trim() || busy || pending) return;

    setBusy(true);
    setError("");
    setResult(null);
    setMessage("");
    setStage("Understand");
    setUncertain(false);

    try {
      const response = await interpret(transcript.trim());

      setResult(response);
      setMessage(response.message || response.status);

      if (response.status === "awaiting_confirmation") {
        setStage("Confirm");
        idempotencyRef.current = crypto.randomUUID();
      } else {
        setStage("Clarify");
      }

      if (response.message) {
        speak(response.message, "en-IN");
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Interpretation failed."
      );
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    if (!result?.confirmation_token || busy) return;

    setBusy(true);
    setError("");
    setStage("Execute");

    try {
      const response = await confirm(
        result.confirmation_token,
        idempotencyRef.current
      );

      if (!response.executed) {
        setMessage(response.message || response.status);
        setStage("Confirm");
        return;
      }

      setResult(response);
      setUncertain(false);
      setStage("Inform");

      const receipt =
        `Transaction recorded successfully. ${
          response.amount_paise !== undefined
            ? money(response.amount_paise)
            : ""
        }`;

      setMessage(receipt);

      speak("Transaction recorded successfully.", "en-IN");

      setTranscript("");
      onTransaction();
    } catch (err) {
      setUncertain(true);
      setError(
        `${err instanceof Error ? err.message : "Confirmation failed."}
         Transaction status is uncertain. Retry using the same confirmation.`
      );
      setStage("Confirm");
    } finally {
      setBusy(false);
    }
  }

  async function reject() {
    if (!result?.confirmation_token || busy || uncertain) return;

    setBusy(true);
    setError("");

    try {
      const response = await cancel(result.confirmation_token);

      setResult(response);
      setMessage(response.message || response.status);
      setStage("Speak");
      setTranscript("");
      onTransaction();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Cancellation failed."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="flex flex-col items-center gap-4">
      <div className="w-full">
        <label className="text-sm font-semibold">
          Speaking language
        </label>
        <select
          value={language}
          disabled={busy || listening || pending}
          onChange={e => setLanguage(e.target.value)}
          className="mt-1 w-full rounded-xl border border-line bg-paper p-3"
        >
          <option value="en-IN">English</option>
          <option value="hi-IN">Hindi</option>
          <option value="te-IN">Telugu</option>
          <option value="ta-IN">Tamil</option>
        </select>
      </div>

      <button
        type="button"
        disabled={busy || pending}
        onClick={startListening}
        className={`grid h-36 w-36 place-items-center rounded-full
          text-paper shadow-lg disabled:opacity-50 ${
          listening ? "bg-red-600 animate-pulse" : "bg-teal"
        }`}
      >
        <span className="flex flex-col items-center gap-2">
          <svg viewBox="0 0 24 24" className="h-9 w-9" aria-hidden="true">
            <path fill="currentColor"
              d="M12 14a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3Zm5-3a1 1 0 1 0-2 0 3 3 0 0 1-6 0 1 1 0 1 0-2 0 5 5 0 0 0 4 4.9V19H9a1 1 0 1 0 0 2h6a1 1 0 1 0 0-2h-2v-3.1A5 5 0 0 0 17 11Z"
            />
          </svg>
          <span className="font-semibold">
            {listening ? "Stop listening" : "Tap to speak"}
          </span>
        </span>
      </button>

      <p className="text-center text-sm text-muted">
        Browser voice recognition active when supported.
        Nothing is saved until you confirm.
      </p>

      <div className="w-full">
        <label className="text-sm font-semibold">
          Your instruction
        </label>
        <textarea
          value={transcript}
          disabled={busy || pending || listening}
          onChange={e => setTranscript(e.target.value)}
          placeholder="Example: I sold 2 kg of rice"
          maxLength={2000}
          rows={3}
          className="mt-1 w-full rounded-xl border border-line bg-paper p-3"
        />
      </div>

      <button
        disabled={busy || listening || pending || !transcript.trim()}
        onClick={understand}
        className="w-full rounded-xl bg-teal p-3 font-semibold text-paper disabled:opacity-50"
      >
        {busy ? "Processing..." : "Understand instruction"}
      </button>

      <ol className="flex flex-wrap justify-center gap-2">
        {STEPS.map((step, index) => (
          <li
            key={step}
            className={`rounded-full border px-3 py-1 text-xs ${
              stage === step
                ? "border-teal bg-teal text-paper"
                : "border-line bg-paper text-muted"
            }`}
          >
            {index + 1}. {step}
          </li>
        ))}
      </ol>

      {error && (
        <p role="alert" className="w-full rounded-xl bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      {message && (
        <div
          aria-live="polite"
          className="w-full rounded-2xl border border-line bg-paper p-4"
        >
          <p className="font-semibold">
            {pending
              ? "Confirm transaction"
              : result?.executed
                ? "Transaction receipt"
                : "Assistant response"}
          </p>

          <p className="mt-2">{message}</p>

          {pending && !result?.confirmation_token && (
            <p className="mt-2 text-red-700">
              Confirmation token missing. Transaction cannot execute.
            </p>
          )}

          {pending && (
            <div className="mt-4 flex gap-3">
              <button
                disabled={busy || !result?.confirmation_token}
                onClick={approve}
                className="flex-1 rounded-xl bg-teal p-3 font-semibold text-paper disabled:opacity-50"
              >
                {uncertain ? "Retry confirmation" : "Confirm"}
              </button>

              <button
                disabled={busy || uncertain || !result?.confirmation_token}
                onClick={reject}
                className="flex-1 rounded-xl border border-line p-3 font-semibold disabled:opacity-50"
              >
                Cancel
              </button>
            </div>
          )}

          {result?.executed && result.transaction_id && (
            <p className="mt-2 break-all text-xs text-muted">
              Receipt: {result.transaction_id}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
