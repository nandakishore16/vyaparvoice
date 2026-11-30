from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Empty provider keys keep the keyless sandbox."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VyaparVoice"
    app_version: str = "0.1.0"
    app_env: str = "sandbox"
    database_url: str = (
        "postgresql+psycopg://vyaparvoice:vyaparvoice@localhost:5432/vyaparvoice"
    )
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    gemini_api_key: str = ""
    sarvam_api_key: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sandbox_mode(self) -> bool:
        """True when neither the model nor the speech provider is configured."""
        return not self.gemini_api_key.strip() and not self.sarvam_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
