"""Matchmaking service backed by atomic DB transactions."""

from dataclasses import dataclass
from database.models import ChatSession, User
from database.repository import Repository


@dataclass(frozen=True)
class MatchResult:
    status: str  # 'maintenance' | 'not_registered' | 'age_unconfirmed' | 'banned' | 'already_chatting' | 'already_waiting' | 'matched' | 'waiting'
    user: User | None = None
    partner: User | None = None
    session: ChatSession | None = None


class MatchingService:
    def __init__(self, repo: Repository, stale_seconds: int = 300) -> None:
        self._repo = repo
        self._stale_seconds = stale_seconds

    async def recover_on_startup(self) -> int:
        return await self._repo.clear_all_queue()

    async def cleanup_stale_queue(self) -> int:
        return await self._repo.cleanup_stale_queue(self._stale_seconds)

    async def find_match(self, telegram_id: int) -> MatchResult:
        if await self._repo.is_maintenance_mode():
            return MatchResult(status="maintenance")

        user = await self._repo.get_user_by_telegram_id(telegram_id)
        if not user or user.account_status == "deleted":
            return MatchResult(status="not_registered")
        if user.account_status == "banned":
            return MatchResult(status="banned", user=user)
        if not user.age_confirmed:
            return MatchResult(status="age_unconfirmed", user=user)

        await self._repo.cleanup_stale_queue(self._stale_seconds)
        status, session, partner = await self._repo.enqueue_or_match(user.id)
        return MatchResult(status=status, user=user, partner=partner, session=session)

    async def cancel_search(self, telegram_id: int) -> bool:
        user = await self._repo.get_user_by_telegram_id(telegram_id)
        if not user:
            return False
        return await self._repo.remove_from_queue(user.id)
