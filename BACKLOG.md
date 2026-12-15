# Product backlog
| Priority | Item | Sprint | Acceptance |
| --- | --- | --- | --- |
| P0 | Verify Compose + alerts + persistence on Mac | 0 | One real container, three synthetic fault scenarios |
| P0 | CI lint/test/Compose validation | 0 | PR checks green |
| P0 | Harden dashboard auth for browsers | 1 | Browser Basic auth implemented; TLS required for customer use |
| P0 | Webhook delivery retries and audit | 1 | Recovery notification and restart-safe retries tested; retention and aggregate metrics implemented; per-job delivery audit and alert age implemented; online backup verified; off-host automation pending |
| P1 | Report export | 1 | Admin-only redacted CSV and customer-branded printable summary implemented; branded downloadable PDF remains optional |
| P1 | Client runbook | 1 | Recovery and customer handoff checklist documented |
| P1 | Pilot landing page | 2 | Static responsive page + safe inquiry form implemented; actual publication and contact workflow pending |
| P2 | Kubernetes/EKS templates | Later | No cloud provisioning by default |
| P2 | ECS/ECR templates | Later | Opt-in deployment, no paid resources |
Contributions are triaged as break/fix, active-sprint, or backlog. Do not expand scope without an issue.

- P2: Adopt machine-readable badge conventions from `drakeg/madmallard-repository-standards` when available; do not silently import unverified standards.

- P1: Configure customer-approved encrypted off-host backup destination, restore drill and **independent remote** freshness monitoring; local freshness checker and opt-in scheduling implemented.

- P2: Add provider-specific webhook formats only if pilot integrations demand them; keep the generic webhook default.

- Completed Sprint 2: Authenticated on-demand per-job notification history in dashboard.

- P0 (active Sprint 2): White-label acceptance: neutral app defaults and per-installation configurable name/accent/PNG logo applied to dashboard and notification transports; persist across restarts and test escaping/auth. Branded reports, domain/TLS workflow and integration-specific licensing audit remain P1.

- Completed Sprint 2: Admin-only printable customer-branded monitoring report with escaped labels and no raw business output.

- Completed Sprint 2: Optional customer-domain HTTPS Compose deployment with loopback backend, pinned Caddy reverse proxy, persistent certificates, synthetic TLS integration test, onboarding and rollback guide. External access remains opt-in.
- P1: Add customer-approved access gateway or MFA/SSO support for public internet deployments; production DNS, ACME issuance and proxy failure alerting remain unverified.

- Completed Sprint 2: Optional customer-managed Caddy forward-auth gateway adapter with synthetic authorized, denied, and unavailable-gateway tests. The application administrator credential remains required.
- P1: Validate specific customer identity provider (Authelia, Authentik or equivalent), MFA policy, session expiry, login redirects, and recovery with customer-approved infrastructure. No bundled identity provider or public exposure by default.

- Completed Sprint 2: First-run CLI generates unique secrets and mode-0600 configuration; refuses overwrites, validates existing installs, defaults to loopback, and includes synthetic smoke tests (issue #29).
- P1: Browser-guided owner onboarding with customer-specific jobs, notification settings and output mount editing; current Compose template still requires explicit mappings for job tokens.

- Sprint 3 (issue #31): Browser editor for existing job display names and output file/CSV checks persisted in SQLite without exposing tokens, changing mounts or weakening checks. Future: GUI job creation, credential rotation and notification settings.
