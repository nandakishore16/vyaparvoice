import type { ReactNode } from "react";
import { summarizeTiming } from "../audio/liveTiming";

export type Metric = {
  name: string;
  ms: number;
  operation?: string;
};

export type LiveUsage = {
  model: string;
  tokens: Record<string, number>;
  unclassified_tokens: number;
  cached_tokens: number;
  reports: number;
  turns: number;
  estimated_usd: number | null;
  partial: boolean;
  pricing: { source: string; checked: string; usd_per_million: Record<string, string> };
  infrastructure_usd_month: string | number | null;
};

export type SessionEvidence = {
  usage: LiveUsage | null;
  outcomes: Record<string, number>;
};

export type TraceReference = { id: string; url?: string };

const volumes = [100, 1_000, 10_000];
const metricLabels = {
  browser_response_estimate: "Speech end to estimated audible response",
  browser_barge_in_estimate: "Estimated speech onset to playback stop",
  server_event_to_stop_estimate: "Server interruption event to playback stop (estimated)",
  browser_event_to_stop: "Server interruption received by browser to stop call",
  server_vad_to_stop_estimate: "Server speech-start event to playback stop (estimated)",
  browser_vad_to_stop: "Server speech-start received by browser to stop call",
  server_response: "Provider speech-end signal to first audio forwarded",
  transaction: "Spoken workflow start to committed receipt",
};
const outcomeLabels: Record<string, string> = {
  quantity_corrected: "Corrections",
  executed: "Transactions executed",
  cancelled: "Cancellations",
  duplicate_prevented: "Duplicates prevented",
  clarification_required: "Clarifications",
  rejected: "Rejected",
  error: "Errors",
  stale_confirmation: "Stale confirmations",
  abandoned: "Abandoned",
};
const usd = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 6,
});
const number = new Intl.NumberFormat("en-IN");
const milliseconds = new Intl.NumberFormat("en-IN", {
  minimumFractionDigits: 1, maximumFractionDigits: 1,
});
const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
});
const wrapValue = "tabular-nums [overflow-wrap:anywhere]";

function timing(summary: ReturnType<typeof summarizeTiming>) {
  if (!summary) return "Awaiting samples (n=0)";
  const { latest, count, median, p95 } = summary;
  return [
    `${milliseconds.format(latest)} ms latest`,
    median == null ? null : `${milliseconds.format(median)} ms median`,
    p95 == null ? null : `${milliseconds.format(p95)} ms p95`,
    `n=${number.format(count)}`,
  ].filter(Boolean).join(" · ");
}

function Detail({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="rounded-lg border border-line bg-paper">
      <summary className="min-h-11 cursor-pointer rounded-lg px-3 py-3 text-sm font-semibold text-teal-dark">
        {title}
      </summary>
      <div className="space-y-3 border-t border-line px-3 py-3 text-sm sm:px-4">
        {children}
      </div>
    </details>
  );
}

function EvidenceRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 border-l border-line pl-3 [overflow-wrap:anywhere]">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`mt-0.5 font-semibold ${wrapValue}`}>{children}</dd>
    </div>
  );
}

export function LiveEvaluation({ metrics, current, finished, status, trace }: {
  metrics: Metric[];
  current: SessionEvidence;
  finished: SessionEvidence[];
  status: string;
  trace: TraceReference | null;
}) {
  const sessions = [...finished, ...(current.usage ? [current] : [])];
  const outcomes: Record<string, number> = {};
  for (const session of sessions) {
    for (const [key, count] of Object.entries(session.outcomes)) outcomes[key] = (outcomes[key] ?? 0) + count;
  }
  const usage = current.usage ?? finished.at(-1)?.usage;
  const priced = sessions.filter(item => item.usage?.estimated_usd != null);
  const successes = priced.reduce((total, item) => total + (item.outcomes.executed ?? 0), 0);
  const totalEstimate = priced.reduce((total, item) => total + (item.usage?.estimated_usd ?? 0), 0);
  const estimate = successes ? totalEstimate / successes : null;
  const partial = priced.length !== sessions.length || priced.some(item => item.usage?.partial);
  const tools = [...new Set(metrics.filter(metric => metric.name === "tool").map(metric => metric.operation ?? "other"))];
  const latency = (name: string, operation?: string) => summarizeTiming(metrics
    .filter(metric => metric.name === name && (!operation || (metric.operation ?? "other") === operation))
    .map(metric => metric.ms));
  const latest = (name: string) => {
    const summary = latency(name);
    return summary ? `${milliseconds.format(summary.latest)} ms` : null;
  };
  const kpis = [
    ["Interruption event latency", latest("browser_event_to_stop"), "Browser event receipt to playback stop call"],
    ["Response latency", latest("server_response"), "Provider speech-end signal to first audio forwarded"],
    ["End-to-end workflow", latest("transaction"), "Spoken workflow start to committed receipt"],
    ["Inference cost per successful sale", estimate == null ? null : usd.format(estimate), "USD · estimate across priced sessions"],
  ];
  const outcomeKeys = [...new Set([...Object.keys(outcomeLabels), ...Object.keys(outcomes)])];

  return (
    <section className="min-w-0 rounded-3xl border border-line bg-paper p-4 sm:p-5" aria-labelledby="live-evaluation">
      <h2 id="live-evaluation" className="text-lg font-semibold">Evaluation and unit economics</h2>
      <p className="mt-1 text-sm text-muted">This browser tab · Session {status.toLowerCase()}</p>
      <dl className="mt-4 grid auto-rows-fr grid-cols-2 gap-2 lg:grid-cols-4">
        {kpis.map(([label, value, caption]) => (
          <div key={label} className="flex min-w-0 flex-col rounded-xl border border-line bg-cream/50 p-3">
            <dt className="text-sm font-semibold text-teal-dark">{label}</dt>
            <dd className={`mt-1.5 text-lg font-bold sm:text-xl ${wrapValue}`}>
              {value ?? <span className="text-sm font-semibold text-muted">Not measured</span>}
            </dd>
            <dd className="mt-auto pt-1 text-xs text-muted">{caption}</dd>
          </div>
        ))}
      </dl>

      <h3 className="mt-5 text-sm font-semibold">Governance outcomes</h3>
      {sessions.length ? (
        <dl className="mt-2 grid grid-cols-3 gap-x-3 gap-y-2 sm:grid-cols-5">
          {outcomeKeys.map(key => (
            <EvidenceRow label={outcomeLabels[key] ?? key.replaceAll("_", " ")} key={key}>
              {number.format(outcomes[key] ?? 0)}
            </EvidenceRow>
          ))}
        </dl>
      ) : <p className="mt-1 text-sm text-muted">No session outcomes reported yet.</p>}

      <div className="mt-5 grid gap-2">
        <Detail title="Detailed latency measurements">
          <dl className="grid gap-3 sm:grid-cols-2">
            {Object.entries(metricLabels).map(([key, label]) => (
              <EvidenceRow key={key} label={label}>{timing(latency(key))}</EvidenceRow>
            ))}
          </dl>
          <p className="text-xs text-muted">The cards show the latest samples. Browser speech timing uses microphone levels to estimate onset and end. Playback-stop timings measure browser calls and do not measure physical microphone-to-speaker latency. Median starts at 5 samples and p95 at 20.</p>
        </Detail>
        <Detail title="Tool execution metrics">
          {tools.length > 0 ? (
            <dl className="grid gap-3 sm:grid-cols-2">
              {tools.map(tool => (
                <EvidenceRow key={tool} label={tool.replaceAll("_", " ")}>{timing(latency("tool", tool))}</EvidenceRow>
              ))}
            </dl>
          ) : <p className="text-muted">Awaiting tool timing samples.</p>}
        </Detail>
        <Detail title="Gemini token usage">
          {usage && <p className="text-muted [overflow-wrap:anywhere]">{usage.model}</p>}
          {usage?.reports ? (
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {Object.entries(usage.tokens).map(([key, count]) => (
                <EvidenceRow key={key} label={`${key.replaceAll("_", " ")} tokens`}>{number.format(count)}</EvidenceRow>
              ))}
              <EvidenceRow label="Unclassified tokens">{number.format(usage.unclassified_tokens)}</EvidenceRow>
              <EvidenceRow label="Cached tokens">{number.format(usage.cached_tokens)}</EvidenceRow>
              <EvidenceRow label="Usage reports">{number.format(usage.reports)}</EvidenceRow>
              <EvidenceRow label="Turns">{number.format(usage.turns)}</EvidenceRow>
              <EvidenceRow label="Latest session estimate">{usage.estimated_usd == null ? "Unavailable" : usd.format(usage.estimated_usd)}</EvidenceRow>
            </dl>
          ) : <p className="text-muted">Awaiting provider usage metadata.</p>}
        </Detail>
        <Detail title="Monthly cost projections">
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {volumes.map(volume => (
              <EvidenceRow key={volume} label={`${number.format(volume)} sales`}>
                {estimate == null ? "Unavailable" : usd.format(volume * estimate)}
              </EvidenceRow>
            ))}
          </dl>
          <p className="text-xs text-muted">
            Monthly inference is projected by multiplying the cost per successful sale by the sales volume.
            The estimate divides total priced inference by successful sales in those sessions. It includes inference from unsuccessful and cancelled priced sessions.
            {" "}{number.format(priced.length)}/{number.format(sessions.length)} sessions priced.
            {" "}{number.format(successes)} successful sales in priced sessions.
            {partial && " Coverage is incomplete."}
            {estimate == null && " Awaiting priced sales."}
          </p>
          <dl>
            <EvidenceRow label="Monthly infrastructure projection (separate from inference)">
              {usage?.infrastructure_usd_month != null
                ? usd.format(Number(usage.infrastructure_usd_month)) : "No estimate configured"}
            </EvidenceRow>
          </dl>
          {usage && (
            <>
              <a className="text-sm font-semibold text-teal-dark underline" href={usage.pricing.source} target="_blank" rel="noreferrer">
                Google Cloud rates · checked {usage.pricing.checked}
              </a>
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {Object.entries(usage.pricing.usd_per_million).map(([key, price]) => (
                  <EvidenceRow key={key} label={`${key.replaceAll("_", " ")} · per million tokens`}>
                    {usd.format(Number(price))}
                  </EvidenceRow>
                ))}
              </dl>
            </>
          )}
        </Detail>
        <Detail title="Illustrative workflow savings">
          <p>Assuming 45 seconds for manual entry and 25 seconds for voice, {number.format(1_000)} sales save {number.format(5.56)} hours. At {rupees.format(150)} per hour, that represents {rupees.format(833)} in staff time before inference and infrastructure. These assumptions are independent of the measured timings.</p>
        </Detail>
        <Detail title="Governance and audit evidence">
          <p>Only a confirmed, valid proposal can write to the ledger. Committed receipts show the ledger and audit IDs.</p>
          {trace && <p className="[overflow-wrap:anywhere]">Langfuse {trace.url?.startsWith("https://")
            ? <a className="text-teal-dark underline" href={trace.url} target="_blank" rel="noreferrer">{trace.id}</a> : trace.id}</p>}
        </Detail>
      </div>
    </section>
  );
}
