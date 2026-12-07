import assert from "node:assert/strict";
import test from "node:test";
import { LivePlayback } from "../src/audio/livePlayback.ts";

function harness() {
  const scheduled = [];
  const states = [];
  const audio = {
    currentTime: 0,
    destination: {},
    createBuffer(channels, length, rate) {
      assert.equal(channels, 1);
      assert.equal(rate, 24000);
      const samples = new Float32Array(length);
      return { samples, duration: length / rate, getChannelData: () => samples };
    },
    createBufferSource() {
      return {
        connect() {}, disconnect() {},
        start(at) { this.startAt = at; scheduled.push(this); },
        stop() { this.stopped = true; },
      };
    },
  };
  const player = new LivePlayback(audio, value => states.push(value), () => {});
  return { audio, player, scheduled, states };
}

function frame(length, offset) {
  const bytes = new ArrayBuffer(length * 2);
  const pcm = new DataView(bytes);
  for (let i = 0; i < length; i++) pcm.setInt16(i * 2, ((offset + i) * 17) % 65536 - 32768, true);
  return bytes;
}

test("buffers irregular PCM chunks and schedules every sample in order with no gap", () => {
  const { audio, player, scheduled, states } = harness();
  const frames = [frame(1700, 0), frame(2400, 1700), frame(1577, 4100), frame(19, 5677)];
  for (const [index, time] of [0, 0.07, 0.14, 0.19].entries()) {
    audio.currentTime = time;
    player.append(frames[index]);
  }
  player.endTurn();
  assert.deepEqual(states, [true]);
  assert.equal(scheduled.length, frames.length);
  let expectedStart = 0.09;
  for (const [index, chunk] of scheduled.entries()) {
    assert.ok(Math.abs(chunk.startAt - expectedStart) < 1e-9);
    expectedStart += chunk.buffer.duration;
    const samples = new DataView(frames[index]);
    assert.deepEqual(chunk.buffer.samples, Float32Array.from(
      { length: samples.byteLength / 2 }, (_, i) => samples.getInt16(i * 2, true) / 32768,
    ));
    chunk.onended();
  }
  assert.deepEqual(states, [true, false]);
});

test("raises the rebuffer target after an underrun and flushes a short tail on turn end", () => {
  const { audio, player, scheduled } = harness();
  player.append(frame(2400, 0));
  assert.equal(scheduled.length, 1);
  scheduled[0].onended();
  audio.currentTime = 0.2;
  player.append(frame(2400, 2400));
  assert.equal(scheduled.length, 1);
  player.endTurn();
  assert.equal(scheduled.length, 2);
  assert.ok(scheduled[1].startAt > audio.currentTime);
});

test("explicit interruption stops scheduled sources and drops pending old-turn audio", () => {
  const { audio, player, scheduled } = harness();
  player.append(frame(2400, 0));
  player.interrupt();
  assert.equal(scheduled[0].stopped, true);
  assert.equal(player.pending, false);
  player.append(frame(200, 2400));
  assert.equal(player.pending, true);
  player.interrupt();
  assert.equal(player.pending, false);
  audio.currentTime = 0.15;
  player.append(frame(200, 2600));
  player.endTurn();
  assert.equal(scheduled.length, 2);
  assert.equal(scheduled[1].buffer.samples.length, 200);
});
