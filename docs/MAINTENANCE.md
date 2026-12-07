# AI-Assisted Maintenance & Deployment Workflow

## Access Control (Testing -> Public Launch)
- **Initial state:** `ACCESS_MODE=testing` in `.env` restricts registration and matching to `TEST_USER_IDS` and `ADMIN_IDS`.
- **Public launch:** Once two-account testing succeeds, an admin runs `/access public` (persisted in `bot_settings`) or sets `ACCESS_MODE=public` in `.env` to open Say Hello to all Telegram users.

## Controlled Maintenance Tools (`maintenance/tools.py`)
Run via `.\.venv\Scripts\python.exe -m maintenance.cli <tool>`:

| Tool | Purpose | Approval Required |
|---|---|---|
| `get_production_status` | Live `/health`, metrics, current prod commit | No (read-only) |
| `get_recent_errors` | Last redacted lines from `logs/say_hello_errors.log` | No (read-only) |
| `inspect_failed_sessions` | Sessions ended due to disconnect/ban/delete | No (read-only) |
| `inspect_matching_metrics` | Queue, active chats, reports, access/maintenance mode | No (read-only) |
| `run_test_suite` | Runs `pytest -v` | No |
| `create_fix` | Creates an isolated git branch for a fix | No |
| `deploy_staging` | Runs tests & records verified staging build | No |
| `deploy_production` | Records production release (`--approved` required) | **Yes** |
| `rollback_deployment` | Reverts to previous prod commit (`--approved` required) | **Yes** |
