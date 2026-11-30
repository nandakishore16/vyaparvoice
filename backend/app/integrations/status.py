from __future__ import annotations

from app.core.config import Settings
from app.schemas.health import Integrations, ProviderStatus


def _provider(configured: bool) -> ProviderStatus:
    return ProviderStatus(
        configured=configured,
        mode="configured" if configured else "sandbox",
    )


def integration_status(settings: Settings) -> Integrations:
    """Report credentials only. This does not call Gemini, Sarvam, or Langfuse."""
    langfuse_configured = bool(
        settings.langfuse_public_key.strip() and settings.langfuse_secret_key.strip()
    )
    return Integrations(
        gemini=_provider(bool(settings.gemini_api_key.strip())),
        sarvam=_provider(bool(settings.sarvam_api_key.strip())),
        langfuse=_provider(langfuse_configured),
    )
