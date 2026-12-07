"""Controlled maintenance tools for AI-assisted operations and safe deployments."""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from urllib.error import URLError
from urllib.request import urlopen
from core.config import load_settings
from database import (
    PostgresDatabase,
    PostgresRepository,
    SqliteDatabase,
    SqliteRepository,
)

HISTORY_FILE = Path("deployments/history.json")
ERROR_LOG_FILE = Path("logs/say_hello_errors.log")


def _load_history() -> list[dict]:
    if not HISTORY_FILE.exists():
        return []
    return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))


def _save_history(entries: list[dict]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def _git_head() -> str:
    res = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
    )
    return res.stdout.strip() if res.returncode == 0 else "untracked"


async def _open_repo():
    cfg = load_settings()
    if cfg.database_url:
        db = PostgresDatabase(cfg.database_url)
        await db.connect()
        return db, PostgresRepository(db), cfg
    db = SqliteDatabase(cfg.sqlite_path)
    await db.connect()
    return db, SqliteRepository(db), cfg


async def get_production_status() -> dict:
    """Inspect live /health endpoint (if running), DB stats, and latest deployment."""
    cfg = load_settings()
    health_ok = False
    health_payload: dict | str = "unreachable"
    try:
        with urlopen(
            f"http://{cfg.health_host}:{cfg.health_port}/health", timeout=2
        ) as resp:
            health_payload = json.loads(resp.read().decode("utf-8"))
            health_ok = resp.status == 200
    except (URLError, OSError, ValueError):
        pass

    metrics = await inspect_matching_metrics()
    history = _load_history()
    prod = [h for h in history if h.get("environment") == "production"]
    return {
        "health_endpoint_ok": health_ok,
        "health_payload": health_payload,
        "metrics": metrics,
        "current_production_deployment": prod[-1] if prod else None,
    }


def get_recent_errors(limit: int = 50) -> list[str]:
    """Read the last `limit` redacted warning/error lines from the error log."""
    if not ERROR_LOG_FILE.exists():
        return []
    lines = ERROR_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[-limit:]


async def inspect_failed_sessions(limit: int = 20) -> list[dict]:
    """Read-only inspection of sessions that ended unexpectedly (no message content)."""
    db, repo, _ = await _open_repo()
    try:
        sessions = await repo.list_failed_sessions(limit=limit)
        return [
            {
                "session_id": s.id,
                "started_at": s.started_at,
                "ended_at": s.ended_at,
                "end_reason": s.end_reason,
            }
            for s in sessions
        ]
    finally:
        await db.close()


async def inspect_matching_metrics() -> dict:
    """Return queue, session, report, and access/maintenance mode metrics."""
    db, repo, cfg = await _open_repo()
    try:
        s = await repo.get_admin_stats()
        return {
            "total_users": s.total_users,
            "active_users": s.active_users,
            "waiting_users": s.waiting_users,
            "active_chats": s.active_chats,
            "completed_chats": s.completed_chats,
            "pending_reports": s.pending_reports,
            "banned_users": s.banned_users,
            "access_mode": await repo.get_access_mode(cfg.access_mode),
            "maintenance_mode": await repo.is_maintenance_mode(),
        }
    finally:
        await db.close()


def run_test_suite() -> dict:
    """Run automated pytest suite and return pass/fail status + output."""
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "-v"],
        capture_output=True,
        text=True,
    )
    return {
        "passed": res.returncode == 0,
        "returncode": res.returncode,
        "output": (res.stdout + "\n" + res.stderr).strip(),
    }


def create_fix(branch_name: str, description: str) -> dict:
    """Create an isolated fix branch without touching the running production process."""
    res = subprocess.run(
        ["git", "checkout", "-b", branch_name],
        capture_output=True,
        text=True,
    )
    return {
        "ok": res.returncode == 0,
        "branch": branch_name,
        "description": description,
        "detail": (res.stdout or res.stderr).strip(),
    }


def deploy_staging() -> dict:
    """Verify tests pass and record a staging deployment candidate."""
    test_res = run_test_suite()
    if not test_res["passed"]:
        return {"ok": False, "stage": "tests_failed", "tests": test_res}
    entry = {
        "environment": "staging",
        "commit": _git_head(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "verified",
    }
    history = _load_history()
    history.append(entry)
    _save_history(history)
    return {"ok": True, "deployment": entry}


def deploy_production(approved: bool = False) -> dict:
    """Promote to production ONLY when explicitly approved=True and tests pass."""
    if not approved:
        return {
            "ok": False,
            "error": "Explicit user approval (approved=True) is required before production deployment.",
        }
    test_res = run_test_suite()
    if not test_res["passed"]:
        return {"ok": False, "stage": "tests_failed", "tests": test_res}
    entry = {
        "environment": "production",
        "commit": _git_head(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "active",
    }
    history = _load_history()
    history.append(entry)
    _save_history(history)
    return {"ok": True, "deployment": entry}


def rollback_deployment(approved: bool = False) -> dict:
    """Roll back to the previous production deployment ONLY when approved=True."""
    if not approved:
        return {
            "ok": False,
            "error": "Explicit user approval (approved=True) is required before rollback.",
        }
    history = _load_history()
    prod = [h for h in history if h.get("environment") == "production"]
    if len(prod) < 2:
        return {"ok": False, "error": "No previous production deployment to roll back to."}
    target = prod[-2]
    commit = target.get("commit", "")
    if commit and commit != "untracked":
        res = subprocess.run(
            ["git", "checkout", commit], capture_output=True, text=True
        )
        if res.returncode != 0:
            return {"ok": False, "error": res.stderr.strip()}
    entry = {
        "environment": "production",
        "commit": commit,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "rolled_back",
    }
    history.append(entry)
    _save_history(history)
    return {"ok": True, "rolled_back_to": target}
