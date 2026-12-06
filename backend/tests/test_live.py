import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import google.auth
import pytest
from google.auth.exceptions import DefaultCredentialsError
from starlette.websockets import WebSocketDisconnect

from app.api import live
from app.api.live import AudioRelayStats, forward_microphone, forward_model
from app.core.config import get_settings


def test_live_requires_configured_project(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "")
    get_settings.cache_clear()
    with client.websocket_connect(
        "/api/voice/live", headers={"origin": "http://localhost:8080"}
    ) as socket:
        assert socket.receive_json() == {"type": "error", "message": "Gemini Live is not configured."}
        with pytest.raises(WebSocketDisconnect) as disconnect:
            socket.receive_json()
        assert disconnect.value.code == 1008


def test_live_rejects_untrusted_origin(client):
    with pytest.raises(WebSocketDisconnect) as disconnect:
        with client.websocket_connect("/api/voice/live", headers={"origin": "https://example.com"}):
            pass
    assert disconnect.value.code == 1008


def test_live_reports_missing_adc_without_announcing_readiness(client, monkeypatch):
    def missing_adc(**_kwargs):
        raise DefaultCredentialsError("private credential path")

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.setattr(google.auth, "default", missing_adc)
    get_settings.cache_clear()
    with client.websocket_connect(
        "/api/voice/live", headers={"origin": "http://localhost:8080"}
    ) as socket:
        assert socket.receive_json() == {
            "type": "error",
            "message": "Google Cloud Application Default Credentials are unavailable.",
        }
        with pytest.raises(WebSocketDisconnect) as disconnect:
            socket.receive_json()
        assert disconnect.value.code == 1011


def test_interruption_drops_audio_from_the_same_message_and_receives_next_turn():
    blob = SimpleNamespace(data=b"\x01\x00", mime_type="audio/pcm;rate=24000")
    turn = SimpleNamespace(parts=[SimpleNamespace(inline_data=blob)])
    chunks = [bytes.fromhex(data) for data in ("0080ff7f", "020003000400", "fdff")]
    uninterrupted = SimpleNamespace(parts=[
        SimpleNamespace(inline_data=SimpleNamespace(data=chunk, mime_type=blob.mime_type))
        for chunk in chunks
    ])
    turns = iter([
        SimpleNamespace(interrupted=True, model_turn=turn, turn_complete=False),
        SimpleNamespace(interrupted=False, model_turn=uninterrupted, turn_complete=True),
    ])
    sent = []

    class Session:
        async def receive(self):
            content = next(turns, None)
            if content is not None:
                yield SimpleNamespace(server_content=content)

    class Socket:
        async def send_json(self, data):
            sent.append(data)

        async def send_bytes(self, data):
            sent.append(data)

    stats = AudioRelayStats()
    asyncio.run(forward_model(Socket(), Session(), stats))
    assert sent == [{"type": "interrupted"}, *chunks, {"type": "turn_complete"}]
    assert stats.output_bytes == sum(map(len, chunks))
    assert (stats.interruptions, stats.output_chunks, stats.turns) == (1, 3, 1)


def test_binary_microphone_frame_reaches_sdk_as_16_khz_pcm():
    pcm = b"\x01\x00" * 320
    frames = iter([{"type": "websocket.receive", "bytes": pcm}, {"type": "websocket.disconnect"}])
    forwarded = []

    class Socket:
        async def receive(self):
            return next(frames)

    class Session:
        async def send_realtime_input(self, *, audio):
            forwarded.append((audio.data, audio.mime_type))

    stats = AudioRelayStats()
    asyncio.run(forward_microphone(Socket(), Session(), stats))
    assert forwarded == [(pcm, "audio/pcm;rate=16000")]
    assert stats.input_chunks == 1


@pytest.mark.parametrize("payload, expected_error", [
    ("undefined", "Expected binary microphone audio."),
    ('{"type":"stop"}', "Expected binary microphone audio."),
    (b"", "Invalid PCM16 microphone frame size (0 bytes)."),
    (b"\x00", "Invalid PCM16 microphone frame size (1 bytes)."),
    (b"\x00" * 6402, "Invalid PCM16 microphone frame size (6402 bytes)."),
])
def test_websocket_rejects_invalid_microphone_messages(client, monkeypatch, payload, expected_error):
    forwarded = []

    class Session:
        async def receive(self):
            await asyncio.Event().wait()
            yield None

        async def send_realtime_input(self, *, audio):
            forwarded.append(audio)

    @asynccontextmanager
    async def connect(_settings):
        yield Session()

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    get_settings.cache_clear()
    monkeypatch.setattr(live, "connect_live", connect)
    with client.websocket_connect(
        "/api/voice/live", headers={"origin": "http://localhost:8080"}
    ) as socket:
        assert socket.receive_json() == {"type": "ready"}
        if isinstance(payload, str):
            socket.send_text(payload)
        else:
            socket.send_bytes(payload)
        result = socket.receive_json()
        assert result["type"] == "error" and result["message"].startswith(expected_error)
        with pytest.raises(WebSocketDisconnect) as disconnect:
            socket.receive_json()
        assert disconnect.value.code == 1003
    assert not forwarded
