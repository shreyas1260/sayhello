"""MeChat-style /newchat chooser, Random/Guy/Girl matching, Secure Chat, Contact Profile, End Chat, Delete Messages."""

import logging
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message
from bot.handlers.profile import _default_avatar_path
from bot.keyboards import (
    BTN_CANCEL_SEARCH,
    BTN_CONTACT_PROFILE,
    BTN_DELETE_MESSAGES,
    BTN_END_CHAT,
    BTN_NEW_CHAT,
    BTN_NEXT,
    BTN_SECURE_CHAT_OFF,
    BTN_SECURE_CHAT_ON,
    CB_BROADEN_RANDOM,
    CB_END_CHAT_NO,
    CB_END_CHAT_YES,
    age_confirm_keyboard,
    chatting_keyboard,
    contact_profile_keyboard,
    end_chat_confirm_keyboard,
    main_menu_keyboard,
    new_chat_chooser_keyboard,
    searching_keyboard,
)
from database.repository import Repository
from services import MatchingService, SessionService, UserService

logger = logging.getLogger(__name__)
router = Router(name="matching")

MATCH_FOUND_TEXT = "found partner for you! Say hi 👋 🗣"


def _searching_text(same_age: bool) -> str:
    sa_line = (
        "⚙️ Same Age Search: ✅ Enabled - To Disable: /off"
        if same_age
        else "⚙️ Same Age Search: 📴 Disabled - To Enable: /on"
    )
    return (
        "🔎 Searching for your anonymous contact -Random Search\n"
        "⏳ Please wait up to 2 minutes.\n"
        f"{sa_line}"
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
    if res.status == "already_chatting" and res.session:
        await message.answer(
            "💬 You are already in a chat.",
            reply_markup=chatting_keyboard(secure_chat=res.session.secure_chat),
        )
        return
    if res.status in {"waiting", "already_waiting"}:
        same_age = res.user.same_age_search if res.user else False
        await message.answer(_searching_text(same_age), reply_markup=searching_keyboard())
        return

    if res.status in {"matched", "matched_fallback"} and res.partner and res.session:
        kb = chatting_keyboard(secure_chat=res.session.secure_chat)
        try:
            await bot.send_message(
                chat_id=res.partner.telegram_id,
                text=MATCH_FOUND_TEXT,
                reply_markup=kb,
            )
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            logger.warning("Matched partner unreachable: %s", exc)
            await session_service.stop_chat(telegram_id, reason="partner_unreachable")
            await _start_search(
                message, bot, telegram_id, matching_service, session_service, user_service
            )
            return

        if res.status == "matched_fallback":
            await message.answer(
                "ℹ️ No matching gender is active right now — connected you with an available stranger instead!\n\n"
                f"{MATCH_FOUND_TEXT}",
                reply_markup=kb,
            )
        else:
            await message.answer(MATCH_FOUND_TEXT, reply_markup=kb)


@router.message(Command("online"))
async def cmd_online(message: Message, repo: Repository) -> None:
    active_15m, in_chat, waiting = await repo.get_live_activity_counts()
    await message.answer(
        f"🟢 Active (15m): {active_15m}  •  💬 In chat: {in_chat}  •  🔎 Waiting: {waiting}"
    )


@router.message(Command("newchat"))
@router.message(F.text == BTN_NEW_CHAT)
async def on_new_chat(
    message: Message,
    repo: Repository,
    user_service: UserService,
    session_service: SessionService,
) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start and confirm 18+ first.")
        return
    active = await session_service.get_active_partner(message.from_user.id)
    if active:
        _, _, session = active
        await message.answer(
            "💬 You are already in an active chat.",
            reply_markup=chatting_keyboard(secure_chat=session.secure_chat),
        )
        return
    active_15m, in_chat, waiting = await repo.get_live_activity_counts()
    await message.answer(
        "Choose who you want to chat with\n\n"
        f"🟢 Active (15m): {active_15m}  •  💬 In chat: {in_chat}  •  🔎 Waiting: {waiting}",
        reply_markup=new_chat_chooser_keyboard(),
    )


@router.callback_query(F.data.startswith("mc_match:"))
async def cb_choose_match_mode(
    callback: CallbackQuery,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        return
    pref = callback.data.split(":", 1)[1]
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Please send /start first.", show_alert=True)
        return
    if pref == "random":
        await user_service.update_preferences(
            user.id, preferred_gender="any", matching_mode="random"
        )
    else:
        await user_service.update_preferences(
            user.id, preferred_gender=pref, matching_mode="preferences"
        )
    await callback.answer()
    await _start_search(
        callback.message,
        bot,
        callback.from_user.id,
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


@router.message(F.text.in_({BTN_SECURE_CHAT_OFF, BTN_SECURE_CHAT_ON}))
async def on_toggle_secure_chat(
    message: Message, session_service: SessionService
) -> None:
    if not message.from_user:
        return
    new_state = await session_service.toggle_secure_chat(message.from_user.id)
    if new_state is None:
        await message.answer("You are not in an active chat.", reply_markup=main_menu_keyboard())
        return
    if new_state:
        await message.answer(
            "🤖 Chat Notice 👇\n"
            "✅ Private chat activated! - When activated, your sent media will no longer "
            "have the ability to be forwarded, screenshot, or saved by contact!",
            reply_markup=chatting_keyboard(secure_chat=True),
        )
    else:
        await message.answer(
            "🤖 Chat Notice 👇\n🔓 Private chat deactivated.",
            reply_markup=chatting_keyboard(secure_chat=False),
        )


@router.message(F.text == BTN_CONTACT_PROFILE)
async def on_contact_profile(
    message: Message, bot: Bot, session_service: SessionService
) -> None:
    if not message.from_user:
        return
    active = await session_service.get_active_partner(message.from_user.id)
    if not active:
        await message.answer("You are not in an active chat.", reply_markup=main_menu_keyboard())
        return
    _, partner, _ = active
    city = partner.country if partner.country != "unspecified" else "❓"
    age = partner.age if partner.age is not None else "❓"
    card_text = (
        f"Name: {partner.nickname}\n"
        f"Age: {age}\n"
        f"City: {city}\n"
        "Online(Chatting 🗣)\n"
        f"🆔 /user_{partner.id}"
    )
    kb = contact_profile_keyboard(partner.id, partner.likes_count)
    if partner.photo_file_id:
        await message.answer_photo(photo=partner.photo_file_id, caption=card_text, reply_markup=kb)
    else:
        default_img = _default_avatar_path(partner.gender)
        if default_img:
            await message.answer_photo(photo=FSInputFile(default_img), caption=card_text, reply_markup=kb)
        else:
            await message.answer(f"[No Photo]\n\n{card_text}", reply_markup=kb)

    if partner.profile_view_alarm:
        try:
            await bot.send_message(
                chat_id=partner.telegram_id,
                text="👀 Your chat partner viewed your profile in the «Say Hello» bot!",
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass


@router.message(F.text == BTN_DELETE_MESSAGES)
async def on_delete_messages_btn(
    message: Message, session_service: SessionService
) -> None:
    if not message.from_user:
        return
    active = await session_service.get_active_partner(message.from_user.id)
    if not active:
        await message.answer("You are not in an active chat.", reply_markup=main_menu_keyboard())
        return
    _, partner, _ = active
    await message.answer(
        f"To delete all messages from your chat and messages sent by you from contact's chat, "
        f"tap /delet_messages_{partner.id} or type deleteall."
    )


@router.message(F.text.startswith("/delet_messages_"))
async def cmd_delete_messages_after_chat(
    message: Message, bot: Bot, repo: Repository, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    raw_id = message.text.split("@", 1)[0].replace("/delet_messages_", "", 1).strip()
    if not raw_id.isdigit():
        return
    partner_id = int(raw_id)
    user = await user_service.get_user(message.from_user.id)
    partner = await repo.get_user_by_id(partner_id)
    if not user or not partner:
        return
    msgs = await repo.get_recent_session_messages_for_partner(user.id, partner.id)
    deleted_partner = 0
    for m in msgs:
        try:
            await bot.delete_message(chat_id=partner.telegram_id, message_id=m.receiver_message_id)
            deleted_partner += 1
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
        try:
            await bot.delete_message(chat_id=user.telegram_id, message_id=m.sender_message_id)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    await message.answer(
        f"🗑 Deleted {deleted_partner} of your sent messages from both chats."
    )


@router.message(F.text == BTN_END_CHAT)
async def on_end_chat_direct(
    message: Message,
    bot: Bot,
    matching_service: MatchingService,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not message.from_user:
        return
    me = await user_service.get_user(message.from_user.id)
    stop_res = await session_service.stop_chat(message.from_user.id, reason="stopped")
    if not stop_res.ended:
        removed = await matching_service.cancel_search(message.from_user.id)
        txt = "❌ Search cancelled." if removed else "You are not in an active chat."
        await message.answer(txt, reply_markup=main_menu_keyboard())
        return

    if stop_res.partner and me:
        try:
            await bot.send_message(
                chat_id=stop_res.partner.telegram_id,
                text=(
                    f"User /user_{me.id} has left the chat.\n"
                    f"💬 /newchat\n"
                    f"🗑 You can delete messages you sent within 30 minutes after the chat ends. "
                    f"/delet_messages_{me.id}"
                ),
                reply_markup=main_menu_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass

        await message.answer(
            f"You left the chat with /user_{stop_res.partner.id}\n"
            f"💬 /newchat\n"
            f"🗑 You can delete messages you sent within 30 minutes after the chat ends. "
            f"/delet_messages_{stop_res.partner.id}",
            reply_markup=main_menu_keyboard(),
        )
        await message.answer(
            "Choose who you want to chat with",
            reply_markup=new_chat_chooser_keyboard(),
        )


@router.callback_query(F.data == CB_END_CHAT_NO)
async def cb_end_chat_continue(callback: CallbackQuery) -> None:
    await callback.answer("Continuing chat!")


@router.callback_query(F.data == CB_END_CHAT_YES)
async def cb_end_chat_confirm(
    callback: CallbackQuery,
    bot: Bot,
    session_service: SessionService,
    user_service: UserService,
) -> None:
    if not callback.from_user or not callback.message:
        return
    me = await user_service.get_user(callback.from_user.id)
    stop_res = await session_service.stop_chat(callback.from_user.id, reason="stopped")
    await callback.answer()
    if not stop_res.ended or not me:
        await callback.message.answer("Chat already ended.", reply_markup=main_menu_keyboard())
        return

    if stop_res.partner:
        try:
            await bot.send_message(
                chat_id=stop_res.partner.telegram_id,
                text=(
                    f"User /user_{me.id} has left the chat.\n"
                    f"💬 /newchat\n"
                    f"🗑 You can delete messages you sent within 30 minutes after the chat ends. "
                    f"/delet_messages_{me.id}"
                ),
                reply_markup=main_menu_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass

        await callback.message.answer(
            f"You left the chat with /user_{stop_res.partner.id}\n"
            f"💬 /newchat\n"
            f"🗑 You can delete messages you sent within 30 minutes after the chat ends. "
            f"/delet_messages_{stop_res.partner.id}",
            reply_markup=main_menu_keyboard(),
        )
        await callback.message.answer(
            "Choose who you want to chat with",
            reply_markup=new_chat_chooser_keyboard(),
        )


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
    me = await user_service.get_user(message.from_user.id)
    stop_res = await session_service.stop_chat(message.from_user.id, reason="next")
    if stop_res.ended and stop_res.partner and me:
        try:
            await bot.send_message(
                chat_id=stop_res.partner.telegram_id,
                text=f"User /user_{me.id} has left the chat. 💬 /newchat",
                reply_markup=main_menu_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    await _start_search(
        message, bot, message.from_user.id, matching_service, session_service, user_service
    )
