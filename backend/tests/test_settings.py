from __future__ import annotations

from app.core.config import Settings


def test_keyless_defaults(monkeypatch) -> None:
    for name in (
        "APP_ENV",
        "DATABASE_URL",
        "GEMINI_API_KEY",
        "SARVAM_API_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.app_name == "VyaparVoice"
    assert settings.app_env == "sandbox"
    assert settings.gemini_api_key == ""
    assert settings.sarvam_api_key == ""
    assert settings.sandbox_mode is True
    assert "localhost" in settings.database_url
    assert settings.database_url.endswith("/vyaparvoice")


def test_provider_key_leaves_sandbox(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "present")
    settings = Settings(_env_file=None)
    assert settings.sandbox_mode is False
