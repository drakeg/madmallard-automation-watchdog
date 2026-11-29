#!/usr/bin/env python3
"""Opt-in backup runner: snapshot SQLite and rotate only this tool's old files."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

from backup import backup, verify

PATTERN = re.compile(r"^watchdog-\d{8}T\d{6}Z-[a-f0-9]{8}\.sqlite3$")


def rotate(directory, *, now=None, retention_days=14, keep_at_least=2):
    """Remove only tool-generated old backups, retaining at least two copies."""
    if not 1 <= retention_days <= 3650:
        raise ValueError("Retention days must be between 1 and 3650")
    if keep_at_least < 2:
        raise ValueError("At least two copies must be kept")
    directory = Path(directory)
    cutoff = (time.time() if now is None else now) - retention_days * 86400
    candidates = sorted(
        (p for p in directory.iterdir()
         if p.is_file() and not p.is_symlink() and PATTERN.fullmatch(p.name)),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    removed = []
    for item in candidates[keep_at_least:]:
        if item.stat().st_mtime < cutoff:
            item.unlink()
            removed.append(item.name)
    return removed


def run_once(source, directory, *, now=None, retention_days=14):
    source = Path(source)
    directory = Path(directory)
    if not source.is_file():
        raise ValueError("Source SQLite database is missing")
    directory.mkdir(parents=True, exist_ok=True)
    moment = datetime.fromtimestamp(time.time() if now is None else now, timezone.utc)
    name = "watchdog-" + moment.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8] + ".sqlite3"
    destination = directory / name
    result = backup(source, destination)
    # Verify the named final artifact before allowing rotation.
    if verify(destination)["sha256"] != result["sha256"]:
        raise ValueError("Completed backup checksum mismatch")
    removed = rotate(directory, now=now, retention_days=retention_days)
    return destination, result, removed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="/data/watchdog.sqlite3")
    parser.add_argument("--directory", default="/backups")
    parser.add_argument("--interval-hours", type=int, default=24)
    parser.add_argument("--retention-days", type=int, default=14)
    parser.add_argument("--once", action="store_true", help="One backup, no long-running schedule")
    args = parser.parse_args()
    if not 1 <= args.interval_hours <= 720:
        parser.error("--interval-hours must be between 1 and 720")
    if not 1 <= args.retention_days <= 3650:
        parser.error("--retention-days must be between 1 and 3650")
    while True:
        try:
            destination, summary, removed = run_once(
                args.source, args.directory, retention_days=args.retention_days
            )
            print(
                f"Verified snapshot {destination.name}: {summary['bytes']} bytes, "
                f"{len(removed)} expired owned copies rotated", flush=True
            )
        except (OSError, ValueError) as exc:
            print("Backup failed:", type(exc).__name__, str(exc), file=sys.stderr, flush=True)
            if args.once:
                return 1
            time.sleep(min(args.interval_hours * 3600, 3600))
            continue
        if args.once:
            return 0
        time.sleep(args.interval_hours * 3600)


if __name__ == "__main__":
    raise SystemExit(main())
