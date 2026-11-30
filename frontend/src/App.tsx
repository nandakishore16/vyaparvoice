import { SandboxConsole } from "./components/SandboxConsole";
import { useState } from "react";
import { Mark } from "./components/Mark";
import { StatusPanel } from "./components/StatusPanel";
import { VoiceConsole } from "./components/VoiceConsole";
import { BusinessDashboard } from "./components/BusinessDashboard";

export default function App() {
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-lg flex-col gap-7 px-5 py-6">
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
        A voice-first AI business assistant for Indian
        shopkeepers. Record sales, expenses and stock
        purchases. Your books move only after you confirm.
      </p>

      <VoiceConsole
        onTransaction={() => setRefreshKey(v => v + 1)}
      />

      <SandboxConsole onTransaction={() => setRefreshKey(v => v + 1)} />

      <BusinessDashboard refreshKey={refreshKey} />

      <StatusPanel />

      <footer className="pb-2 text-center text-sm text-muted">
        Scaler &times; Wispr Flow &middot; Build for Bharat
      </footer>
    </main>
  );
}

