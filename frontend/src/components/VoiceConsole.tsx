import { useState } from "react";

const STEPS = [
  "Speak",
  "Understand",
  "Validate",
  "Clarify",
  "Confirm",
  "Execute",
  "Inform",
] as const;

export function VoiceConsole() {
  const [selected, setSelected] = useState(false);

  return (
    <section className="flex flex-col items-center" aria-labelledby="voice-heading">
      <h1 id="voice-heading" className="sr-only">
        Voice command
      </h1>
      <button
        type="button"
        className="grid h-36 w-36 place-items-center rounded-full bg-teal text-paper shadow-[0_18px_40px_rgba(14,107,102,0.28)] active:bg-teal-dark"
        aria-pressed={selected}
        aria-describedby="voice-note"
        onClick={() => setSelected(true)}
      >
        <span className="flex flex-col items-center gap-1">
          <MicIcon />
          <span className="text-sm font-semibold tracking-wide">Speak</span>
        </span>
      </button>
      <p id="voice-note" className="mt-5 max-w-sm text-center text-base leading-relaxed text-muted" role="status">
        {selected
          ? "Voice control is selected. Audio is not captured in this sandbox, and no ledger entry was created."
          : "Voice is how this shop runs. Tap Speak when you are ready. Nothing is saved until you confirm it."}
      </p>
      <ol className="mt-6 flex w-full flex-wrap justify-center gap-2" aria-label="Business workflow">
        {STEPS.map((step, index) => (
          <li
            key={step}
            className="rounded-full border border-line bg-paper px-3 py-1 text-sm text-ink"
          >
            <span className="mr-1 font-semibold text-saffron">{index + 1}</span>
            {step}
          </li>
        ))}
      </ol>
    </section>
  );
}

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-8 w-8" aria-hidden="true">
      <path
        fill="currentColor"
        d="M12 14a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3Zm5-3a1 1 0 1 0-2 0 3 3 0 0 1-6 0 1 1 0 1 0-2 0 5 5 0 0 0 4 4.9V19H9a1 1 0 1 0 0 2h6a1 1 0 1 0 0-2h-2v-3.1A5 5 0 0 0 17 11Z"
      />
    </svg>
  );
}
