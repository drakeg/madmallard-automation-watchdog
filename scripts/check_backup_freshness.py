#!/usr/bin/env python3
"""Read-only freshness/integrity check for opt-in Watchdog SQLite backups."""
import argparse
import json
import sqlite3
from pathlib import Path
import sys
import time

from scheduled_backup import PATTERN
from backup import verify


def check_backups(directory, *, max_age_hours=48, now=None):
    """Require the newest tool-owned snapshot to be recent and valid.

    Refuse symlinks and ignore unrelated files. The result contains only
    operational metadata, never SQLite rows or secret values.
    """
    if type(max_age_hours) is not int or not 1 <= max_age_hours <= 8760:
        raise ValueError("Maximum age must be an integer from 1 to 8760 hours")
    directory = Path(directory)
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError("Backup directory is missing or unsafe")
    candidates = [
        path for path in directory.iterdir()
        if not path.is_symlink() and path.is_file() and PATTERN.fullmatch(path.name)
    ]
    if not candidates:
        raise ValueError("No scheduler-owned SQLite backups found")
    latest = max(candidates, key=lambda path: (path.stat().st_mtime, path.name))
    current = time.time() if now is None else now
    age = current - latest.stat().st_mtime
    if age < -300:
        raise ValueError("Newest backup has a future modification time")
    if age > max_age_hours * 3600:
        raise ValueError("Newest backup exceeds the configured maximum age")
    checked = verify(latest)
    return {
        "status": "ok",
        "backup": latest.name,
        "age_seconds": max(0, round(age)),
        "max_age_hours": max_age_hours,
        "bytes": checked["bytes"],
        "sha256": checked["sha256"],
        "table_counts": checked["tables"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("/backups"))
    parser.add_argument("--max-age-hours", type=int, default=48)
    args = parser.parse_args()
    try:
        print(json.dumps(check_backups(args.directory, max_age_hours=args.max_age_hours), sort_keys=True))
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
