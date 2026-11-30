import { Mark } from "./components/Mark";
import { StatusPanel } from "./components/StatusPanel";
import { VoiceConsole } from "./components/VoiceConsole";

export default function App() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-lg flex-col gap-8 px-5 py-6">
      <header className="flex items-center gap-3">
        <Mark />
        <div>
          <p className="text-xs font-semibold tracking-[0.18em] text-saffron">KIRANA · VOICE</p>
          <p className="text-2xl font-bold leading-tight">VyaparVoice</p>
          <p lang="hi" className="text-base text-muted">
            बोलिए, दुकान संभले
          </p>
        </div>
      </header>

      <p className="text-lg leading-snug">
        A voice assistant for the kirana counter. Speak stock, credit, and sales. The books move only after you confirm.
      </p>

      <VoiceConsole />

      <section className="rounded-3xl bg-teal px-5 py-4 text-paper">
        <h2 className="text-base font-semibold">Today’s counter</h2>
        <p className="mt-1 text-sm leading-relaxed text-paper/90">
          No shop session yet. VyaparVoice will not invent sales, dues, or stock.
        </p>
      </section>

      <StatusPanel />

      <footer className="pb-2 text-center text-sm text-muted">
        Scaler × Wispr Flow · Build for Bharat
      </footer>
    </main>
  );
}
