import re
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from punch_clock.shared.validators import validate_password_strength

SERVER_ROOT = Path(__file__).resolve().parents[3]

AI_PROVIDERS = ("none", "anthropic")

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

DOMAIN_PATTERN = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")

PUBLISHED_JWT_SECRET_KEY = "dev-only-secret-key-change-me-in-production-0123456789"

PUBLISHED_ADMIN_PASSWORD = "Admin@123"

MINIMUM_AUDIT_RETENTION_DAYS = 365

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
        hide_input_in_errors=True,
    )

    app_name: str = "PunchClock"
    app_description: str = PROJECT_DESCRIPTION
    database_url: str = f"sqlite+aiosqlite:///{(SERVER_ROOT / 'app.db').as_posix()}"
    jwt_issuer: str = "punch-clock"
    jwt_audience: str = "punch-clock-client"
    jwt_secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=30, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])
    seed_admin_full_name: str = "Administrator"
    seed_admin_email: str = "admin@punchclock.dev"
    seed_admin_password: SecretStr | None = Field(default=None, min_length=8)
    seed_demo_password: SecretStr | None = Field(default=None, min_length=8)
    work_time_zone: str = "America/Recife"
    adjustment_window_days: int = Field(default=30, ge=1, le=365)
    refresh_cookie_secure: bool = True
    login_max_attempts_per_email: int = Field(default=10, ge=1)
    login_max_attempts_per_address: int = Field(default=20, ge=1)
    login_attempt_window_minutes: int = Field(default=15, ge=1)
    registration_max_attempts_per_address: int = Field(default=10, ge=1)
    registration_window_minutes: int = Field(default=60, ge=1)
    allow_self_registration: bool = False
    expose_docs: bool = False
    enable_hsts: bool = False
    self_registration_allowed_domains: list[str] = Field(default_factory=list)
    ai_provider: str = "none"
    ai_api_key: SecretStr | None = None
    ai_model: str = Field(default="claude-sonnet-5-5", min_length=1)
    ai_timeout_seconds: float = Field(default=20, gt=0, le=120)
    ai_explain_limit_per_hour: int = Field(default=30, ge=1, le=1000)
    retention_notifications_days: int = Field(default=180, ge=1)
    retention_refresh_tokens_days: int = Field(default=30, ge=1)
    retention_audit_days: int = Field(default=0, ge=0)
    log_level: str = "INFO"
    anonymization_min_days: int = Field(default=1825, ge=0, le=7300)

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_published_jwt_secret_key(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value() == PUBLISHED_JWT_SECRET_KEY:
            raise ValueError("This key is public in the repository history. Generate a new one.")
        return value

    @field_validator("seed_admin_password", "seed_demo_password", mode="before")
    @classmethod
    def treat_blank_admin_password_as_missing(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("seed_admin_password", "seed_demo_password")
    @classmethod
    def check_seed_password(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        if value.get_secret_value() == PUBLISHED_ADMIN_PASSWORD:
            raise ValueError("This password is public in the repository history. Choose another.")
        validate_password_strength(value.get_secret_value())
        return value

    @field_validator("work_time_zone")
    @classmethod
    def check_work_time_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"Unknown time zone '{value}'.") from error
        return value

    @field_validator("self_registration_allowed_domains")
    @classmethod
    def check_allowed_domains(cls, value: list[str]) -> list[str]:
        domains: list[str] = []
        for raw in value:
            domain = raw.strip().lower()
            if "@" in domain or any(char.isspace() for char in domain):
                raise ValueError(f"Invalid domain '{raw}'. Use the bare domain, like empresa.com.")
            if not DOMAIN_PATTERN.match(domain):
                raise ValueError(f"Invalid domain '{raw}'. Use the bare domain, like empresa.com.")
            if domain not in domains:
                domains.append(domain)
        return domains

    @field_validator("ai_provider")
    @classmethod
    def check_ai_provider(cls, value: str) -> str:
        provider = value.strip().lower()
        if provider not in AI_PROVIDERS:
            raise ValueError(
                f"Unknown AI provider '{value}'. Use one of: {', '.join(AI_PROVIDERS)}."
            )
        return provider

    @field_validator("log_level")
    @classmethod
    def check_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in LOG_LEVELS:
            raise ValueError(f"Unknown log level '{value}'. Use one of: {', '.join(LOG_LEVELS)}.")
        return level

    @field_validator("retention_audit_days")
    @classmethod
    def check_audit_retention(cls, value: int) -> int:
        if 0 < value < MINIMUM_AUDIT_RETENTION_DAYS:
            raise ValueError(
                f"RETENTION_AUDIT_DAYS must be 0 (keep the audit log forever) or at least "
                f"{MINIMUM_AUDIT_RETENTION_DAYS} days. Got {value}."
            )
        return value

    @field_validator("ai_api_key")
    @classmethod
    def normalize_ai_api_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
