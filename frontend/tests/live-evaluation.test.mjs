import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

let server;
let LiveEvaluation;

before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL("..", import.meta.url)),
    server: { middlewareMode: true, ws: false },
    appType: "custom",
  });
  ({ LiveEvaluation } = await server.ssrLoadModule("/src/components/LiveEvaluation.tsx"));
});
after(() => server?.close());

const empty = { usage: null, outcomes: {} };
function render(props = {}) {
  return renderToStaticMarkup(createElement(LiveEvaluation, {
    metrics: [], current: empty, finished: [], status: "Disconnected", trace: null, ...props,
  }));
}

test("technical disclosures start closed and missing samples differ from zero", () => {
  const html = render({ metrics: [{ name: "browser_event_to_stop", ms: 0 }] });
  assert.equal((html.match(/<details\b/g) ?? []).length, 6);
  assert.doesNotMatch(html, /<details[^>]*\bopen(?:=|\s|>)/);
  assert.match(html, /0\.0 ms/);
  assert.match(html, /Awaiting samples \(n=0\)/);
  assert.match(html, /Not measured/);
  assert.match(html, /physical microphone-to-speaker/);
  assert.match(html, /₹150.*₹833/);
});

test("formats session evidence while preserving the priced-sales cohort", () => {
  const usage = {
    model: "demo-model",
    tokens: { input_audio: 1_234_567 },
    cached_tokens: 0, unclassified_tokens: 0, reports: 1, turns: 1,
    estimated_usd: 0.002345, partial: false, infrastructure_usd_month: "123456789012.34",
    pricing: { source: "https://example.com/pricing", checked: "2026-12-06", usd_per_million: { input_audio: "3" } },
  };
  const html = render({
    current: { usage, outcomes: { executed: 1, quantity_corrected: 2 } },
    finished: [{ usage: { ...usage, estimated_usd: 0.00123 }, outcomes: { cancelled: 1 } }],
    metrics: [{ name: "tool", ms: 7 }, { name: "transaction", ms: 1234.5 }],
    trace: { id: "example-trace", url: "https://example.com/trace" },
  });
  assert.match(html, /\$0\.003575/);
  assert.match(html, /\$35\.75/);
  assert.match(html, /\$123,456,789,012\.34/);
  assert.match(html, /12,34,567/);
  assert.match(html, /1,234\.5 ms/);
  assert.match(html, />other<.*7\.0 ms latest · n=1/);
  assert.match(html, /2\/2 sessions priced/);
  assert.match(html, /Corrections<\/dt><dd[^>]*>2<\/dd>/);
  assert.match(html, /example-trace/);
});
