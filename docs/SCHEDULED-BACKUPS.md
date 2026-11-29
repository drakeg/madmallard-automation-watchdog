# Scheduled local backups — opt-in

This repository includes an **optional backup runner** in Docker Compose profile `backup`. It uses the existing SQLite online backup implementation. It is **disabled by default** and is not an off-host, encrypted disaster-recovery solution.

## Configure and activate

1. Keep the main watchdog running normally. Create a **dedicated, access-controlled backup folder** on the host and ensure the container's unprivileged UID 10001 can write to it. The default is `./local-backups`, ignored by Git. Do not place it in a shared/public folder.
2. In the ignored `.env` file, optionally set `WATCHDOG_BACKUP_PATH=/path/to/protected/backups`, `BACKUP_INTERVAL_HOURS=24`, and `BACKUP_RETENTION_DAYS=14`. Valid interval: 1–720 hours; retention: 1–3650 days.
3. Start only the opt-in service with `docker compose --profile backup up -d --build backup`. It shares the watchdog's SQLite volume **read-only** and writes only into the separate backup folder. No tokens, webhooks, SMTP settings, or published ports are supplied to the backup service.
4. Check `docker compose --profile backup logs backup`. A successful run logs a verified snapshot filename, byte count, and rotation count. Run `docker compose --profile backup ps` to check its state.
5. Run the existing `scripts/backup.py verify --file <backup-file>` against a copy in a **separate test environment**. The backup runner does not restore over the live database.
6. To stop scheduling, run `docker compose --profile backup stop backup`. Leave the watchdog service and all volumes intact.

## Safe retention

A new snapshot is verified **before** rotation. Rotation only targets regular files named by this utility (`watchdog-YYYYMMDDTHHMMSSZ-XXXXXXXX.sqlite3`) inside the configured backup directory. It does not follow symlinks, does not touch unrelated files, and always retains the two newest generated snapshots, even if older than the configured retention window.

The directory contains **unencrypted SQLite snapshots** by default. Backups may contain sensitive operational metadata, so use access controls and a customer-approved **encrypted, off-host copy** before production. No cloud account, encryption key, or external backup destination is created here. Rotation is age-based, not storage quota management. Confirm restore capability and customer retention obligations before enabling automated deletion.

## Failure and recovery

If a snapshot fails, the scheduler reports the error and retries no sooner than an hour or the configured interval, whichever is shorter. It does **not** rotate existing backups after a failed snapshot. If the host or Docker daemon is unavailable, this sidecar cannot take backups; independent monitoring of backup freshness remains a future task.

For approved replacement-host recovery, follow [BACKUP-RECOVERY.md](BACKUP-RECOVERY.md). Do not use `docker compose down -v`.

## Check backup freshness

From the repo root run `python3 scripts/check_backup_freshness.py --directory ./local-backups --max-age-hours 48`, or run it with the configured backup destination. The command performs no writes, checks only scheduler-named regular files, validates that the latest snapshot is not stale or corrupt, and returns JSON with exit status 0 (healthy) or 1 (unhealthy). A default 48-hour threshold allows one skipped daily backup, but must be adjusted for the customer's actual schedule and recovery objectives. Run the check from a separate monitoring host and connect nonzero exit codes to an approved alerting channel for independent detection. This local check alone cannot detect failure of its own host or guarantee off-host recovery.
