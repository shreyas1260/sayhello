"""Security helpers: admin auth, input sanitization, and redaction."""

import re

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def is_admin(telegram_id: int, admin_ids: frozenset[int]) -> bool:
    return telegram_id in admin_ids


def sanitize_text(value: str, max_len: int = 128) -> str:
    cleaned = _CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned[:max_len]
