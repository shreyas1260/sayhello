"""/start (with referral & /link_anon deep links), /id, /on, /off, /link, /credit, /help, /rules, /appeal."""

import re
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from bot.keyboards import (
    BTN_HELP,
    BTN_RULES,
    age_confirm_keyboard,
    age_grid_keyboard,
    chatting_keyboard,
    main_menu_keyboard,
    onboarding_gender_keyboard,
)
from bot.states import AppealState, DirectMessageState, OnboardingState
from core.security import sanitize_text
from database.repository import Repository
from services import SessionService, UserService, notify_admins

router = Router(name="start")

WELCOME_TEXT = "Welcome to Say Hello — Choose from the menu below /newchat"

PRIVACY_AND_AGE_TEXT = (
    "Welcome to Say Hello!\n\n"
    "Before you start:\n"
    "• Your Telegram name, username, phone, GPS, and Telegram photo are never shown to strangers.\n"
    "• Only your in-bot profile is visible.\n\n"
    "Tap below to accept the rules and continue:"
)

RULES_TEXT = (
    "📜 Community Rules\n\n"
    "1. Be respectful to everyone on Say Hello.\n"
    "2. No advertising, spam, scams, or phishing links.\n"
    "3. No harassment, threats, hate speech, or explicit/inappropriate content.\n"
    "4. No sharing phone numbers or personal info, no false gender info, and no impersonating admins."
)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    repo: Repository,
    user_service: UserService,
    session_service: SessionService,
) -> None:
    if not message.from_user:
        return
    await state.clear()
    user, created = await user_service.register_or_get(message.from_user.id)
    if user.account_status == "banned":
        await message.answer(
            "🚫 Your account is currently restricted.\nUse /appeal to submit an appeal."
        )
        return

    # Handle deep link arguments (/start inv_123 or /start sc-xxxx)
    args = message.text.split(maxsplit=1)[1].strip() if message.text and " " in message.text else ""
    if args.startswith("sc-"):
        code = args[3:]
        target = await repo.get_user_by_anon_code(code)
        if target and target.id != user.id:
            await state.set_state(DirectMessageState.waiting_anon_link_msg)
            await state.update_data(anon_target_tg=target.telegram_id)
            await message.answer(
                f"✉️ Send an anonymous message to /user_{target.id} (max 200 chars):"
            )
            return

    if not user.age_confirmed:
        await user_service.confirm_age(message.from_user.id)

    active = await session_service.get_active_partner(message.from_user.id)
    if active:
        _, _, session = active
        await message.answer(
            "💬 You are currently in an active chat.",
            reply_markup=chatting_keyboard(secure_chat=session.secure_chat),
        )
        return

    # 3-step onboarding for new users (Gender -> Age -> Name)
    if user.gender == "unspecified":
        await state.set_state(OnboardingState.waiting_gender)
        await message.answer(
            "👋 Hey! Welcome to Say Hello — so glad you're here! 😊\n\n"
            "With Say Hello you can:\n\n"
            "• Discover people near you\n"
            "• Jump into anonymous chats 🎲\n"
            "• Make new friends and chat freely 💬\n\n"
            "To get started, just let us know — are you a Guy or a Girl? 👇",
            reply_markup=onboarding_gender_keyboard(),
        )
        return

    await message.answer(WELCOME_TEXT, reply_markup=main_menu_keyboard())


_ONBOARD_LINK_RE = re.compile(r"(https?://|t\.me/|@)", re.IGNORECASE)


@router.message(OnboardingState.waiting_gender)
async def on_onboard_gender(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    txt = message.text.lower()
    if "girl" in txt or "female" in txt:
        gender = "female"
    elif "guy" in txt or "male" in txt:
        gender = "male"
    else:
        await message.answer(
            "❓ Please select your gender 👇",
            reply_markup=onboarding_gender_keyboard(),
        )
        return
    await user_service.update_profile(message.from_user.id, gender=gender)
    await state.set_state(OnboardingState.waiting_age)
    await message.answer(
        "👣 Step 2 of 3\n\n• Select your age from the list below 👇 or type it yourself",
        reply_markup=age_grid_keyboard(),
    )


@router.message(OnboardingState.waiting_age)
async def on_onboard_age(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    raw = message.text.strip()
    if not raw.isdigit() or not (1 <= int(raw) <= 120):
        await message.answer("Please select or type a valid age number (1–120):")
        return
    await user_service.update_profile(message.from_user.id, age=int(raw))
    await state.set_state(OnboardingState.waiting_name)
    await message.answer("👣 Step 3 of 3\n\nWhat's your name? Please type it below:")


@router.message(OnboardingState.waiting_name)
async def on_onboard_name(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    if _ONBOARD_LINK_RE.search(message.text):
        await message.answer("Links and @usernames are not allowed. What's your name?")
        return
    await user_service.update_profile(message.from_user.id, nickname=message.text)
    await state.clear()
    await message.answer(
        f"✏️ Name changed successfully ☑\n👋 {WELCOME_TEXT}",
        reply_markup=main_menu_keyboard(),
    )


@router.message(DirectMessageState.waiting_anon_link_msg)
async def on_anon_link_msg(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    data = await state.get_data()
    await state.clear()
    target_tg = data.get("anon_target_tg")
    if not target_tg:
        return
    text = sanitize_text(message.text, 200)
    try:
        await message.bot.send_message(
            chat_id=target_tg,
            text=f"💌 Anonymous message via your link:\n\n{text}",
        )
        await message.answer("✅ Anonymous message sent!", reply_markup=main_menu_keyboard())
    except Exception:
        await message.answer("⚠️ Could not deliver message.", reply_markup=main_menu_keyboard())


@router.message(Command("id"))
async def cmd_id(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user:
        await message.answer("Please send /start first.")
        return
    await message.answer(f"Your in-bot ID: /user_{user.id}")


@router.message(Command("on"))
async def cmd_same_age_on(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    await user_service.update_profile(message.from_user.id, same_age_search=True)
    await message.answer("⚙️ Same Age Search: ✅ Enabled (matches within ±5 years). Use /off to disable.")


@router.message(Command("off"))
async def cmd_same_age_off(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    await user_service.update_profile(message.from_user.id, same_age_search=False)
    await message.answer("⚙️ Same Age Search: 📴 Disabled (no age limit). Use /on to enable.")


@router.message(Command("link"))
async def cmd_link(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user:
        await message.answer("Please send /start first.")
        return
    me = await message.bot.get_me()
    await message.answer(
        f"🔗 Invite friends to Say Hello:\nhttps://t.me/{me.username}?start=inv_{user.id}"
    )


@router.message(Command("link_anon"))
async def cmd_link_anon(
    message: Message, repo: Repository, user_service: UserService
) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user:
        await message.answer("Please send /start first.")
        return
    code = await repo.get_or_create_anon_link(user.id)
    me = await message.bot.get_me()
    await message.answer(
        f"✉️ Your anonymous-message link:\nhttps://t.me/{me.username}?start=sc-{code}\n\n"
        "Anyone with this link can send you an anonymous message through Say Hello."
    )


@router.message(Command("credit"))
async def cmd_credit(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user:
        await message.answer("Please send /start first.")
        return
    await message.answer(
        f"🪙 Your current Coins: {user.coins}\n\n"
        "All chats and matching modes on Say Hello are currently free!\n"
        "Complete your profile (+5 Coins) or invite friends via /link."
    )


@router.message(Command("help"))
@router.message(F.text == BTN_HELP)
async def on_help(message: Message) -> None:
    await message.answer(
        "ℹ️ Say Hello — Usage Guide\n\n"
        "• /start — Main menu\n"
        "• /newchat — Start a new anonymous chat\n"
        "• /profile — View & edit your in-bot profile\n"
        "• /id — Show your /user_XXXX ID\n"
        "• /on / /off — Toggle Same-Age Search\n"
        "• /link — Your invite link\n"
        "• /link_anon — Your anonymous message link\n"
        "• /credit — Your coin balance\n"
        "• /rules — Community rules\n\n"
        "Inside a chat: use 🔐 Secure Chat 🔐, ◻ 👤 Contact Profile, End Chat, or 🗑 Delete Messages (or type deleteall).",
        reply_markup=main_menu_keyboard(),
    )


@router.message(Command("rules"))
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
