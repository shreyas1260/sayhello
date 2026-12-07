"""MeChat-style /profile card, 5-field Edit Profile, Likers, Contacts, Blocked, and Advanced Settings."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from bot.keyboards import (
    BTN_BACK,
    BTN_MY_PROFILE,
    CB_ADV_LIKE_ALARM,
    CB_ADV_SILENT,
    CB_ADV_VIEW_ALARM,
    CB_DELETE_CONFIRM,
    CB_DELETE_PROFILE,
    CB_EDIT_AGE,
    CB_EDIT_COUNTRY,
    CB_EDIT_GENDER,
    CB_EDIT_NICKNAME,
    CB_EDIT_PHOTO,
    CB_PROFILE_ADV,
    CB_PROFILE_BLOCKED,
    CB_PROFILE_COMPLETE,
    CB_PROFILE_CONTACTS,
    CB_PROFILE_EDIT,
    CB_PROFILE_LIKERS,
    CB_PROFILE_LIKE_TOGGLE,
    advanced_settings_keyboard,
    alarms_keyboard,
    back_keyboard,
    edit_profile_keyboard,
    gender_choice_keyboard,
    location_keyboard,
    main_menu_keyboard,
    profile_card_keyboard,
)
from bot.states import ProfileEditState
from database.repository import Repository, _is_profile_complete
from services import UserService

router = Router(name="profile")
_LINK_OR_USER_RE = re.compile(r"(https?://|t\.me/|@)", re.IGNORECASE)
_ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"


def _default_avatar_path(gender: str) -> Path | None:
    if gender == "male":
        p = _ASSETS_DIR / "avatar_guy.jpg"
        return p if p.exists() else None
    if gender == "female":
        p = _ASSETS_DIR / "avatar_girl.jpg"
        return p if p.exists() else None
    return None


def _format_profile_card(user) -> str:
    icon = "👩" if user.gender == "female" else ("🧑" if user.gender == "male" else "👤")
    city = user.country if user.country != "unspecified" else "Not set by you"
    return (
        f"{icon} {user.nickname}\n"
        f"• Age: {user.age if user.age is not None else 'Not set'}\n"
        f"• City: {city}\n"
        f"• Number of likes: {user.likes_count}\n\n"
        "Currently 👀 Online (🗣)\n\n"
        f"🆔 /user_{user.id}"
    )


async def _send_profile_card(target: Message, user) -> None:
    kb = profile_card_keyboard(user.like_active, _is_profile_complete(user))
    caption = _format_profile_card(user)
    if user.photo_file_id:
        await target.answer_photo(photo=user.photo_file_id, caption=caption, reply_markup=kb)
        return
    default_img = _default_avatar_path(user.gender)
    if default_img:
        await target.answer_photo(photo=FSInputFile(default_img), caption=caption, reply_markup=kb)
        return
    await target.answer(f"[No Photo]\n\n{caption}", reply_markup=kb)


@router.message(Command("profile"))
@router.message(F.text == BTN_MY_PROFILE)
async def on_my_profile(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start and complete registration first.")
        return
    await _send_profile_card(message, user)


@router.callback_query(F.data == CB_PROFILE_EDIT)
async def cb_open_edit_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "📝 Edit Profile Information:", reply_markup=edit_profile_keyboard()
        )


@router.callback_query(F.data == CB_PROFILE_COMPLETE)
async def cb_complete_profile(
    callback: CallbackQuery, state: FSMContext, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    await callback.answer()
    if user.nickname == "Stranger":
        await state.set_state(ProfileEditState.waiting_nickname)
        await callback.message.answer("Please send your name as text.", reply_markup=back_keyboard())
    elif user.gender not in {"male", "female", "other"}:
        await callback.message.answer("Please select your gender", reply_markup=gender_choice_keyboard("prof"))
    elif user.age is None:
        await state.set_state(ProfileEditState.waiting_age)
        await callback.message.answer(
            "Please send your age number. For example: 22", reply_markup=back_keyboard()
        )
    elif user.country == "unspecified":
        await state.set_state(ProfileEditState.waiting_country)
        await callback.message.answer(
            "Send your city name or share your location.", reply_markup=location_keyboard()
        )
    elif not user.photo_file_id:
        await state.set_state(ProfileEditState.waiting_photo)
        await callback.message.answer(
            "Send a photo to use as your profile picture", reply_markup=back_keyboard()
        )


@router.callback_query(F.data == CB_EDIT_NICKNAME)
async def cb_edit_nick(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_nickname)
    await callback.answer()
    if callback.message:
        await callback.message.answer("Please send your name as text.", reply_markup=back_keyboard())


@router.message(ProfileEditState.waiting_nickname)
async def on_new_nickname(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    if message.text == BTN_BACK:
        await state.clear()
        await message.answer("Cancelled.", reply_markup=main_menu_keyboard())
        return
    if _LINK_OR_USER_RE.search(message.text):
        await message.answer("Links and @usernames are not allowed in your name. Try again:")
        return
    await state.clear()
    user = await user_service.update_profile(message.from_user.id, nickname=message.text)
    if user:
        await message.answer("Name updated!", reply_markup=main_menu_keyboard())
        await _send_profile_card(message, user)


@router.callback_query(F.data == CB_EDIT_GENDER)
async def cb_edit_gender(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Please select your gender", reply_markup=gender_choice_keyboard("prof")
        )


@router.callback_query(F.data.startswith("prof_g:"))
async def cb_set_gender(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user or not callback.data:
        return
    gender = callback.data.split(":", 1)[1]
    user = await user_service.update_profile(callback.from_user.id, gender=gender)
    await callback.answer("Gender updated!")
    if user and callback.message:
        await _send_profile_card(callback.message, user)


@router.callback_query(F.data == CB_EDIT_AGE)
async def cb_edit_age(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_age)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Please send your age number. For example: 22", reply_markup=back_keyboard()
        )


@router.message(ProfileEditState.waiting_age)
async def on_new_age(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    if message.text == BTN_BACK:
        await state.clear()
        await message.answer("Cancelled.", reply_markup=main_menu_keyboard())
        return
    if not message.text.strip().isdigit():
        await message.answer("Please send a valid age number:")
        return
    age = int(message.text.strip())
    if age < 1 or age > 120:
        await message.answer("Please enter a valid age (1–120):")
        return
    await state.clear()
    user = await user_service.update_profile(message.from_user.id, age=age)
    if user:
        await message.answer("Age updated!", reply_markup=main_menu_keyboard())
        await _send_profile_card(message, user)


@router.callback_query(F.data == CB_EDIT_COUNTRY)
async def cb_edit_country(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_country)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Send your city name or share your location.", reply_markup=location_keyboard()
        )


@router.message(ProfileEditState.waiting_country)
async def on_new_location(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user:
        return
    if message.text == BTN_BACK:
        await state.clear()
        await message.answer("Cancelled.", reply_markup=main_menu_keyboard())
        return
    if message.location:
        await state.clear()
        user = await user_service.update_profile(
            message.from_user.id,
            latitude=message.location.latitude,
            longitude=message.location.longitude,
            country="Nearby Location",
        )
        if user:
            await message.answer("Location saved privately!", reply_markup=main_menu_keyboard())
            await _send_profile_card(message, user)
        return
    if message.text:
        await state.clear()
        user = await user_service.update_profile(message.from_user.id, country=message.text)
        if user:
            await message.answer("City updated!", reply_markup=main_menu_keyboard())
            await _send_profile_card(message, user)


@router.callback_query(F.data == CB_EDIT_PHOTO)
async def cb_edit_photo(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_photo)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Send a photo to use as your profile picture", reply_markup=back_keyboard()
        )


@router.message(ProfileEditState.waiting_photo)
async def on_new_photo(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user:
        return
    if message.text == BTN_BACK:
        await state.clear()
        await message.answer("Cancelled.", reply_markup=main_menu_keyboard())
        return
    if not message.photo:
        await message.answer("Please send a photo message (or tap 🔙 Back):")
        return
    file_id = message.photo[-1].file_id
    await state.clear()
    user = await user_service.update_profile(message.from_user.id, photo_file_id=file_id)
    if user:
        await message.answer("Profile photo updated!", reply_markup=main_menu_keyboard())
        await _send_profile_card(message, user)


@router.callback_query(F.data == CB_PROFILE_LIKE_TOGGLE)
async def cb_like_toggle(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    updated = await user_service.update_profile(
        callback.from_user.id, like_active=not user.like_active
    )
    await callback.answer("Like setting updated!")
    if updated and callback.message:
        await _send_profile_card(callback.message, updated)


@router.callback_query(F.data == CB_PROFILE_LIKERS)
async def cb_view_likers(
    callback: CallbackQuery, repo: Repository, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    likers = await repo.list_likers(user.id)
    await callback.answer()
    if not likers:
        await callback.message.answer("No one has liked your profile yet.")
        return
    lines = ["♥️ People who liked you:"]
    for l in likers:
        lines.append(f"• {l.nickname} (/user_{l.id})")
    await callback.message.answer("\n".join(lines))


@router.callback_query(F.data == CB_PROFILE_CONTACTS)
async def cb_contacts(
    callback: CallbackQuery, repo: Repository, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    contacts = await repo.list_contacts(user.id)
    await callback.answer()
    if not contacts:
        await callback.message.answer("Your contacts list is empty.")
        return
    lines = ["👥 Your Contacts:"] + [f"• {c.nickname} (/user_{c.id})" for c in contacts]
    await callback.message.answer("\n".join(lines))


@router.callback_query(F.data == CB_PROFILE_BLOCKED)
async def cb_blocked(
    callback: CallbackQuery, repo: Repository, user_service: UserService
) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    blocked = await repo.list_blocked_users(user.id)
    await callback.answer()
    if not blocked:
        await callback.message.answer("You haven't blocked anyone.")
        return
    lines = ["🚫 Blocked Users:"] + [f"• /user_{b.id}" for b in blocked]
    await callback.message.answer("\n".join(lines))


@router.callback_query(F.data == CB_PROFILE_ADV)
async def cb_adv_settings(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    await callback.answer()
    await callback.message.answer(
        "⚙️ Advanced Settings", reply_markup=advanced_settings_keyboard(user)
    )


@router.callback_query(F.data == CB_ADV_SILENT)
async def cb_adv_silent(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    until = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    await user_service.update_profile(callback.from_user.id, silent_mode_until=until)
    await callback.answer("Silent Mode enabled for 30 minutes.", show_alert=True)


@router.callback_query(F.data == "mc_adv:filter")
async def cb_adv_filter(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    if not _is_profile_complete(user):
        await callback.answer(
            "Complete your profile (name, gender, age, location, photo) to unlock Chat Request Filter.",
            show_alert=True,
        )
        return
    await callback.answer("Chat Request Filter is active for your completed profile.", show_alert=True)


@router.callback_query(F.data == "mc_adv:alarms")
async def cb_adv_alarms_menu(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    await callback.answer()
    await callback.message.answer("⚙️ Set Alarms 🔔", reply_markup=alarms_keyboard(user))


@router.callback_query(F.data.in_({CB_ADV_VIEW_ALARM, CB_ADV_LIKE_ALARM}))
async def cb_adv_alarms(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user or not callback.message:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    if callback.data == CB_ADV_VIEW_ALARM:
        updated = await user_service.update_profile(
            callback.from_user.id, profile_view_alarm=not user.profile_view_alarm
        )
    else:
        updated = await user_service.update_profile(
            callback.from_user.id, profile_like_alarm=not user.profile_like_alarm
        )
    await callback.answer("Updated!")
    if updated:
        await callback.message.answer(
            "⚙️ Set Alarms 🔔", reply_markup=alarms_keyboard(updated)
        )


@router.message(Command("deleted_account"))
@router.callback_query(F.data == CB_DELETE_PROFILE)
async def cb_delete_prompt(event: Message | CallbackQuery) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⚠️ Yes, delete my account",
                    callback_data=CB_DELETE_CONFIRM,
                )
            ]
        ]
    )
    if isinstance(event, CallbackQuery):
        await event.answer()
        if event.message:
            await event.message.answer("Are you sure you want to delete your account?", reply_markup=kb)
    else:
        await event.answer("Are you sure you want to delete your account?", reply_markup=kb)


@router.callback_query(F.data == CB_DELETE_CONFIRM)
async def cb_delete_confirm(callback: CallbackQuery, user_service: UserService) -> None:
    if not callback.from_user:
        return
    await user_service.delete_profile(callback.from_user.id)
    await callback.answer("Account deleted.")
    if callback.message:
        await callback.message.answer(
            "Your account has been deleted. Send /start anytime to rejoin.",
            reply_markup=main_menu_keyboard(),
        )
