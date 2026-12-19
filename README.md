# Mad Mallard Automation Watchdog

[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](Dockerfile)
[![SQLite](https://img.shields.io/badge/SQLite-database-003B57?logo=sqlite&logoColor=white)](watchdog.py)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](compose.yml)

[![CI](https://github.com/drakeg/madmallard-automation-watchdog/actions/workflows/ci.yml/badge.svg)](https://github.com/drakeg/madmallard-automation-watchdog/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/drakeg/madmallard-automation-watchdog)](LICENSE)
[![Issues](https://img.shields.io/github/issues/drakeg/madmallard-automation-watchdog)](https://github.com/drakeg/madmallard-automation-watchdog/issues)
[![Pull Requests](https://img.shields.io/github/issues-pr/drakeg/madmallard-automation-watchdog)](https://github.com/drakeg/madmallard-automation-watchdog/pulls)


Standalone, open-source MVP for the **Five-Job Automation Watchdog Setup** service. Detects **missed completions**, explicit job failures, and business-output failures. Designed for isolated customer-owned Docker/Linux installs; **not affiliated with Healthchecks.io**.

## Safer first-run customer setup

A new customer checkout can use python3 scripts/customer_setup.py --init
to generate private credentials and starter job configuration instead of copying
placeholder tokens. Run --init --dry-run first and --check afterward.
The installer defaults to loopback (127.0.0.1) and refuses to replace any
existing configuration; it does not start containers or configure real
customer jobs. See the [customer onboarding guide](docs/CUSTOMER-ONBOARDING.md)
for customer job setup, access controls, branded dashboard setup and readiness
checks. Existing deployments should use --check rather than re-initializing.

## Quick start (local test only)

```bash
cp .env.example .env
# Replace all three placeholder tokens with strong random values (e.g. python3 -c 'import secrets; print(secrets.token_urlsafe(36))').
cp jobs.example.json jobs.json
docker compose up --build -d
bash scripts/demo.sh
docker compose ps
```

Browser dashboard: `http://<LAN_HOST_IP>:18765/` — sign in when prompted using username `admin` and password equal to `ADMIN_TOKEN` from the local, ignored `.env` file. API: `/api/status` accepts `Authorization: Bearer <ADMIN_TOKEN>`; Basic authentication also works for the dashboard. Browser Basic credentials are **not encrypted over HTTP**; use only on a trusted lab network, and place the application behind TLS and access controls before customer use. This is intentionally **not** a public website. LAN binding is configurable via WATCHDOG_BIND (default 0.0.0.0). Do not forward this port to the internet; use TLS plus access control for any remote production access.

Compose uses the existing Docker bridge network, avoiding address-pool allocation on crowded test hosts. The monitor runs with its own SQLite volume and read-only access to synthetic outputs. No shared databases, cross-app authentication, or dependencies on other Mad Mallard projects.

### Browser-managed job validation

The authenticated dashboard can update an existing job's display name,
output-check type, relative filename and freshness limit. These values
persist in SQLite; tokens and job IDs remain unchanged. Paths stay inside
the authorized read-only output mount, and existing validation cannot be
disabled. See [customer onboarding](docs/CUSTOMER-ONBOARDING.md).

### API

- `POST /api/{job-id}/start` — job started, informational only
- `POST /api/{job-id}/success` — validates configured file and records completion only if valid (422 otherwise)
- `POST /api/{job-id}/failure` — immediately raises an alert
- `GET /api/status` — admin-only JSON snapshot and delivery counters
- `GET /api/admin/jobs` — administrator-only, redacted schedules
- `PUT /api/admin/jobs/{job-id}` — admin-only update to `interval_seconds` and `grace_seconds` (JSON, intent header required)
- `GET /api/jobs/{job-id}/delivery` — admin-only, latest 30 delivery attempts and alert age
- `GET /api/report.csv` — admin-only CSV export of the latest 5,000 job events (UTC timestamps, no business output)

Each POST uses `Authorization: Bearer <job-specific-token>`. GET uses separate `ADMIN_TOKEN`. The server checks schedule interval + grace against last output-validated success. An active alert clears only after a valid success; recovery also sends a webhook message when configured. Webhook failures are stored in the local SQLite notification queue and retried with exponential backoff (5–300 seconds) across service restarts; delivery is at-least-once, so webhook receivers should tolerate duplicates. Webhook provider compatibility must be tested. HTTPS is required for external webhook URLs (HTTP loopback is permitted for synthetic tests). Alerts persist in SQLite across restarts; reboot resets the first-run timer for never-completed jobs. A webhook can receive JSON alert objects with job ID/reason only. Both alerts and recoveries are queued when a webhook is configured. Webhook provider compatibility and TLS must be checked before customer use.

### Instrument a scheduled job

Run your actual task first, then POST `success` **only when its business output is complete**. POST `failure` if it errors. Configure interval/grace to the real completion cadence. For output checks, mount a designated output folder read-only and choose `type: csv` (requires a header and at least one record) or `type: file` (nonempty). Each check rejects stale files beyond `max_age_seconds`. This checks existence, freshness and rows; it does not prove contents are semantically correct.

### Demo and testing

```bash
python3 -m unittest discover -s tests -v
docker compose config
bash scripts/demo.sh
```

To show a synthetic failed job, POST `failure`; to show a missed run, omit the success ping past the configured interval + grace. Reconfigure intervals for a longer production cadence and do not trigger alarms on real workloads during demos. Use `docker compose down` without `-v` to retain alert history.

### Constraints

At most five jobs on one host per pilot. No automatic job repair, incident response, outbound customer data, guaranteed uptime or production failover. For independent outage detection, deploy the monitor on a separate host from the jobs in production. An HTTP heartbeat without an output check is **not** sufficient proof of business success.

See the [pilot recovery and handoff runbook](docs/PILOT-RUNBOOK.md).

See [SPRINTS.md](SPRINTS.md), [BACKLOG.md](BACKLOG.md), [RELEASES.md](RELEASES.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [AGENTS.md](AGENTS.md). Licensing: MIT; third-party base image and dependency terms require review for releases.

### Safe test protocol

1. Ensure `.env` and `jobs.json` remain untracked. Run `docker compose up --build -d`.
2. Run `bash scripts/demo.sh` to create synthetic output and show two valid completions.
3. Open the browser dashboard using `admin` and the local `ADMIN_TOKEN` credential.
4. For failures and recovery run `python3 -m unittest discover -s tests -v` (the integration suite creates isolated temporary databases and a loopback webhook listener; it does not affect live monitoring jobs).
5. Check container health with `docker compose ps`; avoid `docker compose down -v` because it erases alert history.

The initial dashboard is deliberately simple: no public session cookies, no signup, no multi-user management. Do not put the admin token in URLs or logs.

### Delivery and availability limitations

The outbox retains delivered records for auditing until a retention policy is implemented. A disconnected or misconfigured webhook will continue retrying, so investigate logs if notifications are not arriving. Monitoring is still co-located with the jobs in this demo; for customer production monitoring, move this service to a separate host and configure TLS. No outbound network traffic occurs when WEBHOOK_URL is unset.

### Pilot evidence report

Export `/api/report.csv` with the admin token using a Bearer Authorization header or browser Basic authentication. The report lists job IDs, event types, UTC times and diagnostic summaries; it never includes actual customer output files or heartbeat tokens. The export is intended for a short pilot handoff, not a guarantee of business outcome correctness.

### Retention and delivery visibility

`RETENTION_DAYS` defaults to **90** (valid range 1–3650). A daily sweep removes old job events and **delivered** notification records, but **never undelivered notifications**; this prevents a prolonged webhook outage from silently discarding alerts. Set retention based on the customer's contract and data policy. Use backups for historical evidence before reducing retention; scheduled pruning is irreversible. The authenticated dashboard and `/api/status` show pending, retrying, and delivered notification counts. Empty counts when no webhook is configured are expected.

### Operator configuration

The authenticated dashboard includes a schedule table. Update an existing job's completion interval (minimum 5 seconds) or grace window (minimum 0 seconds) and select **Save**. Changes are written to the independent watchdog SQLite database and survive container restarts. The original `jobs.json` and credentials remain unchanged; newly added/removed jobs still require updating the protected `jobs.json` and restarting the container. Use the per-job delivery API to inspect notification attempts and current alert age; it is not exposed anonymously. Browser credentials must be used behind a trusted TLS endpoint for customer production.

### SQLite backup and recovery

See the [backup and recovery guide](docs/BACKUP-RECOVERY.md) for verified online backups and isolated restore procedures.

### SMTP delivery (alternative to webhooks)

`NOTIFICATION_CHANNEL` defaults to `webhook`, preserving existing behavior. For an operator-owned email destination, set `NOTIFICATION_CHANNEL=smtp` and provide `SMTP_HOST`, `SMTP_PORT=465`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, and `SMTP_TO` in the ignored local `.env` file. The transport uses implicit TLS with certificate verification and authenticated SMTP; it does **not** fall back to cleartext. Restart only the watchdog Compose service after changing these variables. No hosted mail service or provider account is created by this project.

Choose exactly one notification transport per installation. Both transports use the existing durable notification queue, exponential retries, and the same delivery/alert audit. Changing transport while messages are pending may deliver those messages through the new transport; verify pending messages first. A credential or network failure leaves the notification queued for retry. SMTP email includes only the job identifier and diagnostic reason, not the output file or the configured credentials. For a customer installation, confirm email routing, sender authorization, privacy, and costs before enabling SMTP. The tests use mocks and do not send real mail.

### Dashboard notification history

The authenticated dashboard offers a **History** button for each monitored job. It loads up to 30 notifications only when requested, with active alert age, delivery state, retry count and next attempt. Diagnostic strings are inserted as text, never HTML. The per-job API remains administrator-only.

### Optional scheduled backups

An isolated, **disabled-by-default** Compose profile runs verified SQLite snapshots with configurable intervals and conservative retention. Use `docker compose --profile backup up -d --build backup` only after configuring a private, writable host backup directory. The service has no network access and receives no watchdog tokens. Local snapshots are **not encrypted or off-host by default**; production requires a customer-approved encrypted/off-host copy and restore drill. See [scheduled-backup configuration](docs/SCHEDULED-BACKUPS.md).

### Customer pilot landing page (preview only)

A responsive, dependency-free pilot page is included in [`site/`](site/index.html), with scope, exclusions, an explicitly unvalidated $399 price hypothesis, and a non-sensitive GitHub issue inquiry path. To preview without deploying anything, run `python3 -m http.server 8057 --directory site` from the repo root, then open `http://localhost:8057/`. GitHub Pages publishing and a branded domain are **not configured or verified**. Do not publicly launch, accept payment, or collect sensitive customer details until an appropriate contact and privacy process is approved.

### Verify backup freshness

The optional [read-only freshness checker](scripts/check_backup_freshness.py) reports JSON and exits nonzero when the newest scheduler-owned SQLite snapshot is missing, stale, corrupt, or unsafe. It verifies SQLite integrity and required tables, ignores symlinks and unrelated files, and never writes to the backup directory. Example on an authorized host: `python3 scripts/check_backup_freshness.py --directory ./local-backups --max-age-hours 48`. The monitoring system may invoke it and alert on a nonzero exit. This is not independent monitoring unless run outside the backed-up host; see [backup procedures](docs/SCHEDULED-BACKUPS.md). No external notification service is configured by this feature.

### Customer branding (first white-label increment)

Each watchdog installation now starts with a neutral **Automation Monitor** title instead of a vendor-branded dashboard. An authenticated operator can set the **display name, accent color, and a local PNG logo** under **Brand settings**; these values are stored in the existing SQLite database, persist across container restarts, and apply to the browser title, dashboard heading/theme, SMTP subject lines and webhook `text` fields. The optional PNG is limited to 64 KiB and 2048 pixels per dimension, stored in a separate SQLite asset table, and served only to authenticated browsers as the dashboard logo and favicon. SVG and remote image URLs are not accepted. No new infrastructure, credentials, or cloud account is necessary. The admin API is `GET /api/admin/branding` and `PUT /api/admin/branding` (requires admin authentication, JSON, and the `X-Watchdog-Action: update-branding` intent header). Names are HTML escaped; colors are restricted to hex values. Existing installations receive the neutral default until a customer brand is saved.

**Not yet a complete white-label package:** branded CSV/PDF reports, a custom domain/TLS onboarding flow, alternate login screens and integrated third-party component branding remain backlog items. The project retains its upstream MIT license and copyright notices in distribution. Each third-party component must be reviewed for licenses and trademarks before bundled commercialization. The public Mad Mallard Solutions marketing page intentionally retains the seller's brand and is separate from the customer's application.

### Customer-branded printable monitoring summary

Authenticated operators can open `/api/report.html` from the dashboard to view a printable monitoring summary. The report uses the installation's saved customer name, accent color and (when configured) its private PNG logo. It shows each configured job's current monitoring state, last validated success, event count and active alert reason. Use the browser's Print command to save a PDF locally; no external PDF generation or paid service is required.

This **does not** export raw output files, heartbeat credentials, notification recipients, or individual event details. The report is an operational snapshot, not proof of business correctness or an SLA. It inherits the application's Basic/Bearer admin authentication and requires TLS before customer use. Only the event CSV provides historical details, and that export remains unchanged.

### Optional customer-domain HTTPS

For a customer-approved deployment, the opt-in [Compose TLS overlay](compose.tls.yml)
runs a customer-domain Caddy proxy with automatic public certificate management
and keeps the backend accessible only on host loopback. The default LAN Compose
configuration is unaffected. Read the [domain/TLS operations guide](docs/CUSTOMER-TLS.md)
for DNS, certificate, access-gateway, rollback, licensing and security requirements.
The deployment must not be exposed to the public Internet until access controls
appropriate to the customer are in place. The synthetic localhost-only Docker
test is `bash scripts/ci_tls_smoke.sh`.

### Customer-managed identity gateway (optional)

An additional [external authorization adapter](compose.auth-gateway.yml)
integrates a customer-owned identity/SSO gateway ahead of the HTTPS
reverse proxy while retaining the application's own admin authentication.
See the [gateway setup, security and rollback guide](docs/AUTH-GATEWAY.md).
This does not bundle an identity provider, create accounts, implement MFA
inside the app or automatically open access to the internet.
Run the isolated `bash scripts/ci_gateway_smoke.sh` smoke test to
exercise approval, denial and gateway outage behavior.
