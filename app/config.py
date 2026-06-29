from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _csv_env(name: str) -> set[str]:
    value = os.getenv(name, "")
    return {item.strip() for item in value.split(",") if item.strip()}


def _load_dotenv(path: str = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str | None
    api_host: str
    api_port: int
    api_keys: set[str]
    cbr_cache_ttl_seconds: int
    telegram_poll_timeout_seconds: int


def load_settings() -> Settings:
    _load_dotenv()
    return Settings(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        api_host=os.getenv("API_HOST", "0.0.0.0"),
        api_port=_int_env("PORT", _int_env("API_PORT", 8080)),
        api_keys=_csv_env("API_KEYS"),
        cbr_cache_ttl_seconds=_int_env("CBR_CACHE_TTL_SECONDS", 300),
        telegram_poll_timeout_seconds=_int_env("TELEGRAM_POLL_TIMEOUT_SECONDS", 30),
    )
