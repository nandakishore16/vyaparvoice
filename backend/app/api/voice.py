from __future__ import annotations

import logging
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.integrations.sarvam import (
    transcribe_audio,
    synthesize_speech,
)

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 5 * 1024 * 1024

SUPPORTED_AUDIO = {
    "audio/webm",
    "audio/wav",
    "audio/ogg",
    "audio/mp4",
    "audio/mpeg",
}


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language_code: Literal[
        "en-IN", "hi-IN", "te-IN", "ta-IN",
        "kn-IN", "ml-IN", "mr-IN", "bn-IN",
        "gu-IN", "pa-IN", "od-IN"
    ] = "en-IN"


def check_provider():
    if not get_settings().sarvam_api_key.strip():
        raise HTTPException(
            503,
            "Voice provider is not configured."
        )


@router.post("/voice/transcribe")
async def transcribe(request: Request):
    check_provider()

    content_type = request.headers.get(
        "content-type", ""
    ).split(";")[0].lower()

    if content_type not in SUPPORTED_AUDIO:
        raise HTTPException(
            415, "Unsupported audio format."
        )

    buffer = bytearray()

    async for chunk in request.stream():
        buffer.extend(chunk)

        if len(buffer) > MAX_AUDIO_BYTES:
            raise HTTPException(
                413, "Audio exceeds the 5 MB limit."
            )

    if not buffer:
        raise HTTPException(400, "Audio is empty.")

    try:
        return await run_in_threadpool(
            transcribe_audio,
            bytes(buffer),
            content_type,
        )

    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Sarvam STT HTTP status: %s",
            exc.response.status_code,
        )
        raise HTTPException(
            502,
            "Speech transcription failed."
        ) from None

    except Exception as exc:
        logger.warning(
            "STT failed: %s", type(exc).__name__
        )
        raise HTTPException(
            502,
            "Unable to recognize speech."
        ) from None


@router.post("/voice/speak")
def speak(request: SpeakRequest):
    check_provider()

    try:
        return synthesize_speech(
            request.text,
            request.language_code,
        )

    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Sarvam TTS HTTP status: %s",
            exc.response.status_code,
        )
        raise HTTPException(
            502,
            "Speech generation failed."
        ) from None

    except Exception as exc:
        logger.warning(
            "TTS failed: %s", type(exc).__name__
        )
        raise HTTPException(
            502,
            "Unable to generate speech."
        ) from None
