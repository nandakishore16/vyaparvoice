from __future__ import annotations

import httpx

from app.core.config import get_settings


BASE_URL = "https://api.sarvam.ai"
STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v3"


def headers() -> dict:
    key = get_settings().sarvam_api_key.strip()

    if not key:
        raise RuntimeError("Sarvam is not configured")

    return {"api-subscription-key": key}


def transcribe_audio(
    audio: bytes,
    content_type: str = "audio/webm",
) -> dict:

    extension = {
        "audio/webm": "webm",
        "audio/wav": "wav",
        "audio/ogg": "ogg",
        "audio/mp4": "m4a",
        "audio/mpeg": "mp3",
    }.get(content_type, "webm")

    with httpx.Client(timeout=45.0) as client:
        response = client.post(
            f"{BASE_URL}/speech-to-text",
            headers=headers(),
            files={
                "file": (
                    f"recording.{extension}",
                    audio,
                    content_type,
                )
            },
            data={
                "model": STT_MODEL,
                "mode": "transcribe",
            },
        )

        response.raise_for_status()
        result = response.json()

    transcript = result.get("transcript", "").strip()

    if not transcript:
        raise ValueError("No speech was recognized")

    return {
        "transcript": transcript,
        "language_code": result.get("language_code"),
    }


def synthesize_speech(
    text: str,
    language_code: str = "en-IN",
) -> dict:

    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            f"{BASE_URL}/text-to-speech",
            headers=headers(),
            json={
                "text": text,
                "language_code": language_code,
                "model": TTS_MODEL,
                "speaker": "shubh",
                "pace": 1.0,
                "output_audio_codec": "wav",
            },
        )

        response.raise_for_status()
        result = response.json()

    audios = result.get("audios", [])

    if not audios:
        raise ValueError("No audio was generated")

    return {
        "audio_base64": audios[0],
        "content_type": "audio/wav",
        "language_code": language_code,
    }
