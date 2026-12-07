import { SandboxConsole } from "./components/SandboxConsole";
import { useState } from "react";
import { Mark } from "./components/Mark";
import { StatusPanel } from "./components/StatusPanel";
import { VoiceConsole } from "./components/VoiceConsole";
import { BusinessDashboard } from "./components/BusinessDashboard";
import { GeminiLiveConsole } from "./components/GeminiLiveConsole";

export default function App() {
  const [refreshKey, setRefreshKey] = useState(0);
  const reviewerMode = import.meta.env.VITE_REVIEWER_MODE === "true";

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-5xl flex-col gap-6 px-4 py-6 sm:px-6">
      <header className="flex items-center gap-3">
        <Mark />
        <div>
          <p className="text-xs font-semibold tracking-[0.18em] text-saffron">
            KIRANA VOICE
          </p>
          <p className="text-3xl font-bold leading-tight">
            VyaparVoice
          </p>
          <p className="text-sm text-muted">
            Your voice. Your shop. Your control.
          </p>
        </div>
      </header>

      <p className="text-lg leading-snug">
        {reviewerMode
          ? "Check stock and prepare a sale at the kirana counter. Your practice shop changes only after you confirm."
          : "A voice-first AI business assistant for Indian shopkeepers. Record sales, expenses and stock purchases. Your books move only after you confirm."}
      </p>

      <GeminiLiveConsole onTransaction={() => setRefreshKey(v => v + 1)}>
        {!reviewerMode && (
          <>
            <VoiceConsole onTransaction={() => setRefreshKey(v => v + 1)} />
            <SandboxConsole onTransaction={() => setRefreshKey(v => v + 1)} />
          </>
        )}
        <BusinessDashboard refreshKey={refreshKey} />
      </GeminiLiveConsole>

      <StatusPanel />

      <footer className="pb-2 text-center text-sm text-muted">
        AgenticForge AI &middot; Build with Google Gemini
      </footer>
    </main>
  );
}

