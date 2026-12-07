# Database Architecture

- **Supabase PostgreSQL:** Applied migration [001_initial_schema.sql](../database/migrations/001_initial_schema.sql) to Supabase project `drogteaxxxbosvnowcrt` (`db.drogteaxxxbosvnowcrt.supabase.co`).
- **Tables:** `users`, `user_preferences`, `waiting_queue`, `chat_sessions`, `blocked_users`, `reports`, `moderation_actions`, `bot_statistics`, `bot_settings`.
- **Concurrency:** `PostgresRepository` uses `SELECT ... FOR UPDATE OF wq SKIP LOCKED` inside a transaction; `SqliteRepository` uses `BEGIN IMMEDIATE` + `asyncio.Lock`.
- **Row Level Security:** Enabled on all 9 tables with no `anon`/`authenticated` policies; only server-side Postgres credentials can access data.
