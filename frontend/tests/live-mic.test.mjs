import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { microphoneFrame } from "../src/api/liveAudio.ts";

const moduleSource = readFileSync(new URL("../src/audio/live-mic.js", import.meta.url), "utf8");

test("a legacy worklet packet cannot become a WebSocket text message", () => {
  const legacyPacket = new ArrayBuffer(640);
  // The old worklet posted the ArrayBuffer directly. The new component expects an envelope.
  assert.equal(legacyPacket.pcm, undefined);
  assert.equal(microphoneFrame(legacyPacket.pcm), null);
  for (const bad of [new ArrayBuffer(0), new ArrayBuffer(639), new ArrayBuffer(642), "undefined", "{}"]) {
    assert.equal(microphoneFrame(bad), null);
  }
});

test("the WebSocket frame is a binary snapshot of exactly 640 PCM bytes", async () => {
  const pcm = new Uint8Array(640);
  pcm[0] = 0x34;
  pcm[1] = 0x12;
  const frame = microphoneFrame(pcm.buffer);
  pcm.fill(0);
  assert.ok(frame instanceof Blob);
  assert.equal(frame.size, 640);
  assert.equal(new DataView(await frame.arrayBuffer()).getInt16(0, true), 0x1234);
});

for (const sampleRate of [16000, 44100, 48000]) {
  test(`converts ${sampleRate} Hz capture across render blocks to 16 kHz PCM16`, () => {
    let Worklet;
    const frames = [];
    runInNewContext(moduleSource, {
      sampleRate,
      AudioWorkletProcessor: class {
        port = { postMessage: (frame) => frames.push(frame) };
      },
      registerProcessor: (_name, processor) => { Worklet = processor; },
    });

    const microphone = new Worklet();
    for (let offset = 0; offset < sampleRate; offset += 128) {
      const samples = new Float32Array(Math.min(128, sampleRate - offset));
      for (let index = 0; index < samples.length; index++) {
        samples[index] = offset + index < sampleRate / 2 ? -0.5 : 0.25;
      }
      microphone.process([[samples]]);
    }

    assert.equal(frames.length, 50);
    for (const [index, { pcm, rms }] of frames.entries()) {
      assert.equal(pcm.byteLength, 640);
      const view = new DataView(pcm);
      assert.equal(view.getInt16(0, true), index < 25 ? -16384 : 8192);
      assert.equal(view.getInt16(638, true), index < 25 ? -16384 : 8192);
      assert.ok(Math.abs(rms - (index < 25 ? 0.5 : 0.25)) < 1e-6);
    }
  });
}
