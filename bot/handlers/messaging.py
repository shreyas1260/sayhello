"""Anonymous text and media relay handler, including in-chat deleteall."""

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message
from bot.keyboards import main_menu_keyboard, searching_keyboard
from database.repository import Repository
from services import MessagingService, SessionService

router = Router(name="messaging")


@router.message()
async def on_chat_message(
    message: Message,
    repo: Repository,
    session_service: SessionService,
    messaging_service: MessagingService,
) -> None:
    if not message.from_user:
        return
    if message.text and len(message.text) > 4096:
        await message.answer("⚠️ Message is too long (max 4096 characters).")
        return

    if message.text and message.text.strip().lower() == "deleteall":
        active = await session_service.get_active_partner(message.from_user.id)
        if active:
            user, partner, session = active
            msgs = await repo.get_relayed_messages_for_deletion(
                session.id, user.id, limit=100
            )
            deleted = 0
            for m in msgs:
                for cid, mid in (
                    (user.telegram_id, m.sender_message_id),
                    (partner.telegram_id, m.receiver_message_id),
                ):
                    try:
                        await message.bot.delete_message(chat_id=cid, message_id=mid)
                        deleted += 1
                    except (TelegramForbiddenError, TelegramBadRequest):
                        pass
            await message.answer(f"🗑 Deleted {len(msgs)} sent messages from both sides.")
            return

    result = await messaging_service.deliver_message(message.bot, message)

    if result.status == "delivered":
        return
    if result.status == "blocked_by_moderation":
        await message.answer(f"⚠️ {result.detail}")
        return
    if result.status == "unsupported_media":
        await message.answer(f"ℹ️ {result.detail}")
        return
    if result.status == "partner_unreachable":
        await message.answer(
            "👋 Your partner disconnected or blocked the bot. Chat ended.",
            reply_markup=main_menu_keyboard(),
        )
        return
    if result.status == "failed":
        await message.answer("⚠️ Failed to deliver message. Please try again.")
        return

    user = await repo.get_user_by_telegram_id(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start and confirm your age first.")
        return
    if await repo.is_in_queue(user.id):
        await message.answer(
            "🔎 Searching for your anonymous contact... Tap ❌ Cancel to stop.",
            reply_markup=searching_keyboard(),
        )
        return
    await message.answer(
        "Hmm… I didn't quite get that 🤔\nWelcome to Say Hello — Choose from the menu below /newchat",
        reply_markup=main_menu_keyboard(),
    )
