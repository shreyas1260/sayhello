# Setup & Two-Account Testing

1. Create a separate bot with `@BotFather` (`/newbot`), e.g. `Say Hello`.
2. Copy `.env.example` to `.env`:
   - `SAY_HELLO_BOT_TOKEN`: Your new BotFather token.
   - `DATABASE_URL`: Optional Supabase Postgres URI (`postgresql://...`). Leave blank to use local SQLite (`say_hello.db`).
   - `ADMIN_IDS`: Comma-separated Telegram numeric user IDs for `/admin`.
3. Install & run:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```
4. Test with two separate Telegram accounts:
   - Both send `/start` and tap **✅ I am 18+ and accept the Rules**.
   - Both tap **🔍 Find Someone**, verify `🎉 Stranger found!`, exchange text and media (photo/sticker/voice), and test **⏭ Next**, **🛑 Stop**, and **🚩 Report**.
