"""18+ age self-attestation callback handler."""

from aiogram import F, Router
from aiogram.types import CallbackQuery
from bot.keyboards import CB_CONFIRM_18, main_menu_keyboard
from services import UserService

router = Router(name="registration")


@router.callback_query(F.data == CB_CONFIRM_18)
async def on_confirm_18(
    callback: CallbackQuery, user_service: UserService
) -> None:
    if not callback.from_user:
        return
    user = await user_service.confirm_age(callback.from_user.id)
    if not user:
        await callback.answer("Please send /start first.", show_alert=True)
        return
    await callback.answer("Confirmed!")
    if callback.message:
        await callback.message.answer(
            "You're all set! Welcome to Say Hello.\n\n"
            "Tap 🔍 Find Someone to meet someone new.",
            reply_markup=main_menu_keyboard(),
        )
