"""/start, Help, Rules, and /appeal handlers."""

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from bot.keyboards import (
    BTN_HELP,
    BTN_RULES,
    age_confirm_keyboard,
    chatting_keyboard,
    main_menu_keyboard,
)
from bot.states import AppealState
from core.security import sanitize_text
from database.repository import Repository
from services import SessionService, UserService, notify_admins

router = Router(name="start")

WELCOME_TEXT = (
    "Welcome to Say Hello!\n\n"
    "Meet someone new. Start a conversation. Stay anonymous.\n\n"
    "Tap 🔍 Find Someone below when you're ready."
)

PRIVACY_AND_AGE_TEXT = (
    "Welcome to Say Hello!\n\n"
    "Before you start:\n"
    "• You must confirm you are at least 18 years old (self-attestation).\n"
    "• Your Telegram ID is kept private and never shown to strangers.\n"
    "• Note: Anonymous chat hides your identity from partners, but Telegram "
    "and the platform operator process technical account/routing metadata (chats are not end-to-end encrypted).\n\n"
    "Tap below to confirm and continue:"
)

RULES_TEXT = (
    "📜 Community Rules\n\n"
    "1. You must be 18+ to use Say Hello.\n"
    "2. No harassment, threats, hate speech, or non-consensual content.\n"
    "3. No spam, scams, phishing links, or impersonation.\n"
    "4. Respect your partner—use ⏭ Next or 🛑 Stop anytime.\n"
    "5. Use 🚩 Report if someone breaks these rules."
)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    session_service: SessionService,
) -> None:
    if not message.from_user:
        return
    await state.clear()
    user, _ = await user_service.register_or_get(message.from_user.id)
    if user.account_status == "banned":
        await message.answer(
            "🚫 Your account is currently restricted.\n"
            "You can submit an appeal using /appeal."
        )
        return
    if not user.age_confirmed:
        await message.answer(
            PRIVACY_AND_AGE_TEXT, reply_markup=age_confirm_keyboard()
        )
        return

    active = await session_service.get_active_partner(message.from_user.id)
    if active:
        await message.answer(
            "💬 You are currently in an active chat.",
            reply_markup=chatting_keyboard(),
        )
        return

    await message.answer(
        f"{WELCOME_TEXT}\n\nStatus: Registered (#{user.id})",
        reply_markup=main_menu_keyboard(),
    )


@router.message(F.text == BTN_HELP)
async def on_help(message: Message) -> None:
    await message.answer(
        "ℹ️ Say Hello Help\n\n"
        "• 🔍 Find Someone — Match with a stranger.\n"
        "• ⚙️ Settings — Set optional gender/country/interest filters.\n"
        "• 👤 My Profile — View, edit, or delete your profile.\n"
        "• ⏭ Next / 🛑 Stop — Switch partners or leave chat.\n"
        "• 🚩 Report — Report or block a stranger.",
        reply_markup=main_menu_keyboard(),
    )


@router.message(F.text == BTN_RULES)
async def on_rules(message: Message) -> None:
    await message.answer(RULES_TEXT, reply_markup=main_menu_keyboard())


@router.message(Command("appeal"))
async def cmd_appeal(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or user.account_status != "banned":
        await message.answer("Your account is not restricted.")
        return
    await state.set_state(AppealState.waiting_appeal_text)
    await message.answer("Please send a short message explaining your appeal:")


@router.message(AppealState.waiting_appeal_text)
async def on_appeal_text(
    message: Message,
    state: FSMContext,
    repo: Repository,
    user_service: UserService,
    admin_ids: frozenset[int],
) -> None:
    if not message.from_user or not message.text:
        return
    user = await user_service.get_user(message.from_user.id)
    await state.clear()
    if not user:
        return
    reason = sanitize_text(message.text, 300)
    await repo.log_moderation_action(user.id, 0, "appeal_submitted", reason)
    await notify_admins(
        message.bot,
        admin_ids,
        f"📩 Ban appeal from user #{user.id}: {reason}",
    )
    await message.answer("Your appeal has been submitted for admin review.")
