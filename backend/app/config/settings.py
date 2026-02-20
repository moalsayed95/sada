"""
Application settings — loaded from environment variables.

Reads from backend/.env (next to this package's root).
All configuration is validated at startup via Pydantic Settings.
"""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings
from pydantic import Field


# Resolve .env path: app2/backend/.env  (2 levels up from app/config/)
_ENV_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", ".env",
)


class Settings(BaseSettings):
    """Application configuration with env-var validation."""

    # ── Azure Speech ──────────────────────────────────────────
    speech_region: str = Field(default="swedencentral", alias="SPEECH_REGION")
    speech_key: str | None = Field(default=None, alias="SPEECH_KEY")
    speech_resource_id: str | None = Field(default=None, alias="SPEECH_RESOURCE_ID")

    # ── Azure Identity ────────────────────────────────────────
    azure_tenant_id: str | None = Field(default=None, alias="AZURE_TENANT_ID")

    # ── Server ────────────────────────────────────────────────
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    cors_origins: list[str] = Field(default=["http://localhost:3000", "http://localhost:5173"])
    log_level: str = Field(default="info")

    # ── Translation defaults ──────────────────────────────────
    default_source_language: str = Field(default="en-US")
    default_target_language: str = Field(default="de")

    model_config = {
        "env_file": _ENV_PATH,
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def speech_resource_name(self) -> str | None:
        """Extract resource name from the full resource ID."""
        if self.speech_resource_id:
            return self.speech_resource_id.split("/")[-1]
        return None

    @property
    def token_endpoint(self) -> str:
        """STS token exchange endpoint."""
        name = self.speech_resource_name
        if name:
            return f"https://{name}.cognitiveservices.azure.com/sts/v1.0/issueToken"
        return f"https://{self.speech_region}.api.cognitive.microsoft.com/sts/v1.0/issueToken"


@lru_cache
def get_settings() -> Settings:
    """Singleton settings instance (cached)."""
    return Settings()
