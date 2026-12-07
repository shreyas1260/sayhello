# Admin Guide

Only Telegram IDs listed in `ADMIN_IDS` can run admin commands:
- `/admin` — Command overview
- `/stats`, `/users`, `/active`, `/queue` — Platform counts & maintenance status
- `/reports` — Latest 10 pending reports (never exposes private chat logs)
- `/ban <internal_user_id> [reason]` / `/unban <internal_user_id> [reason]`
- `/broadcast <message>` — Prompts for inline confirmation before sending
- `/maintenance <on|off>` — Pauses new matchmaking during maintenance
- `/logs` — Logging/redaction status
