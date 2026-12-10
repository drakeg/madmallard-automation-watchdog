# Customer domain and HTTPS deployment (opt-in)

This deployment mode adds an isolated Caddy reverse proxy in front of the
existing, independently branded Automation Watchdog. It does **not** change
the default LAN-only Compose workflow. The proxy service is based on the
verified Caddy 2.10 Alpine image, pinned by immutable digest.

## Preconditions

- Customer-controlled DNS name, such as `monitor.customer.example`, with
  public A/AAAA records pointing to the authorized host where applicable.
- Inbound TCP ports **80 and 443** reach that host for automatic public
  certificate provisioning/renewal. Firewall access must be explicitly
  approved; do not open a customer service to the Internet by default.
- Correctly configured `.env`, `jobs.json`, administrator credentials,
  and a real ACME notification email address.
- A host with sufficient resources, Docker Compose supporting the `!override`
  and `!reset` directives (Compose v2.24.4+), and backup/restore plan.
- A customer-approved network-access policy, MFA/access gateway where required,
  and separate monitoring for host/proxy failures.

## Configuration and activation

In the ignored `.env` file set:

```dotenv
WATCHDOG_DOMAIN=monitor.customer.example
ACME_EMAIL=admin@customer.example
# Default public listeners; change if you have a managed upstream ingress.
WATCHDOG_TLS_BIND=0.0.0.0
WATCHDOG_HTTP_PORT=80
WATCHDOG_HTTPS_PORT=443
```

For production, use an actual domain the customer owns and public port 80/443
reachability if automated public certificates are wanted. Then **only after
explicit authorization of external access**, use:

```sh
docker compose -f compose.yml -f compose.tls.yml config -q
docker compose -f compose.yml -f compose.tls.yml up -d --build watchdog proxy
docker compose -f compose.yml -f compose.tls.yml ps
```

The overlay keeps the existing `watchdog-data` volume in the **same Compose
project**. The watchdog backend is bound only to `127.0.0.1:18765`
(or the `WATCHDOG_PORT` setting) while Caddy reaches it over the
isolated `customer-private` Compose network. Public HTTP requests redirect
to HTTPS when automatic HTTPS is enabled, and Caddy maintains certificate
material in dedicated persistent `caddy-data`/`caddy-config` volumes.

Verify `https://monitor.customer.example/` with an ordinary browser **that
trusts the certificate**. Check authenticated dashboard, report, logo upload,
outgoing notifications and the health of both services. Confirm anonymous
requests return 401. Do not disable certificate verification in production.

## Secure operation

- The existing application uses a single Basic/Bearer administrator credential
  and does not provide built-in MFA, account roles or brute-force protection.
  Use a customer-controlled access gateway, VPN, IP restrictions or SSO proxy
  as required before exposing it to the public Internet.
- Rotate secrets, avoid credential-bearing links, and do not log credentials.
  HTTPS protects the browser-to-proxy connection; the backend stays on an
  isolated Docker bridge.
- Domain configuration is infrastructure-owned, not editable by ordinary
  users from the dashboard. The app's visual customer branding is managed
  independently through authenticated settings.
- Do not run two competing proxy instances on the same 80/443 ports.
  For environments with an existing TLS ingress use a vetted custom
  routing configuration instead of blindly enabling this overlay.
- The software retains open-source license notices even when branded for
  a customer. An upstream Caddy image is distributed under its own license.

## Rollback (preserve volumes)

If the customer rollout fails, stop the optional proxy without deleting data:

```sh
docker compose -f compose.yml -f compose.tls.yml stop proxy
docker compose -f compose.yml up -d --build watchdog
```

This restores the usual LAN-bind configuration; make sure network policy
still limits access appropriately. **Never use `down -v` on the customer
project.** Certificate and Watchdog volumes are retained. Recheck the
dashboard and report from the authorized LAN.

## Synthetic local verification

`bash scripts/ci_tls_smoke.sh` creates an independent, disposable
Compose project with synthetic tokens and a local, self-signed Caddy
certificate on loopback ports 18080/18443. It tests the HTTPS proxy,
authenticated APIs and anonymous denial without modifying a customer
volume. The test alone does **not** prove production ACME DNS, public
reachability, domain ownership or certificate renewal.
