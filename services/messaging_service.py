"""Anonymous message and media delivery using Telegram copyMessage."""

from dataclasses import dataclass
import logging
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message
from .moderation_service import ModerationService
from .session_service import SessionService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:
    status: str  # 'delivered' | 'no_active_session' | 'blocked_by_moderation' | 'unsupported_media' | 'partner_unreachable' | 'failed'
    detail: str = ""
    partner_telegram_id: int | None = None


def is_supported_message(message: Message, allow_documents: bool = False) -> bool:
    if message.text:
        return True
    if any(
        (
            message.photo,
            message.video,
            message.voice,
            message.video_note,
            message.sticker,
            message.animation,
        )
    ):
        return True
    if allow_documents and message.document:
        return True
    return False


class MessagingService:
    def __init__(
        self,
        sessions: SessionService,
        moderation: ModerationService,
        allow_documents: bool = False,
    ) -> None:
        self._sessions = sessions
        self._moderation = moderation
        self._allow_documents = allow_documents

    async def deliver_message(self, bot: Bot, message: Message) -> DeliveryResult:
        if not message.from_user:
            return DeliveryResult(status="failed", detail="Missing sender")

        active = await self._sessions.get_active_partner(message.from_user.id)
        if not active:
            return DeliveryResult(status="no_active_session")

        user, partner, session = active

        if not is_supported_message(message, allow_documents=self._allow_documents):
            return DeliveryResult(
                status="unsupported_media",
                detail="This content type is not allowed or supported in chat.",
            )

        text_to_check = message.text or message.caption or ""
        if text_to_check:
            verdict = self._moderation.check_text(user.id, text_to_check)
            if not verdict.allowed:
                return DeliveryResult(
                    status="blocked_by_moderation", detail=verdict.reason
                )

        try:
            copied = await bot.copy_message(
                chat_id=partner.telegram_id,
                from_chat_id=message.from_user.id,
                message_id=message.message_id,
                protect_content=session.secure_chat,
            )
            copied_id = getattr(copied, "message_id", None)
            if isinstance(copied_id, int):
                await self._sessions._repo.save_relayed_message(
                    session_id=session.id,
                    sender_id=user.id,
                    sender_message_id=message.message_id,
                    receiver_id=partner.id,
                    receiver_message_id=copied_id,
                )
            return DeliveryResult(
                status="delivered", partner_telegram_id=partner.telegram_id
            )
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            logger.warning("Partner unreachable during delivery: %s", exc)
            await self._sessions.stop_chat(
                message.from_user.id, reason="partner_unreachable"
            )
            return DeliveryResult(
                status="partner_unreachable", partner_telegram_id=partner.telegram_id
            )
        except Exception as exc:
            logger.exception("Unexpected delivery failure: %s", exc)
            return DeliveryResult(
                status="failed", partner_telegram_id=partner.telegram_id
            )
