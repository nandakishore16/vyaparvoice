import assert from "node:assert/strict";
import test from "node:test";
import { eventToStopEstimate, summarizeTiming } from "../src/audio/liveTiming.ts";

test("calibrates the server event across clocks and rejects unreliable probes", () => {
  assert.equal(eventToStopEstimate(100, 5000, 4908, 14), 8);
  assert.equal(eventToStopEstimate(100, 5000, 4898, 14), 0);
  assert.equal(eventToStopEstimate(100, 5000, 4880, 14), null);
  assert.equal(eventToStopEstimate(100, 5000, 4908, 100), null);
  assert.equal(eventToStopEstimate(100, NaN, 4908, 14), null);
});

test("reports median and nearest-rank p95 only at their sample thresholds", () => {
  assert.equal(summarizeTiming([]), null);
  assert.equal(summarizeTiming([50]).median, null);
  assert.deepEqual(summarizeTiming([4, 5, 3, 2, 1]), { count: 5, latest: 1, median: 3, p95: null });
  const twenty = Array.from({ length: 20 }, (_, index) => 20 - index);
  assert.deepEqual(summarizeTiming(twenty), { count: 20, latest: 1, median: 10.5, p95: 19 });
});
