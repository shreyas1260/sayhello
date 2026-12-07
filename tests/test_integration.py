"""Integration tests: MeChat Dispatcher flow, Secure Chat, deleteall, Discovery, DB failure, MCP, and backups."""

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from aiogram import Dispatcher
from aiogram.types import CallbackQuery, Chat, Message, Update, User as TgUser
import pytest
from bot.handlers import (
    admin,
    discovery,
    matching,
    messaging,
    profile,
    registration,
    start,
)
from bot.keyboards import BTN_END_CHAT, BTN_NEW_CHAT, BTN_SECURE_CHAT_OFF
from database import PostgresDatabase, SqliteRepository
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


def _make_cb_update(update_id: int, user_id: int, data: str) -> Update:
    return Update(
        update_id=update_id,
        callback_query=CallbackQuery(
            id=f"cb_{update_id}",
            from_user=TgUser(id=user_id, is_bot=False, first_name="Test"),
            chat_instance="ci",
            data=data,
            message=Message(
                message_id=update_id,
                date=datetime.now(timezone.utc),
                chat=Chat(id=user_id, type="private"),
                from_user=TgUser(id=999999, is_bot=True, first_name="Bot"),
                text="prompt",
            ),
        ),
    )


@pytest.mark.asyncio
async def test_dispatcher_mechat_flow_secure_chat_and_deleteall(repo: SqliteRepository):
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
    dp.include_router(profile.router)
    dp.include_router(discovery.router)
    dp.include_router(matching.router)
    dp.include_router(messaging.router)

    bot = AsyncMock()
    bot.id = 123456
    bot.copy_message.return_value = SimpleNamespace(message_id=501)

    await dp.feed_update(bot, _make_text_update(1, 101, "/start"))
    await dp.feed_update(bot, _make_text_update(2, 101, "I'm 👨 Guy"))
    await dp.feed_update(bot, _make_text_update(3, 101, "20"))
    await dp.feed_update(bot, _make_text_update(4, 101, "Alex"))

    await dp.feed_update(bot, _make_text_update(5, 102, "/start"))
    await dp.feed_update(bot, _make_text_update(6, 102, "I'm 👩 Girl"))
    await dp.feed_update(bot, _make_text_update(7, 102, "21"))
    await dp.feed_update(bot, _make_text_update(8, 102, "Mia"))

    # Chooser -> Random match
    await dp.feed_update(bot, _make_text_update(9, 101, BTN_NEW_CHAT))
    await dp.feed_update(bot, _make_cb_update(10, 101, "mc_match:random"))
    await dp.feed_update(bot, _make_cb_update(11, 102, "mc_match:random"))
    assert (await session_service.get_active_partner(101))[1].telegram_id == 102

    # Activate Secure Chat -> copy_message uses protect_content=True
    await dp.feed_update(bot, _make_text_update(12, 101, BTN_SECURE_CHAT_OFF))
    await dp.feed_update(bot, _make_text_update(13, 101, "Secret hello"))
    bot.copy_message.assert_awaited_once_with(
        chat_id=102, from_chat_id=101, message_id=13, protect_content=True
    )

    # deleteall deletes relayed message from both sides
    await dp.feed_update(bot, _make_text_update(14, 101, "deleteall"))
    assert bot.delete_message.await_count == 2

    # 1-tap End Chat -> immediately ends session
    await dp.feed_update(bot, _make_text_update(15, 101, BTN_END_CHAT))
    assert await session_service.get_active_partner(101) is None


@pytest.mark.asyncio
async def test_profile_completion_reward_same_age_and_discovery(repo: SqliteRepository):
    users = UserService(repo)
    matching = MatchingService(repo)

    u1, _ = await users.register_or_get(201)
    u2, _ = await users.register_or_get(202)
    await users.confirm_age(201)
    await users.confirm_age(202)

    # Age 17 is allowed (no 18+ minimum); out-of-range age 0 is rejected
    await users.update_profile(201, age=17)
    with pytest.raises(ValueError):
        await users.update_profile(201, age=0)

    # Complete all 5 fields -> awards +5 coins once
    u1_done = await users.update_profile(
        201,
        nickname="Alex",
        gender="male",
        age=24,
        country="Mumbai",
        latitude=19.0760,
        longitude=72.8777,
        photo_file_id="photo_abc",
        same_age_search=True,
    )
    assert u1_done is not None and u1_done.coins == 5

    # u2 is 35 (>5 years apart) -> Same-Age Search prevents match
    await users.update_profile(
        202,
        nickname="Sam",
        gender="female",
        age=35,
        country="Pune",
        latitude=18.5204,
        longitude=73.8567,
        photo_file_id="photo_def",
    )
    assert (await matching.find_match(201)).status == "waiting"
    assert (await matching.find_match(202)).status == "waiting"

    # Discovery: Browse, Nearby distance, Like, Contacts, /link_anon
    browsed = await repo.browse_users(u1.id, category="ready")
    assert len(browsed) == 1 and browsed[0].id == u2.id
    nearby = await repo.nearby_users(u1_done, gender_filter="female")
    assert len(nearby) == 1 and 100.0 < nearby[0][1] < 150.0

    liked, cnt = await repo.toggle_like(u1.id, u2.id)
    assert liked is True and cnt == 1
    await repo.add_contact(u1.id, u2.id)
    assert len(await repo.list_contacts(u1.id)) == 1
    code = await repo.get_or_create_anon_link(u1.id)
    assert (await repo.get_user_by_anon_code(code)).id == u1.id
    active_15m, in_chat, waiting = await repo.get_live_activity_counts()
    assert active_15m >= 2 and in_chat == 0 and waiting == 2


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


def test_webhook_secret_enforcement(repo: SqliteRepository):
    from fastapi.testclient import TestClient
    from admin.health import create_health_app

    dp = Dispatcher()
    dp.feed_update = AsyncMock()
    bot = AsyncMock()
    app = create_health_app(repo, bot=bot, dp=dp, webhook_secret="my_secret")
    client = TestClient(app)

    bad = client.post("/webhook", json={"update_id": 1})
    assert bad.status_code == 403

    ok = client.post(
        "/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "my_secret"},
    )
    assert ok.status_code == 200
    assert ok.json() == {"ok": True}
