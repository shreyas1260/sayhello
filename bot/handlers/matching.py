"""Matchmaking, Cancel Search, Broaden Filters, Next, and Stop handlers."""

import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message
from bot.keyboards import (
    BTN_CANCEL_SEARCH,
    BTN_FIND_SOMEONE,
    BTN_NEXT,
    BTN_STOP,
    CB_BROADEN_RANDOM,
    age_confirm_keyboard,
    broaden_inline_keyboard,
    chatting_keyboard,
    main_menu_keyboard,
    searching_keyboard,
)
from services import MatchingService, SessionService, UserService

logger = logging.getLogger(__name__)
router = Router(name="matching")

SEARCHING_TEXT = "🔎 Searching for someone...\n\nPlease wait while we find you a stranger."
MATCH_FOUND_TEXT = (
    "🎉 Stranger found!\n\n"
    "You are now connected.\n\n"
    "Say hello and start chatting."
)


async def _start_search(
    message: Message,
    bot: Bot,
    telegram_id: int,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    res = await matching_service.find_match(telegram_id)

    if res.status == "maintenance":
        await message.answer(
            "🛠 Say Hello is briefly in maintenance mode. Please try again soon.",
            reply_markup=main_menu_keyboard(),
        )
        return
    if res.status == "not_registered":
        await message.answer("Please send /start first to register.")
        return
    if res.status == "banned":
        await message.answer("🚫 Your account is restricted. Use /appeal if needed.")
        return
    if res.status == "age_unconfirmed":
        await message.answer(
            "Please confirm you are 18+ before searching:",
            reply_markup=age_confirm_keyboard(),
        )
        return
    if res.status == "already_chatting":
        await message.answer(
            "💬 You are already in a chat. Tap ⏭ Next or 🛑 Stop.",
            reply_markup=chatting_keyboard(),
        )
        return
    if res.status in {"waiting", "already_waiting"}:
        await message.answer(SEARCHING_TEXT, reply_markup=searching_keyboard())
        if res.user:
            prefs = await user_service.get_preferences(res.user.id)
            if prefs.matching_mode == "preferences":
                await message.answer(
                    "Using preference filters. You can broaden to random matching anytime:",
                    reply_markup=broaden_inline_keyboard(),
                )
        return

    if res.status == "matched" and res.partner:
        try:
            await bot.send_message(
                chat_id=res.partner.telegram_id,
                text=MATCH_FOUND_TEXT,
                reply_markup=chatting_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            logger.warning("Matched partner unreachable: %s", exc)
            await session_service.stop_chat(telegram_id, reason="partner_unreachable")
            await _start_search(
                message, bot, telegram_id, matching_service, session_service, user_service
            )
            return

        await message.answer(MATCH_FOUND_TEXT, reply_markup=chatting_keyboard())


async def _notify_partner_left(bot: Bot, partner_telegram_id: int, text: str) -> None:
    try:
        await bot.send_message(
            chat_id=partner_telegram_id,
            text=text,
            reply_markup=main_menu_keyboard(),
        )
    except (TelegramForbiddenError, TelegramBadRequest) as exc:
        logger.info("Could not notify former partner %s: %s", partner_telegram_id, exc)


@router.message(F.text == BTN_FIND_SOMEONE)
async def on_find_someone(
    message: Message,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not message.from_user:
        return
    await _start_search(
        message,
        bot,
        message.from_user.id,
        matching_service,
        session_service,
        user_service,
    )


@router.callback_query(F.data == CB_BROADEN_RANDOM)
async def on_broaden_random(
    callback: CallbackQuery,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    await user_service.update_preferences(user.id, matching_mode="random")
    await matching_service.cancel_search(callback.from_user.id)
    await callback.answer("Switched to Random matching!")
    await _start_search(
        callback.message,
        bot,
        callback.from_user.id,
        matching_service,
        session_service,
        user_service,
    )


@router.message(F.text == BTN_CANCEL_SEARCH)
async def on_cancel_search(
    message: Message, matching_service: MatchingService
) -> None:
    if not message.from_user:
        return
    removed = await matching_service.cancel_search(message.from_user.id)
    txt = "❌ Search cancelled." if removed else "You were not in the queue."
    await message.answer(txt, reply_markup=main_menu_keyboard())


@router.message(F.text == BTN_NEXT)
async def on_next(
    message: Message,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not message.from_user:
        return
    stop_res = await session_service.stop_chat(message.from_user.id, reason="next")
    if stop_res.ended and stop_res.partner:
        await _notify_partner_left(
            bot,
            stop_res.partner.telegram_id,
            "👋 Your partner disconnected.",
        )
    await _start_search(
        message,
        bot,
        message.from_user.id,
        matching_service,
        session_service,
        user_service,
    )


@router.message(F.text == BTN_STOP)
async def on_stop(
    message: Message,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
) -> None:
    if not message.from_user:
        return
    stop_res = await session_service.stop_chat(message.from_user.id, reason="stopped")
    if stop_res.ended:
        if stop_res.partner:
            await _notify_partner_left(
                bot,
                stop_res.partner.telegram_id,
                "👋 Your partner ended the chat.",
            )
        await message.answer("🛑 Chat ended.", reply_markup=main_menu_keyboard())
        return
    removed = await matching_service.cancel_search(message.from_user.id)
    txt = "❌ Search cancelled." if removed else "You are not in an active chat."
    await message.answer(txt, reply_markup=main_menu_keyboard())
