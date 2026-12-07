"""Database connection managers for SQLite (local/tests) and PostgreSQL (Supabase)."""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator
import aiosqlite
import asyncpg

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER NOT NULL UNIQUE,
    nickname TEXT NOT NULL DEFAULT 'Stranger',
    gender TEXT NOT NULL DEFAULT 'unspecified' CHECK (gender IN ('unspecified', 'male', 'female', 'other')),
    country TEXT NOT NULL DEFAULT 'unspecified',
    age_confirmed INTEGER NOT NULL DEFAULT 0 CHECK (age_confirmed IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    last_seen TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    account_status TEXT NOT NULL DEFAULT 'active' CHECK (account_status IN ('active', 'banned', 'deleted')),
    age INTEGER CHECK (age IS NULL OR (age >= 18 AND age <= 120)),
    latitude REAL,
    longitude REAL,
    photo_file_id TEXT,
    likes_count INTEGER NOT NULL DEFAULT 0,
    like_active INTEGER NOT NULL DEFAULT 1,
    same_age_search INTEGER NOT NULL DEFAULT 0,
    silent_mode_until TEXT,
    profile_view_alarm INTEGER NOT NULL DEFAULT 1,
    profile_like_alarm INTEGER NOT NULL DEFAULT 1,
    profile_completed_rewarded INTEGER NOT NULL DEFAULT 0,
    anon_link_code TEXT UNIQUE,
    coins INTEGER NOT NULL DEFAULT 0,
    referred_by INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferred_gender TEXT NOT NULL DEFAULT 'any' CHECK (preferred_gender IN ('any', 'male', 'female', 'other')),
    preferred_country TEXT NOT NULL DEFAULT 'any',
    interests TEXT NOT NULL DEFAULT '',
    matching_mode TEXT NOT NULL DEFAULT 'random' CHECK (matching_mode IN ('random', 'preferences'))
);

CREATE TABLE IF NOT EXISTS waiting_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    preferences_snapshot TEXT NOT NULL DEFAULT '{}',
    joined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting'))
);

CREATE INDEX IF NOT EXISTS idx_waiting_queue_joined_at ON waiting_queue(joined_at);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_one_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_two_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ended_at TEXT,
    session_status TEXT NOT NULL DEFAULT 'active' CHECK (session_status IN ('active', 'ended')),
    end_reason TEXT,
    secure_chat INTEGER NOT NULL DEFAULT 0,
    CHECK (user_one_id != user_two_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_u1_status ON chat_sessions(user_one_id, session_status);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_u2_status ON chat_sessions(user_two_id, session_status);

CREATE TABLE IF NOT EXISTS blocked_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    blocker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    blocked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (blocker_id, blocked_id),
    CHECK (blocker_id != blocked_id)
);

CREATE INDEX IF NOT EXISTS idx_blocked_users_pair ON blocked_users(blocker_id, blocked_id);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reported_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id INTEGER REFERENCES chat_sessions(id) ON DELETE SET NULL,
    reason TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'reviewed', 'dismissed', 'actioned')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (reporter_id != reported_user_id)
);

CREATE TABLE IF NOT EXISTS moderation_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    admin_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('warn', 'ban', 'unban', 'appeal_submitted', 'appeal_resolved')),
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS bot_statistics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stat_date TEXT NOT NULL UNIQUE DEFAULT (date('now')),
    new_users INTEGER NOT NULL DEFAULT 0,
    completed_chats INTEGER NOT NULL DEFAULT 0,
    reports_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS bot_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (owner_id, contact_id),
    CHECK (owner_id != contact_id)
);

CREATE TABLE IF NOT EXISTS profile_likes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    liker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    liked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (liker_id, liked_id),
    CHECK (liker_id != liked_id)
);

CREATE TABLE IF NOT EXISTS relayed_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    sender_message_id INTEGER NOT NULL,
    receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    receiver_message_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_relayed_messages_session_sender ON relayed_messages(session_id, sender_id, id DESC);
"""


class SqliteDatabase:
    def __init__(self, path: str) -> None:
        self._path = path
        self._conn: aiosqlite.Connection | None = None
        self._tx_lock = asyncio.Lock()

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self._path, isolation_level=None)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode = WAL;")
        await self._conn.execute("PRAGMA foreign_keys = ON;")
        await self._conn.execute("PRAGMA busy_timeout = 5000;")
        await self._conn.executescript(SQLITE_SCHEMA)

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("SQLite database is not connected")
        return self._conn

    @asynccontextmanager
    async def immediate_tx(self) -> AsyncIterator[aiosqlite.Connection]:
        async with self._tx_lock:
            conn = self.conn
            await conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except Exception:
                await conn.execute("ROLLBACK")
                raise
            else:
                await conn.execute("COMMIT")


class PostgresDatabase:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        self._pool = await asyncpg.create_pool(dsn=self._dsn, min_size=1, max_size=10)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @property
    def pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected")
        return self._pool
