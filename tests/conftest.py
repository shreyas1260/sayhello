"""Pytest fixtures for Say Hello."""

from pathlib import Path
import pytest_asyncio
from database import SqliteDatabase, SqliteRepository
from services import (
    MatchingService,
    MessagingService,
    ModerationService,
    SessionService,
    UserService,
)


@pytest_asyncio.fixture
async def db(tmp_path: Path):
    database = SqliteDatabase(str(tmp_path / "test_say_hello.db"))
    await database.connect()
    yield database
    await database.close()


@pytest_asyncio.fixture
async def repo(db: SqliteDatabase) -> SqliteRepository:
    return SqliteRepository(db)


@pytest_asyncio.fixture
async def services(repo: SqliteRepository):
    users = UserService(repo)
    matching = MatchingService(repo, stale_seconds=300)
    sessions = SessionService(repo)
    moderation = ModerationService(allow_links=False)
    messaging = MessagingService(sessions, moderation, allow_documents=False)
    return users, matching, sessions, moderation, messaging
