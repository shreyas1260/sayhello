"""Protected administration commands (ADMIN_IDS only)."""

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from bot.filters import AdminFilter
from database.repository import Repository

router = Router(name="admin")
router.message.filter(AdminFilter())

_pending_broadcasts: dict[int, str] = {}


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    await message.answer(
        "🛡 Admin Panel\n\n"
        "/stats — Platform statistics\n"
        "/users — Total & active users\n"
        "/active — Active chats\n"
        "/queue — Users waiting\n"
        "/reports — Pending reports\n"
        "/ban <user_id> [reason] — Ban user\n"
        "/unban <user_id> [reason] — Unban user\n"
        "/broadcast <text> — Send announcement (requires confirmation)\n"
        "/maintenance <on|off> — Toggle maintenance mode\n"
        "/access <testing|public> — Switch between testing and public launch\n"
        "/logs — Logging status"
    )


@router.message(Command("stats", "users", "active", "queue"))
async def cmd_stats(message: Message, repo: Repository) -> None:
    s = await repo.get_admin_stats()
    maint = await repo.is_maintenance_mode()
    await message.answer(
        "📊 Say Hello Stats\n\n"
        f"• Total Users: {s.total_users}\n"
        f"• Active Users: {s.active_users}\n"
        f"• Waiting in Queue: {s.waiting_users}\n"
        f"• Active Chats: {s.active_chats}\n"
        f"• Completed Chats: {s.completed_chats}\n"
        f"• Pending Reports: {s.pending_reports}\n"
        f"• Banned Accounts: {s.banned_users}\n"
        f"• Maintenance Mode: {'ON' if maint else 'OFF'}"
    )


@router.message(Command("reports"))
async def cmd_reports(message: Message, repo: Repository) -> None:
    reports = await repo.list_pending_reports(limit=10)
    if not reports:
        await message.answer("No pending reports.")
        return
    lines = ["🚩 Pending Reports (latest 10):"]
    for r in reports:
        lines.append(
            f"• #{r.id}: user #{r.reported_user_id} | reason={r.reason} | {r.description or '-'}"
        )
    await message.answer("\n".join(lines))


@router.message(Command("ban"))
async def cmd_ban(message: Message, repo: Repository) -> None:
    if not message.from_user or not message.text:
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /ban <internal_user_id> [reason]")
        return
    uid = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "admin_ban"
    ok = await repo.set_account_status(uid, "banned", message.from_user.id, reason)
    await message.answer(f"User #{uid} banned." if ok else f"User #{uid} not found.")


@router.message(Command("unban"))
async def cmd_unban(message: Message, repo: Repository) -> None:
    if not message.from_user or not message.text:
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /unban <internal_user_id> [reason]")
        return
    uid = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "admin_unban"
    ok = await repo.set_account_status(uid, "active", message.from_user.id, reason)
    await message.answer(f"User #{uid} unbanned." if ok else f"User #{uid} not found.")


@router.message(Command("maintenance"))
async def cmd_maintenance(message: Message, repo: Repository) -> None:
    if not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or parts[1].lower() not in {"on", "off"}:
        await message.answer("Usage: /maintenance <on|off>")
        return
    enabled = parts[1].lower() == "on"
    await repo.set_maintenance_mode(enabled)
    await message.answer(f"Maintenance mode set to {'ON' if enabled else 'OFF'}.")


@router.message(Command("access"))
async def cmd_access(
    message: Message, repo: Repository, default_access_mode: str
) -> None:
    if not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        current = await repo.get_access_mode(default_access_mode)
        await message.answer(
            f"Current access mode: {current}\nUsage: /access <testing|public>"
        )
        return
    mode = parts[1].strip().lower()
    if mode not in {"testing", "public"}:
        await message.answer("Usage: /access <testing|public>")
        return
    await repo.set_access_mode(mode)
    await message.answer(f"Access mode switched to: {mode.upper()}.")


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message) -> None:
    if not message.from_user or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /broadcast <message>")
        return
    text = parts[1].strip()
    _pending_broadcasts[message.from_user.id] = text
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Confirm Broadcast", callback_data="adm_bcast:send"
                ),
                InlineKeyboardButton(
                    text="❌ Cancel", callback_data="adm_bcast:cancel"
                ),
            ]
        ]
    )
    await message.answer(f"Confirm broadcast:\n\n{text}", reply_markup=kb)


@router.callback_query(F.data.startswith("adm_bcast:"))
async def cb_broadcast(
    callback: CallbackQuery,
    bot: Bot,
    repo: Repository,
    admin_ids: frozenset[int],
) -> None:
    if not callback.from_user or callback.from_user.id not in admin_ids:
        await callback.answer("Unauthorized", show_alert=True)
        return
    action = callback.data.split(":", 1)[1]
    text = _pending_broadcasts.pop(callback.from_user.id, None)
    if action != "send" or not text:
        await callback.answer("Broadcast cancelled.")
        return
    sent = 0
    for tid in await repo.list_active_user_telegram_ids():
        try:
            await bot.send_message(chat_id=tid, text=f"📢 {text}")
            sent += 1
        except (TelegramForbiddenError, TelegramBadRequest):
            continue
    await callback.answer("Broadcast sent.")
    if callback.message:
        await callback.message.answer(f"Broadcast delivered to {sent} active users.")


@router.message(Command("logs"))
async def cmd_logs(message: Message) -> None:
    await message.answer(
        "Structured logging is active with automatic token/URI redaction. "
        "Private chat contents are not stored or logged."
    )
