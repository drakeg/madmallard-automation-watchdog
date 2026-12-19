# Release policy
Use Semantic Versioning and tag releases only after merged tests and documented notes.
- **Patch** (0.1.1): fixes, dependency/security changes without intentional API changes.
- **Minor** (0.2.0): backward-compatible feature additions (new checks, alerts, UI).
- **Major** (1.0.0, 2.0.0): stable release / breaking configuration, API or data migration.
While pre-1.0, breaking changes may happen between minor versions, explicitly described in changelog.
A release requires: completed Sprint milestone or urgent break/fix; green CI; Docker smoke; security/license review; changelog; rollback/migration steps; tagged commit. No automated production deployment.

## Unreleased
- Add selectable authenticated SMTP-over-TLS notifications (mutually exclusive with webhook), reusing the persistent retry queue; default remains webhook.
- No schema migration, new external Python dependencies or automatic email account provisioning.

- Add on-demand notification history and delivery retry details to operator dashboard (unreleased).

- Add opt-in isolated backup scheduler and verified snapshot rotation; no production/off-host backup configuration or new network service is enabled automatically (unreleased).
- Add static, accessible pilot landing page and optional public-safe inquiry issue form (unreleased, not deployed).

- Add local read-only backup freshness and integrity check with explicit failing exit codes for external monitoring integration (unreleased).

- Add neutral per-installation customer branding with admin-managed name/accent and private PNG logo/favicon persisted in SQLite and used in dashboard, webhook text and SMTP subject (unreleased).

- Add customer-branded, browser-printable monitoring summary with authenticated access, validated output timestamps and redacted evidence (unreleased).

- Add optional customer-domain TLS packaging with pinned Caddy proxy, isolated backend and synthetic HTTPS integration test (unreleased; no public deployment automatically enabled).

- Add optional external-identity forward-auth overlay and fail-closed HTTPS integration tests, without modifying default deployments (unreleased).

- Add non-destructive customer first-run bootstrap and preflight checks, with private generated credentials and isolated integration smoke test (unreleased).

- Add authenticated, database-backed job display-name/output-validation editor (unreleased). Heartbeat IDs, tokens and output mounts remain immutable.
