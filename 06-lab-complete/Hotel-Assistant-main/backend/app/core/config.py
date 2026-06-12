"""Application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv as _load_dotenv
except ImportError:
    _load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _project_path(value: str | None, default: Path) -> Path:
    if not value:
        return default
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def load_env_file(path: Path) -> None:
    if _load_dotenv:
        _load_dotenv(path)
        return
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str
    app_host: str
    app_port: int
    data_dir: Path
    llm_provider: str
    llm_enabled: bool
    openai_api_key: str | None
    openai_model: str
    openai_model_choices: list[str]
    google_api_key: str | None
    google_model: str
    google_model_choices: list[str]
    request_timeout_seconds: float
    environment: str
    app_version: str
    agent_api_key: str
    daily_budget_usd: float
    rate_limit_per_minute: int
    allowed_origins: list[str]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_env_file(PROJECT_ROOT / ".env")

    return Settings(
        app_name=os.getenv("APP_NAME", "HotelInfo Assistant"),
        app_host=os.getenv("APP_HOST", "127.0.0.1"),
        app_port=int(os.getenv("APP_PORT", "8000")),
        data_dir=_project_path(os.getenv("DATA_DIR"), DATA_DIR),
        llm_provider=os.getenv("LLM_PROVIDER", "none").strip().lower(),
        llm_enabled=os.getenv("LLM_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"},
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.5"),
        openai_model_choices=_split_csv(
            os.getenv("OPENAI_MODEL_CHOICES", "gpt-5.5,gpt-5.4,gpt-5.2,gpt-4.1,gpt-4.1-mini")
        ),
        google_api_key=os.getenv("GOOGLE_API_KEY") or None,
        google_model=os.getenv("GOOGLE_MODEL", "gemini-2.5-flash"),
        google_model_choices=_split_csv(
            os.getenv("GOOGLE_MODEL_CHOICES", "gemini-2.5-pro,gemini-2.5-flash,gemini-2.5-flash-lite")
        ),
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        environment=os.getenv("ENVIRONMENT", "development"),
        app_version=os.getenv("APP_VERSION", "1.0.0"),
        agent_api_key=os.getenv("AGENT_API_KEY", "dev-key-change-me"),
        daily_budget_usd=float(os.getenv("DAILY_BUDGET_USD", "5.0")),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "20")),
        allowed_origins=_split_csv(os.getenv("ALLOWED_ORIGINS", "*")),
    )
