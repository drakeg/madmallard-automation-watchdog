# Customer onboarding and safe first-run setup

The customer installation initializer creates unique local credentials and starter job configuration without replacing an existing installation. Python standard library only; no Docker, cloud resources or external calls during initialization.

## Fresh checkout

Use the repository directory containing compose.yml, .env.example, and jobs.example.json. Run:

    python3 scripts/customer_setup.py --init --dry-run
    python3 scripts/customer_setup.py --init
    python3 scripts/customer_setup.py --check

The initializer writes only .env and jobs.json with owner-only permissions (0600 on POSIX). It refuses existing files or symlink targets. Tokens are independent and never printed. Default binding is 127.0.0.1:18765.

An explicitly authorized trusted LAN test can select a wider bind:

    python3 scripts/customer_setup.py --init --bind 0.0.0.0 --port 18765

Never expose HTTP Basic credentials to the public Internet. See docs/CUSTOMER-TLS.md and docs/AUTH-GATEWAY.md for optional customer-domain TLS and customer-managed identity controls.

## Finish customer setup before deployment

1. Replace the two synthetic jobs in jobs.json with real jobs (one to five), schedules and output checks. Assign unique per-job tokens; do not use ADMIN_TOKEN for jobs.
2. Note: the current Compose template explicitly maps two example JOB_* variables. Additional job token environment variables require explicit customer Compose mappings until browser-managed jobs are implemented.
3. Configure read-only output mounts for authorized customer files. Do not reuse synthetic demo mounts for a real workload.
4. Configure outbound notifications and agree on escalation owners.
5. Run the setup --check command. A warning about example jobs means the installation is NOT customer-ready.
6. Review Docker port exposure. On the intended customer host, run docker compose config -q, then docker compose up -d --build. Verify health and synthetic failure/recovery acceptance drills.
7. Configure display name, accent and logo through the authenticated dashboard and verify branded report and notifications.

## Existing installation

Never rerun --init where .env or jobs.json exists. Use --check, which never changes configuration, tokens or customer SQLite data. Preserve the named database volume. Do not delete existing customer volumes to recover from setup errors.

The checker refuses placeholder tokens and world-readable .env files on POSIX. If credentials were exposed, rotate them through an approved recovery workflow.

## Testing

Run python3 -m unittest tests.test_customer_setup -v and bash scripts/ci_customer_setup_smoke.sh. The smoke script uses a disposable directory and does not inspect or alter any real customer configuration or volumes.

Remaining priorities: a native first-owner wizard and GUI editing of job credentials, output mounts, notification channels, and customer roles.

## Edit monitored jobs from the dashboard

Once jobs have been provisioned and their read-only output directories are
mounted, use Job output checks on the authenticated dashboard to change
an existing job's display name, check type (nonempty file or CSV with
records), relative output path, and maximum age. Changes are stored in
SQLite and survive container restarts without writing to the read-only
jobs.json file. They take effect immediately on subsequent checks.

The editor does not change heartbeat IDs, per-job tokens, output mounts,
or add/remove jobs. It does not allow disabling an existing output check.
These provisioning changes still require an authorized host administrator.
PUT /api/admin/jobs/{job-id}/details requires admin auth, a same-origin
intent header X-Watchdog-Action: update-job-details and JSON fields:
name, output_type, output_path, max_age_seconds. Paths must remain in the
approved /outputs mount. Never place tokens in these fields.
