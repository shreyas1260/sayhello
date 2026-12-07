"""Session lifecycle, Next/Stop, reporting, and blocking."""

from dataclasses import dataclass
from database.models import ChatSession, Report, User
from database.repository import Repository


@dataclass(frozen=True)
class StopResult:
    ended: bool
    session: ChatSession | None = None
    partner: User | None = None


class SessionService:
    def __init__(self, repo: Repository) -> None:
        self._repo = repo

    async def get_active_partner(
        self, telegram_id: int
    ) -> tuple[User, User, ChatSession] | None:
        user = await self._repo.get_user_by_telegram_id(telegram_id)
        if not user or user.account_status != "active":
            return None
        session = await self._repo.get_active_session_for_user(user.id)
        if not session:
            return None
        partner_id = (
            session.user_two_id
            if session.user_one_id == user.id
            else session.user_one_id
        )
        partner = await self._repo.get_user_by_id(partner_id)
        if not partner:
            return None
        return user, partner, session

    async def stop_chat(
        self, telegram_id: int, reason: str = "stopped"
    ) -> StopResult:
        user = await self._repo.get_user_by_telegram_id(telegram_id)
        if not user:
            return StopResult(ended=False)
        ended = await self._repo.end_active_session(user.id, reason=reason)
        if not ended:
            return StopResult(ended=False)
        session, partner_id = ended
        partner = await self._repo.get_user_by_id(partner_id)
        return StopResult(ended=True, session=session, partner=partner)

    async def submit_report(
        self,
        reporter_telegram_id: int,
        reason: str,
        description: str = "",
        block: bool = False,
    ) -> tuple[Report | None, StopResult]:
        active = await self.get_active_partner(reporter_telegram_id)
        if not active:
            return None, StopResult(ended=False)
        user, partner, session = active
        report = await self._repo.create_report(
            reporter_id=user.id,
            reported_user_id=partner.id,
            session_id=session.id,
            reason=reason,
            description=description,
        )
        if block:
            await self._repo.block_user(user.id, partner.id)
        stop_res = await self.stop_chat(reporter_telegram_id, reason="reported")
        return report, stop_res

    async def toggle_secure_chat(self, telegram_id: int) -> bool | None:
        active = await self.get_active_partner(telegram_id)
        if not active:
            return None
        _, _, session = active
        new_state = not session.secure_chat
        await self._repo.set_session_secure_chat(session.id, new_state)
        return new_state
