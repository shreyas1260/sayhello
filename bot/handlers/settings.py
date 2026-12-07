"""Matching preferences and settings handlers."""

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from bot.keyboards import (
    BTN_SETTINGS,
    CB_SET_INTERESTS,
    CB_SET_PREF_COUNTRY,
    CB_SET_PREF_GENDER,
    CB_TOGGLE_MODE,
    gender_choice_keyboard,
    settings_keyboard,
)
from bot.states import SettingsEditState
from services import UserService

router = Router(name="settings")


def _format_settings(prefs) -> str:
    return (
        "⚙️ Matching Settings\n\n"
        f"• Mode: {prefs.matching_mode.title()}\n"
        f"• Preferred Gender: {prefs.preferred_gender.title()}\n"
        f"• Preferred Country: {prefs.preferred_country}\n"
        f"• Interests: {prefs.interests or 'None'}\n\n"
        "Note: Preferences are optional and prioritize fairness."
    )


@router.message(F.text == BTN_SETTINGS)
async def on_settings(message: Message, user_service: UserService) -> None:
    if not message.from_user:
        return
    user = await user_service.get_user(message.from_user.id)
    if not user or not user.age_confirmed:
        await message.answer("Please send /start and complete registration first.")
        return
    prefs = await user_service.get_preferences(user.id)
    await message.answer(
        _format_settings(prefs),
        reply_markup=settings_keyboard(prefs.matching_mode),
    )


@router.callback_query(F.data == CB_TOGGLE_MODE)
async def cb_toggle_mode(
    callback: CallbackQuery, user_service: UserService
) -> None:
    if not callback.from_user:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    prefs = await user_service.get_preferences(user.id)
    new_mode = "random" if prefs.matching_mode == "preferences" else "preferences"
    updated = await user_service.update_preferences(user.id, matching_mode=new_mode)
    await callback.answer(f"Mode: {new_mode}")
    if callback.message:
        await callback.message.answer(
            _format_settings(updated),
            reply_markup=settings_keyboard(updated.matching_mode),
        )


@router.callback_query(F.data == CB_SET_PREF_GENDER)
async def cb_pref_gender(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Select preferred partner gender:",
            reply_markup=gender_choice_keyboard("pref"),
        )


@router.callback_query(F.data.startswith("pref_g:"))
async def cb_set_pref_gender(
    callback: CallbackQuery, user_service: UserService
) -> None:
    if not callback.from_user or not callback.data:
        return
    user = await user_service.get_user(callback.from_user.id)
    if not user:
        return
    gender = callback.data.split(":", 1)[1]
    updated = await user_service.update_preferences(user.id, preferred_gender=gender)
    await callback.answer(f"Preferred gender: {gender}")
    if callback.message:
        await callback.message.answer(
            _format_settings(updated),
            reply_markup=settings_keyboard(updated.matching_mode),
        )


@router.callback_query(F.data == CB_SET_PREF_COUNTRY)
async def cb_pref_country(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsEditState.waiting_pref_country)
    await callback.answer()
    if callback.message:
        await callback.message.answer("Send preferred country (or 'any'):")


@router.message(SettingsEditState.waiting_pref_country)
async def on_pref_country(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    await state.clear()
    user = await user_service.get_user(message.from_user.id)
    if not user:
        return
    updated = await user_service.update_preferences(
        user.id, preferred_country=message.text
    )
    await message.answer(
        _format_settings(updated),
        reply_markup=settings_keyboard(updated.matching_mode),
    )


@router.callback_query(F.data == CB_SET_INTERESTS)
async def cb_interests(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsEditState.waiting_interests)
    await callback.answer()
    if callback.message:
        await callback.message.answer("Send comma-separated interests (e.g. music, gaming, tech):")


@router.message(SettingsEditState.waiting_interests)
async def on_interests(
    message: Message, state: FSMContext, user_service: UserService
) -> None:
    if not message.from_user or not message.text:
        return
    await state.clear()
    user = await user_service.get_user(message.from_user.id)
    if not user:
        return
    updated = await user_service.update_preferences(
        user.id, interests=message.text
    )
    await message.answer(
        _format_settings(updated),
        reply_markup=settings_keyboard(updated.matching_mode),
    )
