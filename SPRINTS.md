# Sprint plan

## Sprint 0 — Foundation (merged 2026-11-19, PR #1)
- [x] Independent public repository, license, contribution process
- [x] Python standard-library HTTP service and durable SQLite events
- [x] Isolated Docker Compose configuration and configurable LAN port
- [x] Missed run, explicit failure, output freshness and nonempty CSV checks
- [x] Synthetic demo, baseline unit tests, README and initial release policy
- [x] Build and start Docker container; confirm two output-validated synthetic success pings
- [x] Verify restart persistence and failure/missed-run notifications on connected host
- [x] Add CI pipeline and review first PR

**Definition of done:** clean tests, Docker smoke tests, no real customer data, documented threat model, reviewable PR.

## Sprint 1 — Pilot readiness (active, 2026-11-20)
- [x] Adopt complete Mad Mallard development, delivery, commercial and GitHub standards in AGENTS.md and CONTRIBUTING.md
- [x] Audit stack and add verified, dynamic README badges (PR #6)
- [x] Document badge maintenance and add automated CI validation
- [x] Browser Basic authentication without embedding credentials in URLs
- [x] Authenticated per-job interval/grace editor with persisted, validated changes
- [x] Recovery webhook and HTTPS-only external webhook destination checks
- [x] Persist webhook notifications and retry transient delivery failures with bounded backoff
- [x] SMTP over verified TLS as an alternative to generic webhook routing
- [x] Synthetic missed/failure/recovery, output-failure and loopback webhook integration tests
- [x] Live container restart, authorized dashboard/API, and persisted job-event verification
- [x] Admin-only, redacted CSV event-evidence export
- [x] Configurable retention with pending-alert preservation and delivery status metrics
- [x] Per-job delivery history and alert aging endpoint
- [x] Safe SQLite online backup and isolated restore verification
- [x] SMTP transport, validated configuration, and retry-queue integration
- [ ] Provider-specific webhooks and customer-approved encrypted off-host backups
- [x] Customer onboarding and recovery checklist

## Sprint 2 — Commercial validation and operator UX (active, 2026-11-21)
- [x] Opt-in local SQLite backup scheduler with verified snapshots, bounded retention and isolation (PR #21)
- [x] Read-only backup freshness checker: stale, missing, corrupt snapshot detection and nonzero exit
- [x] View recent notification delivery attempts and alert age in the dashboard
- [x] Draft $399 pilot offer, scope and qualification worksheet (PR #18)
- [x] Synthetic customer demonstration script (PR #18)
- [x] Build static customer pilot page and public-safe GitHub inquiry form (publication pending)
- [ ] Five evidence-based prospects (no automated outreach)
- [ ] Feedback and time-to-delivery tracking
- [ ] Go/no-go decision based on written pilot acceptance

- [x] Start white-label customer branding: persisted display name/accent/logo and branded dashboard, webhook and SMTP content
- [x] Admin-only printable HTML monitoring summary with customer branding and redacted evidence
- [x] Opt-in customer-domain/TLS Compose overlay with pinned Caddy proxy and isolated HTTPS smoke test
- [x] Opt-in external identity gateway in front of TLS deployment with dual-auth and fail-closed integration tests
- [x] Safe first-run installer and read-only customer configuration checks (issue #29)
- [ ] Production identity provider integration and user-acceptance verification; optional fully generated PDF export

## Later backlog
- [ ] Multi-host installation
- [ ] Scheduler-specific adapters (cron, systemd timers, container jobs)
- [ ] Kubernetes deployment manifests, ECS task definition and ECR publishing workflow

## Sprint 3 — Customer administration (active)
- [x] Admin GUI updates existing job names, file/CSV output checks and freshness thresholds (issue #31)
- [x] Database persistence and restart verification; no tokens returned by admin API
- [x] Validate relative output paths; preserve mandatory checks and credential/mount boundaries
- [ ] Customer-approved job creation and credential rotation
- [ ] Notification settings and first-owner onboarding without static environment secrets
