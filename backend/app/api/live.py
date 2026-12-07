import asyncio
import logging
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from struct import iter_unpack
from time import perf_counter

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from google.auth.exceptions import DefaultCredentialsError
from google.genai import types
from starlette.websockets import WebSocketState

from app.agents.live_counter import LiveCounter
from app.agents.counter_language import LANGUAGES, localize
from app.core.config import get_settings
from app.db.session import reviewer_database
from app.integrations.gemini_live import connect_live

logger = logging.getLogger(__name__)
router = APIRouter()


class InvalidAudioFrame(Exception):
    pass


class InvalidModelAudio(Exception):
    pass


class AudioBudgetExceeded(Exception):
    pass


@dataclass
class AudioRelayStats:
    input_chunks: int = 0
    output_chunks: int = 0
    turns: int = 0
    interruptions: int = 0
    input_bytes: int = 0
    output_bytes: int = 0
    commands: int = 0
    started: float = field(default_factory=perf_counter)
    bounded: bool = False


async def forward_microphone(socket, session, stats, counter=None):
    while True:
        message = await socket.receive()
        if message["type"] == "websocket.disconnect":
            return
        if counter and message["type"] == "websocket.receive" and isinstance(message.get("text"), str):
            stats.commands += 1
            if stats.bounded and stats.commands > 360:
                raise AudioBudgetExceeded
            await counter.handle_command(message["text"], session)
            continue
        pcm = message.get("bytes")
        if message["type"] != "websocket.receive" or not isinstance(pcm, bytes):
            kind = "text" if isinstance(message.get("text"), str) else "missing binary payload"
            logger.warning("Gemini Live rejected microphone message (kind=%s, accepted_chunks=%d)",
                           kind, stats.input_chunks)
            raise InvalidAudioFrame("Expected binary microphone audio. This session accepts no text control messages.")
        if not pcm or len(pcm) % 2 or len(pcm) > 6400:
            logger.warning("Gemini Live rejected microphone frame (bytes=%d, accepted_chunks=%d)",
                           len(pcm), stats.input_chunks)
            raise InvalidAudioFrame(
                f"Invalid PCM16 microphone frame size ({len(pcm)} bytes). Reload the page and restart live audio."
            )
        stats.input_bytes += len(pcm)
        if stats.bounded and stats.input_bytes > 32_000 * (perf_counter() - stats.started + 2):
            raise AudioBudgetExceeded
        await session.send_realtime_input(
            audio=types.Blob(data=pcm, mime_type="audio/pcm;rate=16000")
        )
        stats.input_chunks += 1
        if stats.input_chunks == 1:
            logger.info("Gemini Live forwarded first microphone frame (bytes=%d, rate=16000)", len(pcm))


async def forward_model(socket, session, stats, counter=None):
    while True:
        received = False
        # The SDK's receive iterator ends at each turn boundary.
        async for message in session.receive():
            received = True
            content = message.server_content
            if content and content.interrupted:
                stats.interruptions += 1
                event = {"type": "interrupted"}
                if counter:
                    event["server_ms"] = perf_counter() * 1000
                await socket.send_json(event)
            if content and not content.interrupted and content.model_turn:
                for part in content.model_turn.parts or []:
                    blob = part.inline_data
                    if not blob or not blob.data:
                        continue
                    mime, *parameters = (blob.mime_type or "").lower().split(";")
                    if mime.strip() != "audio/pcm":
                        continue
                    if len(blob.data) % 2:
                        raise InvalidModelAudio
                    for parameter in parameters:
                        key, _, value = parameter.partition("=")
                        if key.strip() == "rate" and value.strip() != "24000":
                            raise InvalidModelAudio
                    stats.output_bytes += len(blob.data)
                    if stats.bounded and stats.output_bytes > 2_880_000:
                        raise AudioBudgetExceeded
                    await socket.send_bytes(blob.data)
                    if counter:
                        elapsed = None
                        if (counter.speech_ended_at is not None or (counter.proposal and not counter.proposal.audio_sent)) and any(
                            abs(sample) > 128 for (sample,) in iter_unpack("<h", blob.data)
                        ):
                            elapsed = counter.record_audio()
                        if elapsed is not None:
                            await counter.metric("server_response", elapsed)
                    stats.output_chunks += 1
                    if stats.output_chunks == 1:
                        logger.info("Gemini Live forwarded first model audio frame (bytes=%d, rate=24000)", len(blob.data))
            if content and not content.interrupted and content.turn_complete:
                stats.turns += 1
                await socket.send_json({"type": "turn_complete"})
            if counter:
                await counter.handle_model(message, session)
        if not received:
            return


async def relay(socket, session, stats, counter=None):
    tasks = [
        asyncio.create_task(forward_microphone(socket, session, stats, counter)),
        asyncio.create_task(forward_model(socket, session, stats, counter)),
    ]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@router.websocket("/voice/live")
async def live_audio(socket: WebSocket):
    await serve_live(socket, retail=False)


@router.websocket("/voice/counter")
async def live_retail(socket: WebSocket):
    await serve_live(socket, retail=True)


async def serve_live(socket: WebSocket, *, retail: bool):
    settings = get_settings()
    if socket.headers.get("origin") not in settings.cors_origin_list:
        await socket.close(code=1008)
        return

    await socket.accept()
    language = socket.query_params.get("language", "auto") if retail else "auto"
    if language != "auto" and language not in LANGUAGES:
        await socket.close(code=1008)
        return
    if not all(value.strip() for value in (
        settings.google_cloud_project, settings.google_cloud_location, settings.gemini_live_model
    )):
        await socket.send_json({"type": "error", "message": localize(
            "Gemini Live is not configured.", "en" if language == "auto" else language
        )})
        await socket.close(code=1008)
        return

    stats = AudioRelayStats(bounded=reviewer_database.get() is not None)
    counter = LiveCounter(socket, settings, language) if retail else None
    started = perf_counter()
    try:
        async with AsyncExitStack() as stack:
            async with asyncio.timeout(20):
                connector = (connect_live(settings, counter=True, language=language)
                             if retail else connect_live(settings))
                session = await stack.enter_async_context(connector)
            if counter:
                counter.trace.event("session-setup", latency_ms=round((perf_counter() - started) * 1000, 2))
            await socket.send_json({"type": "ready", **(
                {"language": counter.language, "trace": counter.trace.reference,
                 "usage": counter.usage.snapshot()} if counter else {}
            )})
            async with asyncio.timeout(settings.reviewer_live_seconds if stats.bounded else None):
                await relay(socket, session, stats, counter)
        if socket.client_state != WebSocketState.DISCONNECTED:
            await socket.close()
        return
    except WebSocketDisconnect:
        return
    except InvalidAudioFrame as error:
        message, code = str(error), 1003
    except InvalidModelAudio:
        message, code = "Gemini returned audio outside the expected 24 kHz PCM format.", 1011
    except AudioBudgetExceeded:
        message, code = "This demo session reached its audio or command limit.", 1008
    except DefaultCredentialsError:
        message, code = "Google Cloud Application Default Credentials are unavailable.", 1011
    except TimeoutError:
        message, code = "Gemini Live timed out. Start a new session to retry.", 1011
    except Exception as error:
        logger.warning("Gemini Live session failed (%s)", type(error).__name__)
        message, code = "Gemini Live connection failed. Check Google Cloud access, model and region.", 1011
    finally:
        if counter:
            await counter.close()
        logger.info(
            "Gemini Live relay closed (input_chunks=%d, output_chunks=%d, turns=%d, interruptions=%d)",
            stats.input_chunks, stats.output_chunks, stats.turns, stats.interruptions,
        )

    try:
        await socket.send_json({"type": "error", "message": localize(message, counter.language) if counter else message})
        await socket.close(code=code)
    except WebSocketDisconnect:
        pass
