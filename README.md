# Say Hello

**Meet someone new.** — An anonymous 1-on-1 stranger-chat platform for Telegram built with Python 3.12+, `aiogram` 3.x, FastAPI (`/health`), and Supabase PostgreSQL (with local SQLite fallback).

## Quick Start

1. Create a **separate** Telegram bot via `@BotFather` (`/newbot`). Do not reuse Antigravity's control bot token.
2. Copy `.env.example` to `.env` and fill in `SAY_HELLO_BOT_TOKEN` (and optionally `DATABASE_URL` and `ADMIN_IDS`).
3. Run:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```
4. Run tests:
   ```powershell
   .\.venv\Scripts\pytest.exe -v
   ```

See `docs/` for [SETUP.md](docs/SETUP.md), [DATABASE.md](docs/DATABASE.md), [SECURITY.md](docs/SECURITY.md), [ADMIN_GUIDE.md](docs/ADMIN_GUIDE.md), [DEPLOYMENT.md](docs/DEPLOYMENT.md), [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md), and [PROGRESS.md](docs/PROGRESS.md).
