"""Comprehensive automated tests for Say Hello."""

import asyncio
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import CopyMessage
from aiogram.types import Message
from fastapi.testclient import TestClient
import pytest
from admin.health import create_health_app
from bot.filters import AdminFilter
from bot.middlewares import AccessControlMiddleware
from core.logging import RedactingFilter
from database import SqliteDatabase, SqliteRepository
from maintenance.tools import deploy_production, rollback_deployment
from services import MatchingService, SessionService, UserService


async def _register_confirmed(users: UserService, telegram_id: int):
    user, _ = await users.register_or_get(telegram_id)
    confirmed = await users.confirm_age(telegram_id)
    assert confirmed is not None
    return confirmed


def _fake_message(
    from_user_id: int,
    message_id: int = 1,
    text: str | None = None,
    photo=None,
    video=None,
    voice=None,
    sticker=None,
    document=None,
    caption: str | None = None,
):
    return SimpleNamespace(
        from_user=SimpleNamespace(id=from_user_id),
        message_id=message_id,
        text=text,
        caption=caption,
        photo=photo,
        video=video,
        voice=voice,
        video_note=None,
        sticker=sticker,
        animation=None,
        document=document,
    )


@pytest.mark.asyncio
async def test_registration_and_invalid_input(services):
    users, _, _, _, _ = services
    u1, created = await users.register_or_get(1001)
    assert created is True
    assert u1.age_confirmed is False

    u1_again, created_again = await users.register_or_get(1001)
    assert created_again is False
    assert u1_again.id == u1.id

    with pytest.raises(ValueError):
        await users.update_profile(1001, gender="invalid_gender")

    confirmed = await users.confirm_age(1001)
    assert confirmed is not None
    assert confirmed.age_confirmed is True


@pytest.mark.asyncio
async def test_matching_preferences_and_self_match(services):
    users, matching, _, _, _ = services
    u1 = await _register_confirmed(users, 2001)
    u2 = await _register_confirmed(users, 2002)
    u3 = await _register_confirmed(users, 2003)

    await users.update_profile(2001, gender="male", country="India")
    await users.update_preferences(
        u1.id, preferred_gender="female", matching_mode="preferences"
    )
    await users.update_profile(2002, gender="male", country="India")
    await users.update_profile(2003, gender="female", country="India")

    # u1 waits; self-match prevented
    assert (await matching.find_match(2001)).status == "waiting"
    assert (await matching.find_match(2001)).status == "already_waiting"

    # u2 is male -> incompatible with u1's female preference
    assert (await matching.find_match(2002)).status == "waiting"

    # u3 is female -> matches u1
    res = await matching.find_match(2003)
    assert res.status == "matched"
    assert res.partner is not None
    assert res.partner.telegram_id == 2001

    # u1 cannot enter another chat while active
    assert (await matching.find_match(2001)).status == "already_chatting"


@pytest.mark.asyncio
async def test_concurrent_matching_no_duplicates(services):
    users, matching, _, _, _ = services
    ids = [3000 + i for i in range(6)]
    for tid in ids:
        await _register_confirmed(users, tid)

    results = await asyncio.gather(*(matching.find_match(tid) for tid in ids))
    matched = [r for r in results if r.status == "matched"]
    waiting = [r for r in results if r.status == "waiting"]
    assert len(matched) == 3
    assert len(waiting) == 3

    seen = set()
    for r in matched:
        assert r.session is not None
        assert r.session.user_one_id != r.session.user_two_id
        seen.add(r.session.user_one_id)
        seen.add(r.session.user_two_id)
    assert len(seen) == 6


@pytest.mark.asyncio
async def test_media_and_text_anonymous_forwarding(services):
    users, matching, sessions, _, messaging = services
    await _register_confirmed(users, 4001)
    await _register_confirmed(users, 4002)
    await matching.find_match(4001)
    await matching.find_match(4002)

    bot = AsyncMock()
    for kwargs in (
        {"text": "Hello stranger"},
        {"photo": ["p1"]},
        {"video": "v1"},
        {"voice": "vo1"},
        {"sticker": "st1"},
    ):
        msg = _fake_message(4001, message_id=10, **kwargs)
        res = await messaging.deliver_message(bot, msg)
        assert res.status == "delivered"

    assert bot.copy_message.await_count == 5
    bot.forward_message.assert_not_called()

    # Unsupported document rejected cleanly
    doc_res = await messaging.deliver_message(
        bot, _fake_message(4001, message_id=11, document="d1")
    )
    assert doc_res.status == "unsupported_media"

    # Link blocked by moderation
    link_res = await messaging.deliver_message(
        bot, _fake_message(4001, message_id=12, text="visit https://spam.example")
    )
    assert link_res.status == "blocked_by_moderation"

    # Partner blocked bot -> session ends cleanly
    bot.copy_message.side_effect = TelegramForbiddenError(
        method=CopyMessage(chat_id=4002, from_chat_id=4001, message_id=13),
        message="Forbidden: bot was blocked by the user",
    )
    fail_res = await messaging.deliver_message(
        bot, _fake_message(4001, message_id=13, text="hi")
    )
    assert fail_res.status == "partner_unreachable"
    assert await sessions.get_active_partner(4001) is None


@pytest.mark.asyncio
async def test_reports_blocking_ban_unban_and_restart_recovery(
    tmp_path: Path, repo: SqliteRepository, services
):
    users, matching, sessions, _, _ = services
    u1 = await _register_confirmed(users, 5001)
    u2 = await _register_confirmed(users, 5002)
    await matching.find_match(5001)
    await matching.find_match(5002)

    report, stop_res = await sessions.submit_report(
        5001, reason="spam", description="annoying", block=True
    )
    assert report is not None
    assert stop_res.ended is True

    # Unverified report does not auto-ban
    assert (await users.get_user(5002)).account_status == "active"

    # Blocked users never match again
    assert (await matching.find_match(5001)).status == "waiting"
    assert (await matching.find_match(5002)).status == "waiting"

    # Admin ban & unban
    assert await repo.set_account_status(u2.id, "banned", admin_id=999, reason="test")
    assert (await matching.find_match(5002)).status == "banned"
    assert await repo.set_account_status(u2.id, "active", admin_id=999, reason="appeal")

    # Restart recovery preserves active sessions & clears stale queue
    db_file = str(tmp_path / "restart.db")
    db1 = SqliteDatabase(db_file)
    await db1.connect()
    r1 = SqliteRepository(db1)
    u_svc1 = UserService(r1)
    m_svc1 = MatchingService(r1)
    await _register_confirmed(u_svc1, 6001)
    await _register_confirmed(u_svc1, 6002)
    await _register_confirmed(u_svc1, 6003)
    await m_svc1.find_match(6001)
    await m_svc1.find_match(6002)
    await m_svc1.find_match(6003)
    await db1.close()

    db2 = SqliteDatabase(db_file)
    await db2.connect()
    r2 = SqliteRepository(db2)
    assert await MatchingService(r2).recover_on_startup() == 1
    active = await SessionService(r2).get_active_partner(6001)
    assert active is not None and active[1].telegram_id == 6002
    await db2.close()


@pytest.mark.asyncio
async def test_security_admin_filter_sqli_redaction_and_health(repo: SqliteRepository, services):
    users, _, _, _, _ = services
    await _register_confirmed(users, 7001)

    # SQL injection payload in nickname must not break DB
    updated = await users.update_profile(7001, nickname="'; DROP TABLE users; --")
    assert updated is not None
    assert (await users.get_user(7001)) is not None

    # AdminFilter blocks unauthorized users
    f = AdminFilter()
    assert await f(_fake_message(7001), frozenset({999999})) is False
    assert await f(_fake_message(999999), frozenset({999999})) is True

    # Token redaction filter scrubs bot tokens
    rec = logging.LogRecord(
        "test", logging.INFO, "", 0,
        "Using token 123456789:TEST_SYNTHETIC_TOKEN_00000000000000", (), None
    )
    RedactingFilter().filter(rec)
    assert "TEST_SYNTHETIC_TOKEN" not in rec.msg
    assert "[REDACTED_TOKEN]" in rec.msg

    # FastAPI health endpoint
    app = create_health_app(repo)
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_access_mode_testing_to_public_and_maintenance_gates(
    repo: SqliteRepository,
):
    mw = AccessControlMiddleware(
        repo=repo, default_mode="testing", allowed_ids=frozenset({111, 222})
    )
    called = 0

    async def dummy_handler(event, data):
        nonlocal called
        called += 1

    # Non-test user blocked in testing mode
    outsider = MagicMock(spec=Message)
    outsider.from_user = SimpleNamespace(id=999)
    outsider.answer = AsyncMock()
    await mw(dummy_handler, outsider, {})
    assert called == 0
    outsider.answer.assert_awaited_once()

    # Test user allowed in testing mode
    tester = MagicMock(spec=Message)
    tester.from_user = SimpleNamespace(id=111)
    tester.answer = AsyncMock()
    await mw(dummy_handler, tester, {})
    assert called == 1

    # Switch to public -> outsider now allowed
    await repo.set_access_mode("public")
    await mw(dummy_handler, outsider, {})
    assert called == 2

    # Production deploy & rollback require explicit approval
    assert deploy_production(approved=False)["ok"] is False
    assert rollback_deployment(approved=False)["ok"] is False
