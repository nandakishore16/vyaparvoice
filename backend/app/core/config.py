from __future__ import annotations

from functools import lru_cache
from decimal import Decimal
from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Rate = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]

class Settings(BaseSettings):
    """Runtime settings. Empty provider keys keep the keyless sandbox."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_parse_none_str="null",
    )

    app_name: str = "VyaparVoice"
    app_version: str = "0.1.0"
    app_env: str = "sandbox"
    database_url: str = (
        "postgresql+psycopg://vyaparvoice:vyaparvoice@localhost:5432/vyaparvoice"
    )
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    gemini_api_key: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "us-central1"
    gemini_live_model: str = "gemini-live-2.5-flash-native-audio"
    live_text_input_usd_per_million: Rate = Decimal("0.75")
    live_audio_input_usd_per_million: Rate = Decimal("3")
    live_text_output_usd_per_million: Rate = Decimal("4.50")
    live_audio_output_usd_per_million: Rate = Decimal("12")
    live_projected_infrastructure_usd_month: Rate | None = None
    sarvam_api_key: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    langfuse_project_id: str = ""
    reviewer_accounts: SecretStr = SecretStr("")
    reviewer_origin: str = ""
    reviewer_live_limit: int = Field(default=8, ge=1, le=50)
    reviewer_live_seconds: int = Field(default=120, ge=30, le=180)
    operations_token: SecretStr = SecretStr("")

    @property
    def cors_origin_list(self) -> list[str]:
        if self.app_env == "reviewer":
            return [self.reviewer_origin.rstrip("/")]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sandbox_mode(self) -> bool:
        """True when neither the model nor the speech provider is configured."""
        return not self.gemini_api_key.strip() and not self.sarvam_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
