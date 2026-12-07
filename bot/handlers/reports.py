"""Reporting and blocking workflow with rate-limit protection."""

import time
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from bot.keyboards import (
    BTN_REPORT,
    main_menu_keyboard,
    report_block_keyboard,
    report_reasons_keyboard,
)
from bot.states import ReportState
from core.security import sanitize_text
from services import SessionService, notify_admins

router = Router(name="reports")
_last_report_at: dict[int, float] = {}


@router.message(F.text == BTN_REPORT)
async def on_report_start(
    message: Message,
    session_service: SessionService,
    report_cooldown_seconds: float,
) -> None:
    if not message.from_user:
        return
    now = time.monotonic()
    if now - _last_report_at.get(message.from_user.id, 0.0) < report_cooldown_seconds:
        await message.answer("⏳ Please wait a moment before submitting another report.")
        return

    active = await session_service.get_active_partner(message.from_user.id)
    if not active:
        await message.answer(
            "You are not in an active chat.", reply_markup=main_menu_keyboard()
        )
        return
    await message.answer(
        "🚩 Select a report category:", reply_markup=report_reasons_keyboard()
    )


@router.callback_query(F.data.startswith("rep_reason:"))
async def cb_report_reason(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.data:
        return
    reason_code = callback.data.split(":", 1)[1]
    await state.set_state(ReportState.waiting_description)
    await state.update_data(reason_code=reason_code)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "Send brief optional details (or send '-' to skip):"
        )


@router.message(ReportState.waiting_description)
async def on_report_description(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    data = await state.get_data()
    reason_code = data.get("reason_code", "other")
    desc = "" if message.text.strip() == "-" else sanitize_text(message.text, 300)
    await state.update_data(description=desc)
    await state.set_state(None)
    await message.answer(
        "Choose how to submit your report:",
        reply_markup=report_block_keyboard(reason_code),
    )


@router.callback_query(F.data.startswith("rep_submit:"))
async def cb_report_submit(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    session_service: SessionService,
    admin_ids: frozenset[int],
) -> None:
    if not callback.from_user or not callback.data:
        return
    _, action, reason_code = callback.data.split(":", 2)
    block = action == "block"
    data = await state.get_data()
    desc = data.get("description", "")
    await state.clear()

    report, stop_res = await session_service.submit_report(
        reporter_telegram_id=callback.from_user.id,
        reason=reason_code,
        description=desc,
        block=block,
    )
    if not report:
        await callback.answer("This chat has already ended.", show_alert=True)
        return

    _last_report_at[callback.from_user.id] = time.monotonic()

    if stop_res.partner:
        try:
            await bot.send_message(
                chat_id=stop_res.partner.telegram_id,
                text="👋 Your partner ended the chat.",
                reply_markup=main_menu_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass

    await notify_admins(
        bot,
        admin_ids,
        f"🚩 New Report #{report.id}\n"
        f"• Reported User: #{report.reported_user_id}\n"
        f"• Reason: {report.reason}\n"
        f"• Details: {report.description or 'None'}",
    )

    await callback.answer("Report submitted.")
    if callback.message:
        txt = (
            "🚩 Report submitted and stranger blocked. You will not match again."
            if block
            else "🚩 Report submitted. Chat ended."
        )
        await callback.message.answer(txt, reply_markup=main_menu_keyboard())
