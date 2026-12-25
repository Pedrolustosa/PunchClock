from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_ROOT = Path(__file__).resolve().parents[3]

AI_PROVIDERS = ("none", "anthropic")

PROJECT_DESCRIPTION = (
    "Time clock control system where employees clock in and out each day, registering their "
    "entry, lunch break and exit times, so HR managers can track attendance and review each "
    "employee's worked hours."
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=SERVER_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PunchClock"
    app_description: str = PROJECT_DESCRIPTION
    database_url: str = f"sqlite+aiosqlite:///{(SERVER_ROOT / 'app.db').as_posix()}"
    jwt_issuer: str = "punch-clock"
    jwt_audience: str = "punch-clock-client"
    jwt_secret_key: str = Field(
        default="dev-only-secret-key-change-me-in-production-0123456789",
        min_length=32,
    )
    access_token_expire_minutes: int = Field(default=30, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])
    seed_admin_full_name: str = "Administrator"
    seed_admin_email: str = "admin@punchclock.dev"
    seed_admin_password: str = "Admin@123"
    work_time_zone: str = "America/Recife"
    adjustment_window_days: int = Field(default=30, ge=1, le=365)
    ai_provider: str = "none"
    ai_api_key: SecretStr | None = None
    ai_model: str = Field(default="claude-sonnet-5-5", min_length=1)
    ai_timeout_seconds: float = Field(default=20, gt=0, le=120)

    @field_validator("work_time_zone")
    @classmethod
    def check_work_time_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"Unknown time zone '{value}'.") from error
        return value

    @field_validator("ai_provider")
    @classmethod
    def check_ai_provider(cls, value: str) -> str:
        provider = value.strip().lower()
        if provider not in AI_PROVIDERS:
            raise ValueError(
                f"Unknown AI provider '{value}'. Use one of: {', '.join(AI_PROVIDERS)}."
            )
        return provider

    @field_validator("ai_api_key")
    @classmethod
    def normalize_ai_api_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
