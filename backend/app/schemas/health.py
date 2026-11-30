from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProviderStatus(BaseModel):
    configured: bool
    mode: Literal["sandbox", "configured"]


class Integrations(BaseModel):
    gemini: ProviderStatus
    sarvam: ProviderStatus
    langfuse: ProviderStatus


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: Literal["vyaparvoice-api"] = "vyaparvoice-api"
    version: str
    environment: str
    database: Literal["ok", "unavailable"]
    sandbox: bool
    voice_primary: bool = True
    execution: Literal["disabled"] = Field(
        default="disabled",
        description="Ledger execution stays disabled until a confirmed workflow exists.",
    )
    integrations: Integrations
