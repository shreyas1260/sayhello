"""Anonymous text and media relay handler."""

from aiogram import Router
from aiogram.types import Message
from bot.keyboards import main_menu_keyboard, searching_keyboard
from database.repository import Repository
from services import MessagingService

router = Router(name="messaging")


@router.message()
async def on_chat_message(
    message: Message,
    repo: Repository,
    messaging_service: MessagingService,
) -> None:
    if not message.from_user:
        return
    if message.text and len(message.text) > 4096:
        await message.answer("⚠️ Message is too long (max 4096 characters).")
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
            "🔎 Still searching for someone... Please wait or tap ❌ Cancel Search.",
            reply_markup=searching_keyboard(),
        )
        return
    await message.answer(
        "💬 You are not in a chat. Tap 🔍 Find Someone to meet a stranger.",
        reply_markup=main_menu_keyboard(),
    )
