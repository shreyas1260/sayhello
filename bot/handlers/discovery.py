"""Browse People, Nearby People, and Contact Card actions (Like, DM, Chat Request, Add Contact, Block, Report)."""

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from bot.keyboards import (
    BTN_BROWSE_PEOPLE,
    BTN_NEARBY_PEOPLE,
    browse_categories_keyboard,
    chatting_keyboard,
    contact_profile_keyboard,
    main_menu_keyboard,
    nearby_gender_keyboard,
    report_reasons_keyboard,
)
from bot.states import DirectMessageState
from core.security import sanitize_text
from database.repository import Repository
from services import SessionService, UserService

router = Router(name="discovery")


@router.message(F.text == BTN_BROWSE_PEOPLE)
async def on_browse_people(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start first.")
        return
    await message.answer("👥 Browse People:", reply_markup=browse_categories_keyboard())


@router.callback_query(F.data.startswith("browse:"))
async def cb_browse_category(
    callback: CallbackQuery, repo: Repository, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return
    cat = callback.data.split(":", 1)[1]
    viewer = await user_service.get_user(callback.from_user.id)
    if not viewer:
        return
    users = await repo.browse_users(viewer.id, category=cat, limit=10)
    await callback.answer()
    if not users:
        await callback.message.answer("No users found in this category right now.")
        return
    lines = [f"📋 {cat.title()} People:"]
    for u in users:
        age = u.age if u.age is not None else "?"
        city = u.country if u.country != "unspecified" else "?"
        lines.append(f"• {u.nickname} ({age}) — {city} — ❤️ {u.likes_count} — /user_{u.id}")
    await callback.message.answer("\n".join(lines))


@router.message(F.text == BTN_NEARBY_PEOPLE)
async def on_nearby_people(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start first.")
        return
    if user.latitude is None or user.longitude is None:
        await message.answer(
            "Location not set yet. Use /profile → Edit Profile Information → Change Location."
        )
        return
    await message.answer("📍 Nearby People:", reply_markup=nearby_gender_keyboard())


@router.callback_query(F.data.startswith("nearby:"))
async def cb_nearby_filter(
    callback: CallbackQuery, repo: Repository, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return
    g_filter = callback.data.split(":", 1)[1]
    viewer = await user_service.get_user(callback.from_user.id)
    if not viewer:
        return
    results = await repo.nearby_users(viewer, gender_filter=g_filter, limit=10)
    await callback.answer()
    if not results:
        await callback.message.answer("No nearby users found with location enabled.")
        return
    lines = ["📍 Nearby People:"]
    for u, dist_km in results:
        age = u.age if u.age is not None else "?"
        lines.append(f"• {u.nickname} ({age}) — ~{dist_km} km away — /user_{u.id}")
    await callback.message.answer("\n".join(lines))


@router.callback_query(F.data.startswith("cact:"))
async def cb_contact_action(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    repo: Repository,
    user_service: UserService,
    session_service: SessionService,
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return
    _, action, raw_target_id = callback.data.split(":", 2)
    target_id = int(raw_target_id)
    me = await user_service.get_user(callback.from_user.id)
    target = await repo.get_user_by_id(target_id)
    if not me or not target:
        await callback.answer("User not found.", show_alert=True)
        return

    if action == "like":
        if not target.like_active:
            await callback.answer("This user has disabled likes.", show_alert=True)
            return
        liked_now, new_cnt = await repo.toggle_like(me.id, target.id)
        await callback.answer("Liked! ♥️" if liked_now else "Like removed.")
        if liked_now and target.profile_like_alarm:
            try:
                await bot.send_message(
                    chat_id=target.telegram_id,
                    text=f"♥️ /user_{me.id} liked your profile!",
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
        try:
            await callback.message.edit_reply_markup(
                reply_markup=contact_profile_keyboard(target.id, new_cnt)
            )
        except TelegramBadRequest:
            pass
        return

    if action == "add":
        await repo.add_contact(me.id, target.id)
        await callback.answer("Added to Contacts! ➕")
        return

    if action == "block":
        await repo.block_user(me.id, target.id)
        stop_res = await session_service.stop_chat(callback.from_user.id, reason="blocked")
        await callback.answer("User blocked. 🔒")
        if stop_res.ended and stop_res.partner:
            try:
                await bot.send_message(
                    chat_id=stop_res.partner.telegram_id,
                    text="👋 Your partner ended the chat.",
                    reply_markup=main_menu_keyboard(),
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
        await callback.message.answer(
            "🔒 User blocked. You will not match again.",
            reply_markup=main_menu_keyboard(),
        )
        return

    if action == "report":
        await callback.answer()
        await callback.message.answer(
            "🚩 Select a report category:", reply_markup=report_reasons_keyboard()
        )
        return

    if action == "dm":
        await state.set_state(DirectMessageState.waiting_dm_text)
        await state.update_data(dm_target_tg=target.telegram_id, dm_target_id=target.id)
        await callback.answer()
        await callback.message.answer(
            f"💌 Send your Direct Message to /user_{target.id} (max 200 chars):"
        )
        return

    if action == "req":
        await callback.answer("Chat request sent!")
        try:
            await bot.send_message(
                chat_id=target.telegram_id,
                text=f"💬 /user_{me.id} sent you a chat request! Tap /newchat to connect.",
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass


@router.message(DirectMessageState.waiting_dm_text)
async def on_dm_text(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    data = await state.get_data()
    await state.clear()
    target_tg = data.get("dm_target_tg")
    me = await user_service.get_user(message.from_user.id)
    if not target_tg or not me:
        return
    text = sanitize_text(message.text, 200)
    try:
        await message.bot.send_message(
            chat_id=target_tg,
            text=f"💌 Direct Message from /user_{me.id}:\n\n{text}",
        )
        await message.answer("✅ Direct Message delivered!")
    except (TelegramForbiddenError, TelegramBadRequest):
        await message.answer("⚠️ Could not deliver Direct Message.")
