"""Duplicate update protection and per-user rate limiting."""

from collections import deque
import time
from typing import Any, Awaitable, Callable
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject, Update
from database.repository import Repository


class AccessControlMiddleware(BaseMiddleware):
    """Restricts access to TEST_USER_IDS + ADMIN_IDS while access_mode == 'testing'."""

    def __init__(
        self,
        repo: Repository,
        default_mode: str = "testing",
        allowed_ids: frozenset[int] = frozenset(),
    ) -> None:
        self._repo = repo
        self._default_mode = default_mode
        self._allowed_ids = allowed_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user and user.id not in self._allowed_ids:
            mode = await self._repo.get_access_mode(self._default_mode)
            if mode == "testing":
                if isinstance(event, Message):
                    await event.answer(
                        "🔒 Say Hello is currently in private testing. Public launch coming soon!"
                    )
                elif isinstance(event, CallbackQuery):
                    await event.answer(
                        "Say Hello is currently in private testing.", show_alert=True
                    )
                return None
        return await handler(event, data)


class DuplicateUpdateMiddleware(BaseMiddleware):
    def __init__(self, max_seen: int = 4096) -> None:
        self._seen_order: deque[int] = deque()
        self._seen_set: set[int] = set()
        self._max_seen = max_seen

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Update):
            uid = event.update_id
            if uid in self._seen_set:
                return None
            self._seen_set.add(uid)
            self._seen_order.append(uid)
            if len(self._seen_order) > self._max_seen:
                oldest = self._seen_order.popleft()
                self._seen_set.discard(oldest)
        return await handler(event, data)


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self, cooldown_seconds: float = 0.5) -> None:
        self._cooldown = cooldown_seconds
        self._last_seen: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if self._cooldown > 0 and isinstance(event, Message) and event.from_user:
            now = time.monotonic()
            uid = event.from_user.id
            if now - self._last_seen.get(uid, 0.0) < self._cooldown:
                await event.answer("⏳ Slow down a bit before sending another message.")
                return None
            self._last_seen[uid] = now
        return await handler(event, data)
