#!/usr/bin/env bash
set -euo pipefail
# Synthetic scratch project only: never mutate the production watchdog volume.
root="$(mktemp -d)"
project="watchdog-gateway-smoke-$$"
cleanup() {
  (cd "$root" && docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml -f compose.auth-gateway.test.yml down --volumes --remove-orphans >/dev/null 2>&1) || true
  rm -rf "$root"
}
trap cleanup EXIT
mkdir -p "$root/deploy" "$root/demo-outputs" "$root/scripts" "$root/tests"
cp compose.yml compose.tls.yml compose.auth-gateway.yml compose.auth-gateway.test.yml Dockerfile watchdog.py jobs.example.json .env.example "$root/"
cp deploy/Caddyfile deploy/Caddyfile.auth-gateway.test deploy/Caddyfile.auth-gateway "$root/deploy/"
cp tests/auth_stub.py "$root/tests/"
cp scripts/backup.py scripts/scheduled_backup.py scripts/check_backup_freshness.py "$root/scripts/"
cp "$root/.env.example" "$root/.env"
cp "$root/jobs.example.json" "$root/jobs.json"
cd "$root"
# Override any inherited shell credentials in the isolated Compose project.
export ADMIN_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export JOB_INVENTORY_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export JOB_REPORT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export WATCHDOG_DOMAIN=localhost ACME_EMAIL=synthetic@example.invalid
export AUTH_GATEWAY_UPSTREAM=http://auth-stub:8899
export WATCHDOG_BIND=127.0.0.1 WATCHDOG_PORT="${GATEWAY_TEST_BACKEND_PORT:-18766}"
export WATCHDOG_TLS_BIND=127.0.0.1 WATCHDOG_HTTP_PORT="${GATEWAY_TEST_HTTP_PORT:-18080}"
export WATCHDOG_HTTPS_PORT="${GATEWAY_TEST_HTTPS_PORT:-18443}"
docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml -f compose.auth-gateway.test.yml config -q
docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml -f compose.auth-gateway.test.yml up -d --build watchdog auth-stub proxy
python3 - <<'PY'
import base64
import json
import os
import ssl
import time
from urllib.request import Request,urlopen
from urllib.error import HTTPError, URLError
base = f'https://localhost:{os.environ["WATCHDOG_HTTPS_PORT"]}'
auth='Basic ' + base64.b64encode(('admin:'+os.environ['ADMIN_TOKEN']).encode()).decode()
# LOCAL SYNTHETIC SELF-SIGNED CERT ONLY. Never disable verification for customer deployments.
ctx=ssl._create_unverified_context()
for attempt in range(45):
    try:
        with urlopen(Request(base+'/api/status',
                headers={'Authorization':auth,'X-Synthetic-Gateway':'authorized'}),
                context=ctx,timeout=3) as response:
            assert response.status == 200 and len(json.loads(response.read())['jobs']) == 2
        break
    except (URLError,ConnectionError):
        time.sleep(1)
    except HTTPError as error:
        raise AssertionError(f'Gateway approved request received HTTP {error.code}') from error
else:
    raise AssertionError('HTTPS gateway did not serve approved status')
# App authentication still applies after gateway approval.
for uri,headers,expected in [
    ('/api/status', {'Authorization':auth}, 401),
    ('/api/report.html', {'Authorization':auth}, 401),
    ('/api/status', {'X-Synthetic-Gateway':'authorized'}, 401),
    ('/', {'X-Synthetic-Gateway':'authorized'}, 401)
]:
    try:
        urlopen(Request(base+uri,headers=headers),context=ctx,timeout=3)
    except HTTPError as exc:
        assert exc.code == expected, (uri,exc.code)
    else:
        raise AssertionError('Unauthorized request succeeded: '+uri)
with urlopen(Request(base+'/api/report.html',
        headers={'Authorization':auth,'X-Synthetic-Gateway':'authorized'}),
        context=ctx,timeout=3) as response:
    text=response.read().decode()
    assert response.status == 200 and 'Monitoring report' in text
print('Synthetic HTTPS gateway denial, dual auth and report checks passed')
PY
# Failing identity gateway must fail closed (never forward directly to Watchdog).
docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.auth-gateway.yml -f compose.auth-gateway.test.yml stop auth-stub
python3 - <<'PY'
import base64, os, ssl
from urllib.request import Request, urlopen
from urllib.error import HTTPError
headers = {
    'Authorization': 'Basic ' + base64.b64encode(
        ('admin:' + os.environ['ADMIN_TOKEN']).encode()).decode(),
    'X-Synthetic-Gateway': 'authorized',
}
req = Request(f'https://localhost:{os.environ["WATCHDOG_HTTPS_PORT"]}/api/status',
              headers=headers)
try:
    with urlopen(req, context=ssl._create_unverified_context(), timeout=5):
        raise AssertionError('Fail-open: authenticated backend reached with gateway offline')
except HTTPError as exc:
    assert 500 <= exc.code <= 599, f'Unexpected offline-gateway response: {exc.code}'
print('Offline gateway denied backend access')
PY
