"""Layered content moderation: links, repeated text, keywords, and appeals."""

from collections import defaultdict, deque
from dataclasses import dataclass
import re

_URL_RE = re.compile(r"(https?://|t\.me/|www\.)", re.IGNORECASE)
_ABUSE_WORDS = frozenset({"csam", "selfharm", "kys"})


@dataclass(frozen=True)
class ModerationVerdict:
    allowed: bool
    reason: str = ""


class ModerationService:
    """Rule-based moderation checks (extensible without claiming semantic understanding)."""

    def __init__(self, allow_links: bool = False) -> None:
        self._allow_links = allow_links
        self._recent_texts: dict[int, deque[str]] = defaultdict(lambda: deque(maxlen=5))

    def check_text(self, user_id: int, text: str) -> ModerationVerdict:
        normalized = " ".join(text.lower().split())
        if not self._allow_links and _URL_RE.search(text):
            return ModerationVerdict(
                allowed=False,
                reason="Links are disabled to protect users from spam and phishing.",
            )
        tokens = set(re.findall(r"[a-z0-9]+", normalized))
        if tokens & _ABUSE_WORDS:
            return ModerationVerdict(
                allowed=False,
                reason="Message blocked by safety rules.",
            )
        history = self._recent_texts[user_id]
        if len(history) >= 3 and all(prev == normalized for prev in list(history)[-3:]):
            return ModerationVerdict(
                allowed=False,
                reason="Repeated identical messages detected.",
            )
        history.append(normalized)
        return ModerationVerdict(allowed=True)
