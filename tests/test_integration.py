"""Integration tests: Dispatcher flow, DB failure safety, MCP tools, and backups."""

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from aiogram import Dispatcher
from aiogram.types import Chat, Message, Update, User as TgUser
import pytest
from bot.handlers import admin, matching, messaging, registration, start
from bot.keyboards import BTN_FIND_SOMEONE, BTN_STOP
from database import PostgresDatabase, SqliteDatabase, SqliteRepository
from maintenance.mcp_server import mcp
from scripts.backup_db import backup_database
from services import (
    MatchingService,
    MessagingService,
    ModerationService,
    SessionService,
    UserService,
)


def _make_text_update(update_id: int, user_id: int, text: str) -> Update:
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=datetime.now(timezone.utc),
            chat=Chat(id=user_id, type="private"),
            from_user=TgUser(id=user_id, is_bot=False, first_name="Test"),
            text=text,
        ),
    )


@pytest.mark.asyncio
async def test_dispatcher_end_to_end_two_users(repo: SqliteRepository):
    dp = Dispatcher()
    user_service = UserService(repo)
    matching_service = MatchingService(repo)
    session_service = SessionService(repo)
    messaging_service = MessagingService(
        session_service, ModerationService(allow_links=False)
    )

    dp["repo"] = repo
    dp["user_service"] = user_service
    dp["matching_service"] = matching_service
    dp["session_service"] = session_service
    dp["messaging_service"] = messaging_service
    dp["admin_ids"] = frozenset({9001})
    dp["default_access_mode"] = "public"
    dp["report_cooldown_seconds"] = 30.0

    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(registration.router)
    dp.include_router(matching.router)
    dp.include_router(messaging.router)

    bot = AsyncMock()
    bot.id = 123456

    # Both users /start and confirm 18+
    await dp.feed_update(bot, _make_text_update(1, 101, "/start"))
    await dp.feed_update(bot, _make_text_update(2, 102, "/start"))
    await user_service.confirm_age(101)
    await user_service.confirm_age(102)

    # Both users press Find Someone -> matched
    await dp.feed_update(bot, _make_text_update(3, 101, BTN_FIND_SOMEONE))
    await dp.feed_update(bot, _make_text_update(4, 102, BTN_FIND_SOMEONE))
    assert (await session_service.get_active_partner(101))[1].telegram_id == 102

    # User 101 sends anonymous text -> copied to 102
    await dp.feed_update(bot, _make_text_update(5, 101, "Hello from 101"))
    bot.copy_message.assert_awaited_once_with(
        chat_id=102, from_chat_id=101, message_id=5
    )

    # User 101 presses Stop -> session ended
    await dp.feed_update(bot, _make_text_update(6, 101, BTN_STOP))
    assert await session_service.get_active_partner(101) is None


@pytest.mark.asyncio
async def test_postgres_unavailable_fails_safely():
    db = PostgresDatabase("postgresql://invalid:invalid@127.0.0.1:59999/nonexistent")
    with pytest.raises(OSError):
        await db.connect()


@pytest.mark.asyncio
async def test_mcp_server_exposes_all_nine_tools():
    tools_list = await mcp.list_tools()
    names = {t.name for t in tools_list}
    expected = {
        "get_production_status",
        "get_recent_errors",
        "inspect_failed_sessions",
        "inspect_matching_metrics",
        "run_test_suite",
        "create_fix",
        "deploy_staging",
        "deploy_production",
        "rollback_deployment",
    }
    assert expected.issubset(names)


def test_backup_database_sqlite(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "sample.db"
    db_file.write_bytes(b"SQLite format 3\x00")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    backup_path = backup_database(output_dir=str(tmp_path / "backups"))
    assert backup_path.exists()
    assert backup_path.read_bytes() == b"SQLite format 3\x00"
