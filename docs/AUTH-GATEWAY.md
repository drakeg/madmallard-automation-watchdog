# Optional customer-managed identity gateway

The standard LAN deployment and existing HTTPS overlay still work independently.
For public-facing customer installations that already use an identity system
such as Authelia, Authentik or another compatible forward-auth provider, layer
the optional Caddy external authorization check in front of Watchdog.

**This feature supplies an adapter, not an identity provider or MFA implementation.**
The configured customer service must authenticate users, enforce MFA/session
policies, authorize access, and return HTTP 2xx for approved requests or a
non-2xx response/redirect for denied requests. Review the actual provider's
forward-auth protocol, cookies, proxy trust boundaries and redirect behavior
before using the adapter with real people.

## Deployment configuration

In the ignored `.env` file, with the customer domain and ACME email already
configured for the TLS overlay:

```dotenv
WATCHDOG_DOMAIN=monitor.customer.example
ACME_EMAIL=admin@customer.example
AUTH_GATEWAY_UPSTREAM=http://identity-gateway:9091
AUTH_GATEWAY_VERIFY_PATH=/api/authz/forward-auth
```

The authorization upstream must be accessible **from the Caddy container**
over a trusted network, and ideally bound to an internal/private address.
The example hostname is illustrative only: it will not work until a real
customer-managed provider is configured and reachable. If using a remote
provider, enforce HTTPS certificate verification and validate redirects
and forwarded headers. Do not point the upstream at an attacker-controlled
service or a dummy allow-all endpoint.

Once the customer has approved internet exposure and verified the
identity policy, use:

```sh
docker compose -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml config -q
docker compose -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml up -d --build watchdog proxy
```

Unlike TLS-only mode, the proxy issues a forward-auth request **before**
passing browser or API requests to Watchdog. If that service denies the
request or becomes unreachable, the proxy does not bypass it. The watchdog
still independently requires its existing administrator Basic/Bearer
credential, so SSO access is an additional control rather than a substitute.
Dashboard browsers must have both a valid gateway session and valid
Watchdog administrator credentials. No application-level roles or
native user provisioning are added.

The backend remains available on host loopback for authorized maintenance.
**A host-local user with access to that port can bypass the gateway**
(but still needs Watchdog credentials). Restrict host access, and do not
forward the loopback port through other proxies.

## Customer acceptance criteria

Before any public use, verify login, MFA challenge, session expiry,
user logout, group authorization, non-member denial, disabled accounts,
expired sessions, gateway outage, and normal Watchdog admin rejection.
Confirm the provider rejects untrusted forwarded headers and that
intermediate proxies cannot forge identity. Never accept a synthetic
test approval header in production.

Use existing corporate identity/SSO services only after an organization
has approved the account and network design. This repository does not
provision accounts or third-party infrastructure.

## Isolation and rollback

`bash scripts/ci_gateway_smoke.sh` uses a synthetic private gateway stub,
disposable project and ephemeral data, with a localhost-only self-signed
certificate. It exercises gateway allow/deny, existing watchdog admin
authorization and fail-closed behavior when the gateway is stopped.
This is NOT a real SSO/MFA test.

To return to the original TLS deployment without deleting data:

```sh
docker compose -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml stop proxy
docker compose -f compose.yml -f compose.tls.yml up -d --build watchdog proxy
```

Removing the gateway reduces protection. Perform rollback only after
evaluating network exposure; tighten firewalls or bind the TLS proxy to
loopback before changing authentication. **Never run `down -v`.**
