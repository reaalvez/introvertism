from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SchedWeave API"
    app_env: str = "development"
    app_debug: bool = True
    api_v1_prefix: str = "/api/v1"
    default_timezone: str = "Asia/Manila"
    host: str = "127.0.0.1"
    port: int = 8000

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    database_url: str = "postgresql://postgres:postgres@localhost:5432/schedweave"
    db_connect_timeout_seconds: int = 5
    db_pool_min_size: int = 8
    db_pool_max_size: int = 32
    db_pool_timeout_seconds: float = 15.0
    db_pool_max_lifetime_seconds: float = 1800.0

    # AES-256-GCM encryption configuration (32-byte hex or base64url master key)
    data_encryption_key_id: str = "v1"
    data_encryption_key: str = (
        "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f"
    )
    data_encryption_keyring: str = ""

    auth_secret_key: str = "change-me-in-production"
    auth_access_token_expire_minutes: int = 60

    solver_default_time_limit_seconds: int = 300
    solver_max_time_limit_seconds: int = 900
    solver_repair_time_limit_seconds: int = 180
    solver_max_workers: int = 8

    worker_poll_interval_seconds: float = 2.0
    worker_lease_seconds: int = 60

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    def parsed_keyring(self) -> dict[str, str]:
        """Parse optional `key_id=key_material` comma-separated keyring for rotation."""
        keyring: dict[str, str] = {}
        if not self.data_encryption_keyring.strip():
            return keyring
        for entry in self.data_encryption_keyring.split(","):
            entry = entry.strip()
            if not entry:
                continue
            key_id, sep, raw_key = entry.partition("=")
            if sep and key_id.strip() and raw_key.strip():
                keyring[key_id.strip()] = raw_key.strip()
        return keyring


@lru_cache
def get_settings() -> Settings:
    return Settings()
