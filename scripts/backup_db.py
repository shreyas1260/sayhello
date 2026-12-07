"""Database backup helper for Say Hello (SQLite snapshot or Postgres pg_dump)."""

from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
from core.config import load_settings


def backup_database(output_dir: str = "backups") -> Path:
    cfg = load_settings()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if cfg.database_url:
        dest = out / f"say_hello_pg_{stamp}.sql"
        res = subprocess.run(
            ["pg_dump", cfg.database_url, "-f", str(dest)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"pg_dump failed: {res.stderr.strip()}")
        return dest

    src = Path(cfg.sqlite_path)
    if not src.exists():
        raise FileNotFoundError(f"SQLite DB not found: {src}")
    dest = out / f"say_hello_sqlite_{stamp}.db"
    shutil.copy2(src, dest)
    return dest


if __name__ == "__main__":
    path = backup_database()
    print(f"Backup created: {path}")
