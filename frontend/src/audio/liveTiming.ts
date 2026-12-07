export function eventToStopEstimate(stoppedAt: number, serverAt: number, offset: number, rtt: number) {
  if (rtt >= 100 || !Number.isFinite(serverAt)) return null;
  const elapsed = stoppedAt + offset - serverAt;
  return elapsed >= -rtt / 2 && elapsed < 3_000 ? Math.max(0, elapsed) : null;
}

export function summarizeTiming(samples: number[]) {
  const count = samples.length;
  if (!count) return null;
  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(count / 2);
  return {
    count,
    latest: samples[count - 1],
    median: count < 5 ? null : count % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2,
    p95: count < 20 ? null : sorted[Math.ceil(count * .95) - 1],
  };
}
