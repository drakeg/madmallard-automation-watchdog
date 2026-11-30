#!/usr/bin/env bash
# Synthetic-only backup smoke. Never connects to or modifies a user database.
set -euo pipefail
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
mkdir -p "$root/data" "$root/backups"
python3 - "$root/data/watchdog.sqlite3" <<'PY'
from pathlib import Path
import sqlite3
import sys
with sqlite3.connect(sys.argv[1]) as db:
    for table in ("events", "alerts", "notification_queue", "job_settings"):
        db.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, details TEXT)')
    db.execute("INSERT INTO events(details) VALUES ('synthetic')")
PY
# Synthetic CI directory only; the production setup requires a private writable directory.
chmod 755 "$root/data"
chmod 777 "$root/backups"
docker build -q -t madmallard-watchdog-backup-smoke .
docker run --rm --network none --read-only -e PYTHONDONTWRITEBYTECODE=1 \
  --user 10001:10001 \
  --mount "type=bind,source=$root/data,target=/data,readonly" \
  --mount "type=bind,source=$root/backups,target=/backups" \
  --entrypoint python madmallard-watchdog-backup-smoke \
  /app/scripts/scheduled_backup.py --once --source /data/watchdog.sqlite3 \
  --directory /backups --retention-days 14
files=("$root"/backups/watchdog-*.sqlite3)
[[ "${#files[@]}" -eq 1 ]]
docker run --rm --network none --read-only -e PYTHONDONTWRITEBYTECODE=1 \
  --user 10001:10001 \
  --mount "type=bind,source=$root/backups,target=/backups,readonly" \
  --entrypoint python madmallard-watchdog-backup-smoke \
  /app/scripts/backup.py verify --file "/backups/$(basename "${files[0]}")" \
  | python3 -c 'import json,sys; assert json.load(sys.stdin)["tables"]["events"] == 1'
docker run --rm --network none --read-only -e PYTHONDONTWRITEBYTECODE=1 \
  --user 10001:10001 \
  --mount "type=bind,source=$root/backups,target=/backups,readonly" \
  --entrypoint python madmallard-watchdog-backup-smoke \
  /app/scripts/check_backup_freshness.py --directory /backups --max-age-hours 48 \
  | python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "ok"'
echo "Synthetic Docker backup, verification and freshness checks succeeded"
