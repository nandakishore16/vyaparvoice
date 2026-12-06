import { useEffect, useState } from "react";
import { fetchHealth, type HealthResponse } from "../api/health";

type PanelState =
  | { kind: "loading" }
  | { kind: "ready"; health: HealthResponse }
  | { kind: "unreachable" };

export function StatusPanel() {
  const [state, setState] = useState<PanelState>({ kind: "loading" });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState({ kind: "loading" });
    fetchHealth(controller.signal)
      .then((health) => {
        if (!controller.signal.aborted) {
          setState({ kind: "ready", health });
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        setState({ kind: "unreachable" });
      });
    return () => controller.abort();
  }, [reloadKey]);

  return (
    <section className="rounded-3xl border border-line bg-paper p-5" aria-labelledby="status-heading">
      <div className="flex items-center justify-between gap-3">
        <h2 id="status-heading" className="text-lg font-semibold">
          Shop link
        </h2>
        <button
          type="button"
          className="min-h-11 rounded-full border border-line px-4 text-sm font-semibold"
          onClick={() => setReloadKey((value) => value + 1)}
        >
          Refresh
        </button>
      </div>
      <div className="mt-4" aria-live="polite">
        {state.kind === "loading" ? <p className="text-muted">Checking the VyaparVoice API…</p> : null}
        {state.kind === "unreachable" ? (
          <p className="text-saffron">The API is unreachable. No shop data was changed.</p>
        ) : null}
        {state.kind === "ready" ? <HealthDetails health={state.health} /> : null}
      </div>
    </section>
  );
}

function HealthDetails({ health }: { health: HealthResponse }) {
  const rows = [
    ["Service", health.service],
    ["Environment", health.environment],
    ["Database", health.database],
    ["Sandbox", health.sandbox ? "keyless" : "credentials present"],
    ["Voice", health.voice_primary ? "primary" : "unavailable"],
    ["Execution", health.execution],
    ["Gemini", health.integrations.gemini.mode],
    ["Sarvam credentials", health.integrations.sarvam.mode],
    ["Langfuse", health.integrations.langfuse.mode],
  ] as const;

  return (
    <>
      <p className={health.status === "ok" ? "font-semibold text-teal" : "font-semibold text-saffron"}>
        {health.status === "ok" ? "API connected" : "API degraded"} · version {health.version}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="min-w-0 [overflow-wrap:anywhere]">
            <dt className="text-muted">{label}</dt>
            <dd className="font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

