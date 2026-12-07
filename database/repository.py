"""Repository implementations for SQLite (local/tests) and PostgreSQL (Supabase)."""

import json
from typing import Protocol
import aiosqlite
from .connection import PostgresDatabase, SqliteDatabase
from .models import AdminStats, ChatSession, Report, User, UserPreferences


def _prefs_compatible(
    me: User, my_p: UserPreferences, other: User, other_p: UserPreferences
) -> bool:
    if my_p.matching_mode == "preferences":
        if my_p.preferred_gender != "any" and other.gender != my_p.preferred_gender:
            return False
        if (
            my_p.preferred_country != "any"
            and other.country.lower() != my_p.preferred_country.lower()
        ):
            return False
    if other_p.matching_mode == "preferences":
        if other_p.preferred_gender != "any" and me.gender != other_p.preferred_gender:
            return False
        if (
            other_p.preferred_country != "any"
            and me.country.lower() != other_p.preferred_country.lower()
        ):
            return False
    return True


class Repository(Protocol):
    async def get_user_by_telegram_id(self, telegram_id: int) -> User | None: ...
    async def get_user_by_id(self, user_id: int) -> User | None: ...
    async def register_or_get_user(self, telegram_id: int) -> tuple[User, bool]: ...
    async def confirm_user_age(self, telegram_id: int) -> User | None: ...
    async def update_profile(
        self,
        telegram_id: int,
        nickname: str | None = None,
        gender: str | None = None,
        country: str | None = None,
    ) -> User | None: ...
    async def soft_delete_user(self, telegram_id: int) -> bool: ...
    async def get_preferences(self, user_id: int) -> UserPreferences: ...
    async def update_preferences(
        self,
        user_id: int,
        preferred_gender: str | None = None,
        preferred_country: str | None = None,
        interests: str | None = None,
        matching_mode: str | None = None,
    ) -> UserPreferences: ...
    async def get_active_session_for_user(self, user_id: int) -> ChatSession | None: ...
    async def is_in_queue(self, user_id: int) -> bool: ...
    async def remove_from_queue(self, user_id: int) -> bool: ...
    async def cleanup_stale_queue(self, stale_seconds: int) -> int: ...
    async def clear_all_queue(self) -> int: ...
    async def enqueue_or_match(
        self, user_id: int
    ) -> tuple[str, ChatSession | None, User | None]: ...
    async def end_active_session(
        self, user_id: int, reason: str = "stopped"
    ) -> tuple[ChatSession, int] | None: ...
    async def block_user(self, blocker_id: int, blocked_id: int) -> None: ...
    async def create_report(
        self,
        reporter_id: int,
        reported_user_id: int,
        session_id: int | None,
        reason: str,
        description: str = "",
    ) -> Report: ...
    async def set_account_status(
        self, user_id: int, status: str, admin_id: int, reason: str = ""
    ) -> bool: ...
    async def log_moderation_action(
        self, user_id: int, admin_id: int, action: str, reason: str = ""
    ) -> None: ...
    async def list_pending_reports(self, limit: int = 10) -> list[Report]: ...
    async def list_active_user_telegram_ids(self) -> list[int]: ...
    async def get_admin_stats(self) -> AdminStats: ...
    async def is_maintenance_mode(self) -> bool: ...
    async def set_maintenance_mode(self, enabled: bool) -> None: ...
    async def get_access_mode(self, default: str = "testing") -> str: ...
    async def set_access_mode(self, mode: str) -> None: ...
    async def list_failed_sessions(self, limit: int = 20) -> list[ChatSession]: ...


def _sqlite_row_to_user(row: aiosqlite.Row) -> User:
    return User(
        id=row["id"],
        telegram_id=row["telegram_id"],
        nickname=row["nickname"],
        gender=row["gender"],
        country=row["country"],
        age_confirmed=bool(row["age_confirmed"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        last_seen=row["last_seen"],
        account_status=row["account_status"],
    )


def _sqlite_row_to_session(row: aiosqlite.Row) -> ChatSession:
    return ChatSession(
        id=row["id"],
        user_one_id=row["user_one_id"],
        user_two_id=row["user_two_id"],
        started_at=row["started_at"],
        ended_at=row["ended_at"],
        session_status=row["session_status"],
        end_reason=row["end_reason"],
    )


def _sqlite_row_to_prefs(row: aiosqlite.Row) -> UserPreferences:
    return UserPreferences(
        user_id=row["user_id"],
        preferred_gender=row["preferred_gender"],
        preferred_country=row["preferred_country"],
        interests=row["interests"],
        matching_mode=row["matching_mode"],
    )


class SqliteRepository:
    def __init__(self, db: SqliteDatabase) -> None:
        self._db = db

    async def get_user_by_telegram_id(self, telegram_id: int) -> User | None:
        cur = await self._db.conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cur.fetchone()
        return _sqlite_row_to_user(row) if row else None

    async def get_user_by_id(self, user_id: int) -> User | None:
        cur = await self._db.conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        )
        row = await cur.fetchone()
        return _sqlite_row_to_user(row) if row else None

    async def register_or_get_user(self, telegram_id: int) -> tuple[User, bool]:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            row = await cur.fetchone()
            if row:
                if row["account_status"] == "deleted":
                    cur = await conn.execute(
                        """
                        UPDATE users
                        SET account_status = 'active',
                            updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
                            last_seen = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                        WHERE id = ?
                        RETURNING *
                        """,
                        (row["id"],),
                    )
                    row = await cur.fetchone()
                    return _sqlite_row_to_user(row), True
                await conn.execute(
                    "UPDATE users SET last_seen = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') WHERE id = ?",
                    (row["id"],),
                )
                return _sqlite_row_to_user(row), False

            cur = await conn.execute(
                "INSERT INTO users (telegram_id) VALUES (?) RETURNING *",
                (telegram_id,),
            )
            row = await cur.fetchone()
            await conn.execute(
                "INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)",
                (row["id"],),
            )
            return _sqlite_row_to_user(row), True

    async def confirm_user_age(self, telegram_id: int) -> User | None:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                """
                UPDATE users
                SET age_confirmed = 1,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE telegram_id = ?
                RETURNING *
                """,
                (telegram_id,),
            )
            row = await cur.fetchone()
            return _sqlite_row_to_user(row) if row else None

    async def update_profile(
        self,
        telegram_id: int,
        nickname: str | None = None,
        gender: str | None = None,
        country: str | None = None,
    ) -> User | None:
        fields = []
        params: list[object] = []
        if nickname is not None:
            fields.append("nickname = ?")
            params.append(nickname)
        if gender is not None:
            fields.append("gender = ?")
            params.append(gender)
        if country is not None:
            fields.append("country = ?")
            params.append(country)
        if not fields:
            return await self.get_user_by_telegram_id(telegram_id)
        fields.append("updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')")
        params.append(telegram_id)
        sql = f"UPDATE users SET {', '.join(fields)} WHERE telegram_id = ? RETURNING *"
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(sql, tuple(params))
            row = await cur.fetchone()
            return _sqlite_row_to_user(row) if row else None

    async def soft_delete_user(self, telegram_id: int) -> bool:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                "SELECT id FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            row = await cur.fetchone()
            if not row:
                return False
            uid = row["id"]
            await conn.execute("DELETE FROM waiting_queue WHERE user_id = ?", (uid,))
            await conn.execute(
                """
                UPDATE chat_sessions
                SET session_status = 'ended',
                    ended_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
                    end_reason = 'account_deleted'
                WHERE session_status = 'active' AND (user_one_id = ? OR user_two_id = ?)
                """,
                (uid, uid),
            )
            await conn.execute(
                """
                UPDATE users
                SET account_status = 'deleted',
                    nickname = 'Deleted',
                    gender = 'unspecified',
                    country = 'unspecified',
                    age_confirmed = 0,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (uid,),
            )
            return True

    async def get_preferences(self, user_id: int) -> UserPreferences:
        cur = await self._db.conn.execute(
            "SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)
        )
        row = await cur.fetchone()
        if row:
            return _sqlite_row_to_prefs(row)
        async with self._db.immediate_tx() as conn:
            await conn.execute(
                "INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)",
                (user_id,),
            )
            cur = await conn.execute(
                "SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)
            )
            row = await cur.fetchone()
            return _sqlite_row_to_prefs(row)

    async def update_preferences(
        self,
        user_id: int,
        preferred_gender: str | None = None,
        preferred_country: str | None = None,
        interests: str | None = None,
        matching_mode: str | None = None,
    ) -> UserPreferences:
        await self.get_preferences(user_id)
        fields = []
        params: list[object] = []
        if preferred_gender is not None:
            fields.append("preferred_gender = ?")
            params.append(preferred_gender)
        if preferred_country is not None:
            fields.append("preferred_country = ?")
            params.append(preferred_country)
        if interests is not None:
            fields.append("interests = ?")
            params.append(interests)
        if matching_mode is not None:
            fields.append("matching_mode = ?")
            params.append(matching_mode)
        if fields:
            params.append(user_id)
            sql = f"UPDATE user_preferences SET {', '.join(fields)} WHERE user_id = ?"
            async with self._db.immediate_tx() as conn:
                await conn.execute(sql, tuple(params))
        return await self.get_preferences(user_id)

    async def get_active_session_for_user(self, user_id: int) -> ChatSession | None:
        cur = await self._db.conn.execute(
            """
            SELECT * FROM chat_sessions
            WHERE session_status = 'active' AND (user_one_id = ? OR user_two_id = ?)
            LIMIT 1
            """,
            (user_id, user_id),
        )
        row = await cur.fetchone()
        return _sqlite_row_to_session(row) if row else None

    async def is_in_queue(self, user_id: int) -> bool:
        cur = await self._db.conn.execute(
            "SELECT 1 FROM waiting_queue WHERE user_id = ? LIMIT 1", (user_id,)
        )
        return (await cur.fetchone()) is not None

    async def remove_from_queue(self, user_id: int) -> bool:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                "DELETE FROM waiting_queue WHERE user_id = ?", (user_id,)
            )
            return cur.rowcount > 0

    async def cleanup_stale_queue(self, stale_seconds: int) -> int:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                """
                DELETE FROM waiting_queue
                WHERE (julianday('now') - julianday(joined_at)) * 86400.0 > ?
                """,
                (stale_seconds,),
            )
            return cur.rowcount

    async def clear_all_queue(self) -> int:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute("DELETE FROM waiting_queue")
            return cur.rowcount

    async def enqueue_or_match(
        self, user_id: int
    ) -> tuple[str, ChatSession | None, User | None]:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            user_row = await cur.fetchone()
            if (
                not user_row
                or user_row["account_status"] != "active"
                or not user_row["age_confirmed"]
            ):
                return "ineligible", None, None
            me = _sqlite_row_to_user(user_row)

            cur = await conn.execute(
                """
                SELECT * FROM chat_sessions
                WHERE session_status = 'active' AND (user_one_id = ? OR user_two_id = ?)
                LIMIT 1
                """,
                (user_id, user_id),
            )
            active_row = await cur.fetchone()
            if active_row:
                return "already_chatting", _sqlite_row_to_session(active_row), None

            cur = await conn.execute(
                "SELECT 1 FROM waiting_queue WHERE user_id = ? LIMIT 1", (user_id,)
            )
            if await cur.fetchone():
                return "already_waiting", None, None

            cur = await conn.execute(
                "SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)
            )
            my_p_row = await cur.fetchone()
            my_prefs = (
                _sqlite_row_to_prefs(my_p_row)
                if my_p_row
                else UserPreferences(user_id, "any", "any", "", "random")
            )

            cur = await conn.execute(
                """
                SELECT u.*, up.preferred_gender, up.preferred_country, up.interests, up.matching_mode
                FROM waiting_queue wq
                JOIN users u ON u.id = wq.user_id
                LEFT JOIN user_preferences up ON up.user_id = u.id
                WHERE wq.user_id != ?
                  AND u.account_status = 'active'
                  AND u.age_confirmed = 1
                  AND NOT EXISTS (
                      SELECT 1 FROM chat_sessions cs
                      WHERE cs.session_status = 'active'
                        AND (cs.user_one_id = wq.user_id OR cs.user_two_id = wq.user_id)
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM blocked_users b
                      WHERE (b.blocker_id = ? AND b.blocked_id = wq.user_id)
                         OR (b.blocker_id = wq.user_id AND b.blocked_id = ?)
                  )
                ORDER BY wq.joined_at ASC
                """,
                (user_id, user_id, user_id),
            )
            candidates = await cur.fetchall()
            chosen: User | None = None
            for row in candidates:
                other = _sqlite_row_to_user(row)
                other_prefs = UserPreferences(
                    user_id=other.id,
                    preferred_gender=row["preferred_gender"] or "any",
                    preferred_country=row["preferred_country"] or "any",
                    interests=row["interests"] or "",
                    matching_mode=row["matching_mode"] or "random",
                )
                if _prefs_compatible(me, my_prefs, other, other_prefs):
                    chosen = other
                    break

            if chosen:
                await conn.execute(
                    "DELETE FROM waiting_queue WHERE user_id = ?", (chosen.id,)
                )
                cur = await conn.execute(
                    """
                    INSERT INTO chat_sessions (user_one_id, user_two_id, session_status)
                    VALUES (?, ?, 'active')
                    RETURNING *
                    """,
                    (chosen.id, user_id),
                )
                session_row = await cur.fetchone()
                return "matched", _sqlite_row_to_session(session_row), chosen

            snapshot = json.dumps(
                {
                    "matching_mode": my_prefs.matching_mode,
                    "preferred_gender": my_prefs.preferred_gender,
                    "preferred_country": my_prefs.preferred_country,
                }
            )
            await conn.execute(
                """
                INSERT INTO waiting_queue (user_id, preferences_snapshot, status)
                VALUES (?, ?, 'waiting')
                """,
                (user_id, snapshot),
            )
            return "waiting", None, None

    async def end_active_session(
        self, user_id: int, reason: str = "stopped"
    ) -> tuple[ChatSession, int] | None:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                """
                UPDATE chat_sessions
                SET session_status = 'ended',
                    ended_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
                    end_reason = ?
                WHERE session_status = 'active' AND (user_one_id = ? OR user_two_id = ?)
                RETURNING *
                """,
                (reason, user_id, user_id),
            )
            row = await cur.fetchone()
            if not row:
                return None
            session = _sqlite_row_to_session(row)
            partner_id = (
                session.user_two_id
                if session.user_one_id == user_id
                else session.user_one_id
            )
            return session, partner_id

    async def block_user(self, blocker_id: int, blocked_id: int) -> None:
        if blocker_id == blocked_id:
            return
        async with self._db.immediate_tx() as conn:
            await conn.execute(
                "INSERT OR IGNORE INTO blocked_users (blocker_id, blocked_id) VALUES (?, ?)",
                (blocker_id, blocked_id),
            )

    async def create_report(
        self,
        reporter_id: int,
        reported_user_id: int,
        session_id: int | None,
        reason: str,
        description: str = "",
    ) -> Report:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                """
                INSERT INTO reports (reporter_id, reported_user_id, session_id, reason, description)
                VALUES (?, ?, ?, ?, ?)
                RETURNING *
                """,
                (reporter_id, reported_user_id, session_id, reason, description),
            )
            row = await cur.fetchone()
            return Report(
                id=row["id"],
                reporter_id=row["reporter_id"],
                reported_user_id=row["reported_user_id"],
                session_id=row["session_id"],
                reason=row["reason"],
                description=row["description"],
                status=row["status"],
                created_at=row["created_at"],
            )

    async def set_account_status(
        self, user_id: int, status: str, admin_id: int, reason: str = ""
    ) -> bool:
        async with self._db.immediate_tx() as conn:
            cur = await conn.execute(
                """
                UPDATE users
                SET account_status = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                RETURNING id
                """,
                (status, user_id),
            )
            if not await cur.fetchone():
                return False
            if status == "banned":
                await conn.execute("DELETE FROM waiting_queue WHERE user_id = ?", (user_id,))
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET session_status = 'ended',
                        ended_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
                        end_reason = 'banned'
                    WHERE session_status = 'active' AND (user_one_id = ? OR user_two_id = ?)
                    """,
                    (user_id, user_id),
                )
            action = "ban" if status == "banned" else "unban"
            await conn.execute(
                """
                INSERT INTO moderation_actions (user_id, admin_id, action, reason)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, admin_id, action, reason),
            )
            return True

    async def log_moderation_action(
        self, user_id: int, admin_id: int, action: str, reason: str = ""
    ) -> None:
        async with self._db.immediate_tx() as conn:
            await conn.execute(
                """
                INSERT INTO moderation_actions (user_id, admin_id, action, reason)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, admin_id, action, reason),
            )

    async def list_pending_reports(self, limit: int = 10) -> list[Report]:
        cur = await self._db.conn.execute(
            """
            SELECT * FROM reports
            WHERE status = 'pending'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cur.fetchall()
        return [
            Report(
                id=r["id"],
                reporter_id=r["reporter_id"],
                reported_user_id=r["reported_user_id"],
                session_id=r["session_id"],
                reason=r["reason"],
                description=r["description"],
                status=r["status"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    async def list_active_user_telegram_ids(self) -> list[int]:
        cur = await self._db.conn.execute(
            "SELECT telegram_id FROM users WHERE account_status = 'active' AND age_confirmed = 1"
        )
        rows = await cur.fetchall()
        return [r["telegram_id"] for r in rows]

    async def get_admin_stats(self) -> AdminStats:
        c = self._db.conn
        total = (await (await c.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        active = (
            await (
                await c.execute("SELECT COUNT(*) FROM users WHERE account_status = 'active'")
            ).fetchone()
        )[0]
        banned = (
            await (
                await c.execute("SELECT COUNT(*) FROM users WHERE account_status = 'banned'")
            ).fetchone()
        )[0]
        waiting = (
            await (await c.execute("SELECT COUNT(*) FROM waiting_queue")).fetchone()
        )[0]
        active_chats = (
            await (
                await c.execute(
                    "SELECT COUNT(*) FROM chat_sessions WHERE session_status = 'active'"
                )
            ).fetchone()
        )[0]
        completed = (
            await (
                await c.execute(
                    "SELECT COUNT(*) FROM chat_sessions WHERE session_status = 'ended'"
                )
            ).fetchone()
        )[0]
        pending_reports = (
            await (
                await c.execute("SELECT COUNT(*) FROM reports WHERE status = 'pending'")
            ).fetchone()
        )[0]
        return AdminStats(
            total_users=total,
            active_users=active,
            waiting_users=waiting,
            active_chats=active_chats,
            completed_chats=completed,
            pending_reports=pending_reports,
            banned_users=banned,
        )

    async def is_maintenance_mode(self) -> bool:
        cur = await self._db.conn.execute(
            "SELECT value FROM bot_settings WHERE key = 'maintenance_mode'"
        )
        row = await cur.fetchone()
        return bool(row and row["value"] == "true")

    async def set_maintenance_mode(self, enabled: bool) -> None:
        val = "true" if enabled else "false"
        async with self._db.immediate_tx() as conn:
            await conn.execute(
                """
                INSERT INTO bot_settings (key, value) VALUES ('maintenance_mode', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (val,),
            )

    async def get_access_mode(self, default: str = "testing") -> str:
        cur = await self._db.conn.execute(
            "SELECT value FROM bot_settings WHERE key = 'access_mode'"
        )
        row = await cur.fetchone()
        if row and row["value"] in {"testing", "public"}:
            return row["value"]
        return default

    async def set_access_mode(self, mode: str) -> None:
        if mode not in {"testing", "public"}:
            raise ValueError("access_mode must be 'testing' or 'public'")
        async with self._db.immediate_tx() as conn:
            await conn.execute(
                """
                INSERT INTO bot_settings (key, value) VALUES ('access_mode', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (mode,),
            )

    async def list_failed_sessions(self, limit: int = 20) -> list[ChatSession]:
        cur = await self._db.conn.execute(
            """
            SELECT * FROM chat_sessions
            WHERE session_status = 'ended'
              AND end_reason IN ('partner_unreachable', 'banned', 'account_deleted')
            ORDER BY ended_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cur.fetchall()
        return [_sqlite_row_to_session(r) for r in rows]


def _pg_row_to_user(row) -> User:
    return User(
        id=row["id"],
        telegram_id=row["telegram_id"],
        nickname=row["nickname"],
        gender=row["gender"],
        country=row["country"],
        age_confirmed=bool(row["age_confirmed"]),
        created_at=row["created_at"].isoformat(),
        updated_at=row["updated_at"].isoformat(),
        last_seen=row["last_seen"].isoformat(),
        account_status=row["account_status"],
    )


def _pg_row_to_session(row) -> ChatSession:
    return ChatSession(
        id=row["id"],
        user_one_id=row["user_one_id"],
        user_two_id=row["user_two_id"],
        started_at=row["started_at"].isoformat(),
        ended_at=row["ended_at"].isoformat() if row["ended_at"] else None,
        session_status=row["session_status"],
        end_reason=row["end_reason"],
    )


class PostgresRepository:
    """Supabase/PostgreSQL repository using FOR UPDATE SKIP LOCKED for atomic matching."""

    def __init__(self, db: PostgresDatabase) -> None:
        self._db = db

    async def get_user_by_telegram_id(self, telegram_id: int) -> User | None:
        row = await self._db.pool.fetchrow(
            "SELECT * FROM users WHERE telegram_id = $1", telegram_id
        )
        return _pg_row_to_user(row) if row else None

    async def get_user_by_id(self, user_id: int) -> User | None:
        row = await self._db.pool.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
        return _pg_row_to_user(row) if row else None

    async def register_or_get_user(self, telegram_id: int) -> tuple[User, bool]:
        async with self._db.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE telegram_id = $1 FOR UPDATE", telegram_id
                )
                if row:
                    if row["account_status"] == "deleted":
                        row = await conn.fetchrow(
                            """
                            UPDATE users
                            SET account_status = 'active', updated_at = NOW(), last_seen = NOW()
                            WHERE id = $1
                            RETURNING *
                            """,
                            row["id"],
                        )
                        return _pg_row_to_user(row), True
                    await conn.execute(
                        "UPDATE users SET last_seen = NOW() WHERE id = $1", row["id"]
                    )
                    return _pg_row_to_user(row), False
                row = await conn.fetchrow(
                    "INSERT INTO users (telegram_id) VALUES ($1) RETURNING *",
                    telegram_id,
                )
                await conn.execute(
                    "INSERT INTO user_preferences (user_id) VALUES ($1) ON CONFLICT DO NOTHING",
                    row["id"],
                )
                return _pg_row_to_user(row), True

    async def confirm_user_age(self, telegram_id: int) -> User | None:
        row = await self._db.pool.fetchrow(
            """
            UPDATE users SET age_confirmed = TRUE, updated_at = NOW()
            WHERE telegram_id = $1
            RETURNING *
            """,
            telegram_id,
        )
        return _pg_row_to_user(row) if row else None

    async def update_profile(
        self,
        telegram_id: int,
        nickname: str | None = None,
        gender: str | None = None,
        country: str | None = None,
    ) -> User | None:
        fields = []
        params: list[object] = []
        idx = 1
        for col, val in (("nickname", nickname), ("gender", gender), ("country", country)):
            if val is not None:
                fields.append(f"{col} = ${idx}")
                params.append(val)
                idx += 1
        if not fields:
            return await self.get_user_by_telegram_id(telegram_id)
        fields.append("updated_at = NOW()")
        params.append(telegram_id)
        row = await self._db.pool.fetchrow(
            f"UPDATE users SET {', '.join(fields)} WHERE telegram_id = ${idx} RETURNING *",
            *params,
        )
        return _pg_row_to_user(row) if row else None

    async def soft_delete_user(self, telegram_id: int) -> bool:
        async with self._db.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    "SELECT id FROM users WHERE telegram_id = $1", telegram_id
                )
                if not row:
                    return False
                uid = row["id"]
                await conn.execute("DELETE FROM waiting_queue WHERE user_id = $1", uid)
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET session_status = 'ended', ended_at = NOW(), end_reason = 'account_deleted'
                    WHERE session_status = 'active' AND (user_one_id = $1 OR user_two_id = $1)
                    """,
                    uid,
                )
                await conn.execute(
                    """
                    UPDATE users
                    SET account_status = 'deleted', nickname = 'Deleted',
                        gender = 'unspecified', country = 'unspecified',
                        age_confirmed = FALSE, updated_at = NOW()
                    WHERE id = $1
                    """,
                    uid,
                )
                return True

    async def get_preferences(self, user_id: int) -> UserPreferences:
        row = await self._db.pool.fetchrow(
            "SELECT * FROM user_preferences WHERE user_id = $1", user_id
        )
        if not row:
            await self._db.pool.execute(
                "INSERT INTO user_preferences (user_id) VALUES ($1) ON CONFLICT DO NOTHING",
                user_id,
            )
            row = await self._db.pool.fetchrow(
                "SELECT * FROM user_preferences WHERE user_id = $1", user_id
            )
        return UserPreferences(
            user_id=row["user_id"],
            preferred_gender=row["preferred_gender"],
            preferred_country=row["preferred_country"],
            interests=row["interests"],
            matching_mode=row["matching_mode"],
        )

    async def update_preferences(
        self,
        user_id: int,
        preferred_gender: str | None = None,
        preferred_country: str | None = None,
        interests: str | None = None,
        matching_mode: str | None = None,
    ) -> UserPreferences:
        await self.get_preferences(user_id)
        fields = []
        params: list[object] = []
        idx = 1
        for col, val in (
            ("preferred_gender", preferred_gender),
            ("preferred_country", preferred_country),
            ("interests", interests),
            ("matching_mode", matching_mode),
        ):
            if val is not None:
                fields.append(f"{col} = ${idx}")
                params.append(val)
                idx += 1
        if fields:
            params.append(user_id)
            await self._db.pool.execute(
                f"UPDATE user_preferences SET {', '.join(fields)} WHERE user_id = ${idx}",
                *params,
            )
        return await self.get_preferences(user_id)

    async def get_active_session_for_user(self, user_id: int) -> ChatSession | None:
        row = await self._db.pool.fetchrow(
            """
            SELECT * FROM chat_sessions
            WHERE session_status = 'active' AND (user_one_id = $1 OR user_two_id = $1)
            LIMIT 1
            """,
            user_id,
        )
        return _pg_row_to_session(row) if row else None

    async def is_in_queue(self, user_id: int) -> bool:
        val = await self._db.pool.fetchval(
            "SELECT 1 FROM waiting_queue WHERE user_id = $1 LIMIT 1", user_id
        )
        return val is not None

    async def remove_from_queue(self, user_id: int) -> bool:
        res = await self._db.pool.execute(
            "DELETE FROM waiting_queue WHERE user_id = $1", user_id
        )
        return not res.endswith("0")

    async def cleanup_stale_queue(self, stale_seconds: int) -> int:
        res = await self._db.pool.execute(
            "DELETE FROM waiting_queue WHERE joined_at < NOW() - ($1 * INTERVAL '1 second')",
            stale_seconds,
        )
        return int(res.split()[-1])

    async def clear_all_queue(self) -> int:
        res = await self._db.pool.execute("DELETE FROM waiting_queue")
        return int(res.split()[-1])

    async def enqueue_or_match(
        self, user_id: int
    ) -> tuple[str, ChatSession | None, User | None]:
        async with self._db.pool.acquire() as conn:
            async with conn.transaction():
                u_row = await conn.fetchrow(
                    "SELECT * FROM users WHERE id = $1 FOR UPDATE", user_id
                )
                if (
                    not u_row
                    or u_row["account_status"] != "active"
                    or not u_row["age_confirmed"]
                ):
                    return "ineligible", None, None
                me = _pg_row_to_user(u_row)

                active_row = await conn.fetchrow(
                    """
                    SELECT * FROM chat_sessions
                    WHERE session_status = 'active' AND (user_one_id = $1 OR user_two_id = $1)
                    LIMIT 1
                    """,
                    user_id,
                )
                if active_row:
                    return "already_chatting", _pg_row_to_session(active_row), None

                if await conn.fetchval(
                    "SELECT 1 FROM waiting_queue WHERE user_id = $1 LIMIT 1", user_id
                ):
                    return "already_waiting", None, None

                my_p_row = await conn.fetchrow(
                    "SELECT * FROM user_preferences WHERE user_id = $1", user_id
                )
                my_prefs = (
                    UserPreferences(
                        user_id=my_p_row["user_id"],
                        preferred_gender=my_p_row["preferred_gender"],
                        preferred_country=my_p_row["preferred_country"],
                        interests=my_p_row["interests"],
                        matching_mode=my_p_row["matching_mode"],
                    )
                    if my_p_row
                    else UserPreferences(user_id, "any", "any", "", "random")
                )

                candidates = await conn.fetch(
                    """
                    SELECT u.*, up.preferred_gender, up.preferred_country, up.interests, up.matching_mode
                    FROM waiting_queue wq
                    JOIN users u ON u.id = wq.user_id
                    LEFT JOIN user_preferences up ON up.user_id = u.id
                    WHERE wq.user_id != $1
                      AND u.account_status = 'active'
                      AND u.age_confirmed = TRUE
                      AND NOT EXISTS (
                          SELECT 1 FROM chat_sessions cs
                          WHERE cs.session_status = 'active'
                            AND (cs.user_one_id = wq.user_id OR cs.user_two_id = wq.user_id)
                      )
                      AND NOT EXISTS (
                          SELECT 1 FROM blocked_users b
                          WHERE (b.blocker_id = $1 AND b.blocked_id = wq.user_id)
                             OR (b.blocker_id = wq.user_id AND b.blocked_id = $1)
                      )
                    ORDER BY wq.joined_at ASC
                    FOR UPDATE OF wq SKIP LOCKED
                    """,
                    user_id,
                )
                chosen: User | None = None
                for row in candidates:
                    other = _pg_row_to_user(row)
                    other_prefs = UserPreferences(
                        user_id=other.id,
                        preferred_gender=row["preferred_gender"] or "any",
                        preferred_country=row["preferred_country"] or "any",
                        interests=row["interests"] or "",
                        matching_mode=row["matching_mode"] or "random",
                    )
                    if _prefs_compatible(me, my_prefs, other, other_prefs):
                        chosen = other
                        break

                if chosen:
                    await conn.execute(
                        "DELETE FROM waiting_queue WHERE user_id = $1", chosen.id
                    )
                    s_row = await conn.fetchrow(
                        """
                        INSERT INTO chat_sessions (user_one_id, user_two_id, session_status)
                        VALUES ($1, $2, 'active')
                        RETURNING *
                        """,
                        chosen.id,
                        user_id,
                    )
                    return "matched", _pg_row_to_session(s_row), chosen

                snapshot = json.dumps(
                    {
                        "matching_mode": my_prefs.matching_mode,
                        "preferred_gender": my_prefs.preferred_gender,
                        "preferred_country": my_prefs.preferred_country,
                    }
                )
                await conn.execute(
                    """
                    INSERT INTO waiting_queue (user_id, preferences_snapshot, status)
                    VALUES ($1, $2::jsonb, 'waiting')
                    """,
                    user_id,
                    snapshot,
                )
                return "waiting", None, None

    async def end_active_session(
        self, user_id: int, reason: str = "stopped"
    ) -> tuple[ChatSession, int] | None:
        row = await self._db.pool.fetchrow(
            """
            UPDATE chat_sessions
            SET session_status = 'ended', ended_at = NOW(), end_reason = $1
            WHERE session_status = 'active' AND (user_one_id = $2 OR user_two_id = $2)
            RETURNING *
            """,
            reason,
            user_id,
        )
        if not row:
            return None
        session = _pg_row_to_session(row)
        partner_id = (
            session.user_two_id
            if session.user_one_id == user_id
            else session.user_one_id
        )
        return session, partner_id

    async def block_user(self, blocker_id: int, blocked_id: int) -> None:
        if blocker_id == blocked_id:
            return
        await self._db.pool.execute(
            """
            INSERT INTO blocked_users (blocker_id, blocked_id)
            VALUES ($1, $2) ON CONFLICT DO NOTHING
            """,
            blocker_id,
            blocked_id,
        )

    async def create_report(
        self,
        reporter_id: int,
        reported_user_id: int,
        session_id: int | None,
        reason: str,
        description: str = "",
    ) -> Report:
        row = await self._db.pool.fetchrow(
            """
            INSERT INTO reports (reporter_id, reported_user_id, session_id, reason, description)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING *
            """,
            reporter_id,
            reported_user_id,
            session_id,
            reason,
            description,
        )
        return Report(
            id=row["id"],
            reporter_id=row["reporter_id"],
            reported_user_id=row["reported_user_id"],
            session_id=row["session_id"],
            reason=row["reason"],
            description=row["description"],
            status=row["status"],
            created_at=row["created_at"].isoformat(),
        )

    async def set_account_status(
        self, user_id: int, status: str, admin_id: int, reason: str = ""
    ) -> bool:
        async with self._db.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    UPDATE users SET account_status = $1, updated_at = NOW()
                    WHERE id = $2 RETURNING id
                    """,
                    status,
                    user_id,
                )
                if not row:
                    return False
                if status == "banned":
                    await conn.execute(
                        "DELETE FROM waiting_queue WHERE user_id = $1", user_id
                    )
                    await conn.execute(
                        """
                        UPDATE chat_sessions
                        SET session_status = 'ended', ended_at = NOW(), end_reason = 'banned'
                        WHERE session_status = 'active' AND (user_one_id = $1 OR user_two_id = $1)
                        """,
                        user_id,
                    )
                action = "ban" if status == "banned" else "unban"
                await conn.execute(
                    """
                    INSERT INTO moderation_actions (user_id, admin_id, action, reason)
                    VALUES ($1, $2, $3, $4)
                    """,
                    user_id,
                    admin_id,
                    action,
                    reason,
                )
                return True

    async def log_moderation_action(
        self, user_id: int, admin_id: int, action: str, reason: str = ""
    ) -> None:
        await self._db.pool.execute(
            """
            INSERT INTO moderation_actions (user_id, admin_id, action, reason)
            VALUES ($1, $2, $3, $4)
            """,
            user_id,
            admin_id,
            action,
            reason,
        )

    async def list_pending_reports(self, limit: int = 10) -> list[Report]:
        rows = await self._db.pool.fetch(
            "SELECT * FROM reports WHERE status = 'pending' ORDER BY created_at DESC LIMIT $1",
            limit,
        )
        return [
            Report(
                id=r["id"],
                reporter_id=r["reporter_id"],
                reported_user_id=r["reported_user_id"],
                session_id=r["session_id"],
                reason=r["reason"],
                description=r["description"],
                status=r["status"],
                created_at=r["created_at"].isoformat(),
            )
            for r in rows
        ]

    async def list_active_user_telegram_ids(self) -> list[int]:
        rows = await self._db.pool.fetch(
            "SELECT telegram_id FROM users WHERE account_status = 'active' AND age_confirmed = TRUE"
        )
        return [r["telegram_id"] for r in rows]

    async def get_admin_stats(self) -> AdminStats:
        p = self._db.pool
        total = await p.fetchval("SELECT COUNT(*) FROM users")
        active = await p.fetchval(
            "SELECT COUNT(*) FROM users WHERE account_status = 'active'"
        )
        banned = await p.fetchval(
            "SELECT COUNT(*) FROM users WHERE account_status = 'banned'"
        )
        waiting = await p.fetchval("SELECT COUNT(*) FROM waiting_queue")
        active_chats = await p.fetchval(
            "SELECT COUNT(*) FROM chat_sessions WHERE session_status = 'active'"
        )
        completed = await p.fetchval(
            "SELECT COUNT(*) FROM chat_sessions WHERE session_status = 'ended'"
        )
        pending_reports = await p.fetchval(
            "SELECT COUNT(*) FROM reports WHERE status = 'pending'"
        )
        return AdminStats(
            total_users=total,
            active_users=active,
            waiting_users=waiting,
            active_chats=active_chats,
            completed_chats=completed,
            pending_reports=pending_reports,
            banned_users=banned,
        )

    async def is_maintenance_mode(self) -> bool:
        val = await self._db.pool.fetchval(
            "SELECT value FROM bot_settings WHERE key = 'maintenance_mode'"
        )
        return val == "true"

    async def set_maintenance_mode(self, enabled: bool) -> None:
        val = "true" if enabled else "false"
        await self._db.pool.execute(
            """
            INSERT INTO bot_settings (key, value) VALUES ('maintenance_mode', $1)
            ON CONFLICT(key) DO UPDATE SET value = EXCLUDED.value
            """,
            val,
        )

    async def get_access_mode(self, default: str = "testing") -> str:
        val = await self._db.pool.fetchval(
            "SELECT value FROM bot_settings WHERE key = 'access_mode'"
        )
        return val if val in {"testing", "public"} else default

    async def set_access_mode(self, mode: str) -> None:
        if mode not in {"testing", "public"}:
            raise ValueError("access_mode must be 'testing' or 'public'")
        await self._db.pool.execute(
            """
            INSERT INTO bot_settings (key, value) VALUES ('access_mode', $1)
            ON CONFLICT(key) DO UPDATE SET value = EXCLUDED.value
            """,
            mode,
        )

    async def list_failed_sessions(self, limit: int = 20) -> list[ChatSession]:
        rows = await self._db.pool.fetch(
            """
            SELECT * FROM chat_sessions
            WHERE session_status = 'ended'
              AND end_reason IN ('partner_unreachable', 'banned', 'account_deleted')
            ORDER BY ended_at DESC
            LIMIT $1
            """,
            limit,
        )
        return [_pg_row_to_session(r) for r in rows]
