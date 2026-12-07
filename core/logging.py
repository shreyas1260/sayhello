"""Structured logging with automatic token/secret redaction and error log file."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re

_TOKEN_RE = re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{25,}\b")
_PG_URI_RE = re.compile(r"postgres(?:ql)?://[^\s]+")


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = str(record.getMessage())
        msg = _TOKEN_RE.sub("[REDACTED_TOKEN]", msg)
        msg = _PG_URI_RE.sub("[REDACTED_DB_URI]", msg)
        record.msg = msg
        record.args = ()
        return True


def setup_logging(level: str = "INFO", log_dir: str = "logs") -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    redactor = RedactingFilter()
    err_handler = RotatingFileHandler(
        Path(log_dir) / "say_hello_errors.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    err_handler.setLevel(logging.WARNING)
    err_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.addHandler(err_handler)
    for handler in root.handlers:
        handler.addFilter(redactor)
