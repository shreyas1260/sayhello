"""User profile viewing, editing, and deletion."""

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from bot.keyboards import (
    BTN_MY_PROFILE,
    CB_DELETE_CONFIRM,
    CB_DELETE_PROFILE,
    CB_EDIT_COUNTRY,
    CB_EDIT_GENDER,
    CB_EDIT_NICKNAME,
    gender_choice_keyboard,
    main_menu_keyboard,
    profile_actions_keyboard,
)
from bot.states import ProfileEditState
from services import UserService

router = Router(name="profile")


def _format_profile(user) -> str:
    return (
        "👤 My Profile\n\n"
        f"• Internal ID: #{user.id}\n"
        f"• Nickname: {user.nickname}\n"
        f"• Gender: {user.gender.title()}\n"
        f"• Country: {user.country}\n"
        f"• Status: {user.account_status}\n"
        f"• Joined: {user.created_at[:10]}"
    )


@router.message(F.text == BTN_MY_PROFILE)
async def on_my_profile(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start and complete registration first.")
        return
    await message.answer(
        _format_profile(user), reply_markup=profile_actions_keyboard()
    )


@router.callback_query(F.data == CB_EDIT_NICKNAME)
async def cb_edit_nick(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_nickname)
    await callback.answer()
    if callback.message:
        await callback.message.answer("Send your new display nickname (max 32 chars):")


@router.message(ProfileEditState.waiting_nickname)
async def on_new_nickname(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    await state.clear()
    user = await user_service.update_profile(
        message.from_user.id, nickname=message.text
    )
    if user:
        await message.answer(
            _format_profile(user), reply_markup=profile_actions_keyboard()
        )


@router.callback_query(F.data == CB_EDIT_GENDER)
async def cb_edit_gender(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Select your gender (optional):",
            reply_markup=gender_choice_keyboard("prof"),
        )


@router.callback_query(F.data.startswith("prof_g:"))
async def cb_set_gender(
    callback: CallbackQuery, user_service: UserService
) -> None:
    if not callback.from_user or not callback.data:
        return
    gender = callback.data.split(":", 1)[1]
    user = await user_service.update_profile(callback.from_user.id, gender=gender)
    await callback.answer(f"Gender set to {gender}")
    if user and callback.message:
        await callback.message.answer(
            _format_profile(user), reply_markup=profile_actions_keyboard()
        )


@router.callback_query(F.data == CB_EDIT_COUNTRY)
async def cb_edit_country(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProfileEditState.waiting_country)
    await callback.answer()
    if callback.message:
        await callback.message.answer("Send your country (e.g. India, US, or unspecified):")


@router.message(ProfileEditState.waiting_country)
async def on_new_country(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    await state.clear()
    user = await user_service.update_profile(
        message.from_user.id, country=message.text
    )
    if user:
        await message.answer(
            _format_profile(user), reply_markup=profile_actions_keyboard()
        )


@router.callback_query(F.data == CB_DELETE_PROFILE)
async def cb_delete_prompt(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="⚠️ Yes, delete my profile",
                        callback_data=CB_DELETE_CONFIRM,
                    )
                ]
            ]
        )
        await callback.message.answer(
            "Are you sure you want to delete your profile?", reply_markup=kb
        )


@router.callback_query(F.data == CB_DELETE_CONFIRM)
async def cb_delete_confirm(
    callback: CallbackQuery, user_service: UserService
) -> None:
    if not callback.from_user:
        return
    await user_service.delete_profile(callback.from_user.id)
    await callback.answer("Profile deleted.")
    if callback.message:
        await callback.message.answer(
            "Your profile has been deleted. Send /start anytime to rejoin.",
            reply_markup=main_menu_keyboard(),
        )
