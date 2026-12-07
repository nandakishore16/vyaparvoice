"""Run bounded counter evaluations against an ADC-enabled local service.

WAV fixtures are synthesized locally on Windows or supplied via --fixtures.
The default run only prepares, corrects and cancels drafts.
"""

import argparse
import asyncio
import audioop
import base64
import json
import math
from pathlib import Path
import random
import statistics
import subprocess
import time
from urllib.request import urlopen
import wave

from websockets.asyncio.client import connect

FRAME = 640
PHRASES = {
    "sale": "Sell five kilograms of rice.",
    "correction": "Correction. Make that three kilograms of rice.",
    "missing": "I want to sell rice. I have not decided the quantity yet.",
    "stock": "Prepare a sale of ten thousand kilograms of rice. Please validate the quantity against stock.",
    "noise": "Sell two kilograms of rice.",
    "babble": "Can you scan this please? I will take the bag. Thank you. Is this counter open?",
    "repeat": "Confirm the same sale again. Show the original receipt.",
}


def fixtures(path):
    if path:
        clips = {}
        for name in PHRASES:
            with wave.open(str(path / f"{name}.wav"), "rb") as source:
                if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, 16000):
                    raise ValueError(f"{name}.wav must be 16 kHz mono PCM16")
                clips[name] = source.readframes(source.getnframes())
    else:
        phrases = ",".join(f"'{phrase}'" for phrase in PHRASES.values())
        script = f"""
        $ErrorActionPreference='Stop'
        Add-Type -AssemblyName System.Speech
        $voice = [System.Speech.Synthesis.SpeechSynthesizer]::new()
        $format = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(16000, 'Sixteen', 'Mono')
        foreach ($phrase in {phrases}) {{
            $stream = [IO.MemoryStream]::new()
            $voice.SetOutputToAudioStream($stream, $format)
            $voice.Speak($phrase)
            [Convert]::ToBase64String($stream.ToArray())
        }}
        """
        lines = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=20,
        ).splitlines()
        clips = dict(zip(PHRASES, (base64.b64decode(line) for line in lines), strict=True))
    trimmed = {}
    for name, pcm in clips.items():
        voiced = [offset for offset in range(0, len(pcm), FRAME) if audioop.rms(pcm[offset:offset + FRAME], 2) > 180]
        if not voiced:
            raise ValueError(f"No usable speech in {name}")
        trimmed[name] = pcm[voiced[0]:voiced[-1] + FRAME]
    return trimmed


def mix_checkout_noise(speech, babble, snr_db=10):
    rng = random.Random(328)
    length = len(speech) // 2
    samples = [int.from_bytes(babble[i:i + 2], "little", signed=True) for i in range(0, len(babble), 2)]
    background = bytearray()
    for index in range(length):
        beep = 1800 * math.sin(index * 2 * math.pi * 1150 / 16000) if index % 13200 < 1200 else 0
        sample = samples[index % len(samples)] * .42 + samples[(index + 9421) % len(samples)] * .28
        mixed = int(sample + beep + rng.uniform(-350, 350))
        background += mixed.to_bytes(2, "little", signed=True)
    scale = audioop.rms(speech, 2) / max(1, audioop.rms(background, 2)) / (10 ** (snr_db / 20))
    return audioop.add(speech, audioop.mul(background, 2, scale), 2)


class CounterSession:
    def __init__(self, socket):
        self.socket = socket
        self.events = []
        self.changed = asyncio.Event()
        self.usage = None
        self.tools = []

    async def receive(self):
        async for raw in self.socket:
            at = time.perf_counter()
            if isinstance(raw, bytes):
                if audioop.max(raw, 2) <= 128:
                    continue
                event = {"type": "pcm"}
            else:
                event = json.loads(raw)
            self.events.append((at, event))
            if event["type"] == "counter_usage" or event["type"] == "ready":
                self.usage = event.get("usage", self.usage)
            if event["type"] == "counter_metric" and event["name"] in {"tool", "transaction", "server_response"}:
                self.tools.append({key: event[key] for key in ("name", "operation", "outcome", "ms")})
            self.changed.set()

    async def wait(self, predicate, since=0, timeout=13):
        async with asyncio.timeout(timeout):
            while True:
                for at, event in self.events:
                    if at >= since:
                        if event["type"] == "error":
                            raise RuntimeError(event["message"])
                        if predicate(event):
                            return at, event
                self.changed.clear()
                await self.changed.wait()

    async def speak(self, clip, *, initial=False):
        if initial:
            for _ in range(20):
                await self.socket.send(bytes(FRAME))
                await asyncio.sleep(.02)
        started = time.perf_counter()
        for offset in range(0, len(clip) + 40000, FRAME):
            await asyncio.sleep(max(0, started + offset / 32000 - time.perf_counter()))
            await self.socket.send(clip[offset:offset + FRAME].ljust(FRAME, b"\x00"))
        return started, started + len(clip) / 32000

    async def command(self, action, proposal):
        started = time.perf_counter()
        await self.socket.send(json.dumps({"type": action, "proposal_id": proposal["proposal_id"]}))
        return started

    async def event(self, kind, since=0, timeout=13):
        return await self.wait(lambda event: event["type"] == kind, since, timeout)


def stock_and_summary(origin):
    def get(path):
        with urlopen(f"{origin}/api/{path}", timeout=5) as reply:
            return json.load(reply)

    rice = next(item for item in get("products") if item["name"] == "Rice")
    return float(rice["stock"]), get("summary")


async def evaluate(args, clips):
    results = {}
    collected = []
    sessions = []
    traces = []
    selected = set(args.case or ["all"])
    base = args.origin.replace("https://", "wss://").replace("http://", "ws://")

    async def run(items, workflow):
        try:
            async with asyncio.timeout(55 if args.commit_isolated else 42):
                async with connect(f"{base}/api/voice/counter?language={args.language}",
                                   origin=args.origin, open_timeout=5, close_timeout=2) as socket:
                    session = CounterSession(socket)
                    reader = asyncio.create_task(session.receive())
                    try:
                        _, ready = await session.event("ready", timeout=24)
                        if ready.get("trace"):
                            traces.append(ready["trace"]["id"])
                        await workflow(session)
                    finally:
                        await asyncio.sleep(.25)
                        collected.extend(session.tools)
                        sessions.append(session.usage)
                        reader.cancel()
                        await asyncio.gather(reader, return_exceptions=True)
        except Exception as error:
            for item in items:
                results.setdefault(item, {"status": "fail", "reason": str(error) or type(error).__name__})

    async def correction(session):
        start, end = await session.speak(clips["sale"], initial=True)
        proposal_at, proposal = await session.event("counter_proposal", start)
        assert float(proposal["action"]["quantity"]) == 5, "Expected a five-kilogram draft"
        audio_at, _ = await session.event("pcm", max(end, proposal_at))
        results["sale_preparation"] = {"status": "pass", "speech_end_to_readback_pcm_ms": round((audio_at - end) * 1000, 2)}
        send = asyncio.create_task(session.speak(clips["correction"]))
        onset = time.perf_counter()
        try:
            vad_at, _ = await session.wait(lambda event: event["type"] == "counter_vad"
                                          and event["activity"] == "start", onset)
            at, _ = await session.event("interrupted", onset)
            started, _ = await send
            results["barge_in"] = {
                "status": "pass",
                "injected_onset_to_speech_start_event_ms": round((vad_at - started) * 1000, 2),
                "injected_onset_to_interruption_event_ms": round((at - started) * 1000, 2),
            }
        except TimeoutError:
            results["barge_in"] = {"status": "fail", "reason": "No interruption event arrived during readback"}
        finally:
            await send
        _, corrected = await session.event("counter_proposal", onset)
        assert float(corrected["action"]["quantity"]) == 3 and corrected["proposal_id"] != proposal["proposal_id"]
        results["quantity_correction"] = {"status": "pass"}
        sent = await session.command("confirm", proposal)
        _, error = await session.event("counter_error", sent)
        assert error["message"], "Missing stale confirmation feedback"
        results["stale_confirmation"] = {"status": "pass"}
        await session.event("counter_review", onset)
        if args.commit_isolated:
            before_stock, before = stock_and_summary(args.origin)
            sent = await session.command("confirm", corrected)
            _, receipt = await session.event("counter_receipt", sent)
            await session.event("pcm", sent)
            await session.event("turn_complete", sent)
            results["native_receipt"] = {"status": "pass"}
            repeat_start, _ = await session.speak(clips["repeat"])
            _, duplicate = await session.event("counter_receipt", repeat_start)
            assert duplicate["replayed"] and duplicate["receipt"] == receipt["receipt"]
            await session.event("pcm", repeat_start)
            await session.event("turn_complete", repeat_start)
            after_stock, after = stock_and_summary(args.origin)
            assert after_stock == before_stock - 3
            assert after["transactions"] == before["transactions"] + 1
            assert after["audit_records"] == before["audit_records"] + 1
            assert after["sales_paise"] - before["sales_paise"] == receipt["receipt"]["amount_paise"]
            results["duplicate_confirmation"] = {"status": "pass"}
        else:
            sent = await session.command("cancel", corrected)
            await session.wait(lambda event: event.get("status") == "cancelled", sent)
            await session.event("pcm", sent)
            await session.event("turn_complete", sent)
            results["cancellation"] = {"status": "pass"}

    async def clarification(session, name):
        start, end = await session.speak(clips[name], initial=True)
        audio_at, _ = await session.event("pcm", end)
        completed, _ = await session.event("turn_complete", start)
        scoped = [event for at, event in session.events if start <= at <= completed]
        assert all(event["type"] != "counter_proposal" for event in scoped), "An invalid draft was prepared"
        if name == "stock":
            assert any(event.get("status") == "clarification_required" or event["type"] == "counter_lookup"
                       for event in scoped), "No deterministic stock check was observed"
        results[name] = {"status": "pass", "speech_end_to_first_pcm_ms": round((audio_at - end) * 1000, 2),
                         "evidence": "Native response and no proposal; wording requires listening"}

    async def noise(session):
        start, end = await session.speak(mix_checkout_noise(clips["noise"], clips["babble"]), initial=True)
        _, proposal = await session.event("counter_proposal", start)
        assert float(proposal["action"]["quantity"]) == 2 and proposal["action"]["unit"] == "kg"
        audio_at, _ = await session.event("pcm", end)
        await session.event("counter_review", start)
        sent = await session.command("cancel", proposal)
        await session.wait(lambda event: event.get("status") == "cancelled", sent)
        await session.event("turn_complete", sent)
        results["background_checkout_noise"] = {"status": "pass", "snr_db": 10,
                                                "speech_end_to_first_pcm_ms": round((audio_at - end) * 1000, 2)}

    if selected.intersection({"all", "correction"}):
        final = ["native_receipt", "duplicate_confirmation"] if args.commit_isolated else ["cancellation"]
        await run(["sale_preparation", "barge_in", "quantity_correction", "stale_confirmation", *final], correction)
    if selected.intersection({"all", "missing"}):
        await run(["missing"], lambda session: clarification(session, "missing"))
    if selected.intersection({"all", "stock"}):
        await run(["stock"], lambda session: clarification(session, "stock"))
    if selected.intersection({"all", "noise"}):
        await run(["background_checkout_noise"], noise)

    for name, evidence in results.items():
        print(f"{name}: {json.dumps(evidence)}")
    for name in ("tool", "transaction", "server_response"):
        samples = sorted(event["ms"] for event in collected if event["name"] == name)
        if samples:
            print(f"{name} latency:", json.dumps({
                "samples_ms": samples, "median_ms": statistics.median(samples) if len(samples) >= 5 else None,
                "p95_ms": samples[math.ceil(len(samples) * .95) - 1] if len(samples) >= 20 else None,
            }))
    print("usage:", json.dumps(sessions))
    print("Langfuse trace references generated:", len(traces))
    return all(evidence["status"] == "pass" for evidence in results.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://localhost:8080")
    parser.add_argument("--fixtures", type=Path, help="Directory containing 16 kHz mono PCM16 WAV files")
    parser.add_argument("--case", choices=["all", "correction", "missing", "stock", "noise"], action="append",
                        help="Select one or more cases. Default: all.")
    parser.add_argument("--language", choices=["auto", "en", "hi", "te"], default="en")
    parser.add_argument("--commit-isolated", action="store_true", help="Permit one confirmed sale on an isolated test database")
    options = parser.parse_args()
    if options.commit_isolated and options.origin == "http://localhost:8080":
        parser.error("Use an isolated test API on a different origin for --commit-isolated")
    raise SystemExit(0 if asyncio.run(evaluate(options, fixtures(options.fixtures))) else 1)
