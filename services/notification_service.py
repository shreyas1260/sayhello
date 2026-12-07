"""Notification helpers (admin report alerts, partner disconnect notices)."""

import logging
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

logger = logging.getLogger(__name__)


async def notify_admins(
    bot: Bot, admin_ids: frozenset[int], text: str
) -> None:
    for admin_id in admin_ids:
        try:
            await bot.send_message(chat_id=admin_id, text=text)
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            logger.warning("Could not notify admin %s: %s", admin_id, exc)
