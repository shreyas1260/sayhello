# Test Report

## Automated Suite (`pytest -v`)
Executed with `.venv\Scripts\pytest.exe -v` on `tests/test_say_hello.py` (using SQLite + mocked Telegram Bot API):

- `test_registration_and_invalid_input` — PASSED
- `test_matching_preferences_and_self_match` — PASSED
- `test_concurrent_matching_no_duplicates` — PASSED
- `test_media_and_text_anonymous_forwarding` — PASSED (text, photo, video, voice, sticker via `copy_message`; unsupported document & link moderation; blocked-bot session close)
- `test_reports_blocking_ban_unban_and_restart_recovery` — PASSED
- `test_security_admin_filter_sqli_redaction_and_health` — PASSED

**Result:** `6 passed, 1 warning in 3.14s`

## Pending Manual Verification
- Two-account live Telegram test once `SAY_HELLO_BOT_TOKEN` is set in `.env`.
