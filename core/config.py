"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import hashlib
import os
import re
from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_url: str
    sqlite_path: str
    admin_ids: frozenset[int]
    access_mode: str
    test_user_ids: frozenset[int]
    health_host: str
    health_port: int
    webhook_url: str
    webhook_secret: str
    queue_stale_seconds: int
    message_rate_limit_seconds: float
    report_cooldown_seconds: float
    allow_documents: bool
    allow_links: bool
    log_level: str


def _parse_bool(val: str, default: bool = False) -> bool:
    if not val:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _parse_id_set(raw: str) -> frozenset[int]:
    return frozenset(int(x.strip()) for x in raw.split(",") if x.strip().isdigit())


def load_settings() -> Settings:
    load_dotenv()
    admin_ids = _parse_id_set(os.getenv("ADMIN_IDS", ""))
    test_user_ids = _parse_id_set(os.getenv("TEST_USER_IDS", ""))
    access_mode = os.getenv("ACCESS_MODE", "testing").strip().lower()
    if access_mode not in {"testing", "public"}:
        access_mode = "testing"
    webhook_url = os.getenv("WEBHOOK_URL", "").strip().rstrip("/")
    raw_secret = os.getenv("WEBHOOK_SECRET", "").strip()
    if raw_secret and not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", raw_secret):
        webhook_secret = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()[:32]
    else:
        webhook_secret = raw_secret
    port_env = os.getenv("PORT", "").strip()
    health_port = int(port_env) if port_env.isdigit() else int(os.getenv("HEALTH_PORT", "8080"))
    default_host = "0.0.0.0" if (port_env or webhook_url) else "127.0.0.1"
    health_host = os.getenv("HEALTH_HOST", default_host).strip() or default_host
    return Settings(
        bot_token=os.getenv("SAY_HELLO_BOT_TOKEN", "").strip(),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        sqlite_path=os.getenv("SQLITE_PATH", "say_hello.db").strip() or "say_hello.db",
        admin_ids=admin_ids,
        access_mode=access_mode,
        test_user_ids=test_user_ids,
        health_host=health_host,
        health_port=health_port,
        webhook_url=webhook_url,
        webhook_secret=webhook_secret,
        queue_stale_seconds=int(os.getenv("QUEUE_STALE_SECONDS", "300")),
        message_rate_limit_seconds=float(os.getenv("MESSAGE_RATE_LIMIT_SECONDS", "0.5")),
        report_cooldown_seconds=float(os.getenv("REPORT_COOLDOWN_SECONDS", "30")),
        allow_documents=_parse_bool(os.getenv("ALLOW_DOCUMENTS", "false")),
        allow_links=_parse_bool(os.getenv("ALLOW_LINKS", "false")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
