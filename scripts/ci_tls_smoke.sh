#!/usr/bin/env bash
set -euo pipefail
# Synthetic scratch project only: never mutate the production watchdog volume.
root="$(mktemp -d)"
project="watchdog-tls-smoke-$$"
cleanup() {
  (cd "$root" && docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.tls.test.yml down --volumes --remove-orphans >/dev/null 2>&1) || true
  rm -rf "$root"
}
trap cleanup EXIT
mkdir -p "$root/deploy" "$root/demo-outputs" "$root/scripts"
cp compose.yml compose.tls.yml compose.tls.test.yml Dockerfile watchdog.py jobs.example.json .env.example "$root/"
cp deploy/Caddyfile deploy/Caddyfile.local-test "$root/deploy/"
cp scripts/backup.py scripts/scheduled_backup.py scripts/check_backup_freshness.py "$root/scripts/"
cp "$root/.env.example" "$root/.env"
cp "$root/jobs.example.json" "$root/jobs.json"
cd "$root"
# Override any inherited shell credentials in the isolated Compose project.
export ADMIN_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export JOB_INVENTORY_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export JOB_REPORT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
export WATCHDOG_DOMAIN=localhost ACME_EMAIL=synthetic@example.invalid
export WATCHDOG_BIND=127.0.0.1 WATCHDOG_PORT="${TLS_TEST_BACKEND_PORT:-18766}"
export WATCHDOG_TLS_BIND=127.0.0.1 WATCHDOG_HTTP_PORT="${TLS_TEST_HTTP_PORT:-18080}"
export WATCHDOG_HTTPS_PORT="${TLS_TEST_HTTPS_PORT:-18443}"
docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.tls.test.yml config -q
docker compose -p "$project" -f compose.yml -f compose.tls.yml -f compose.tls.test.yml up -d --build watchdog proxy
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
        with urlopen(Request(base+'/api/status',headers={'Authorization':auth}),context=ctx,timeout=3) as response:
            assert response.status == 200
            jobs=json.loads(response.read())['jobs']
            assert len(jobs) == 2
        break
    except HTTPError as exc:
        raise AssertionError(f'Authenticated request rejected with HTTP {exc.code}') from exc
    except (URLError, ConnectionError) as exc:
        if attempt == 0: print('TLS initial connection:', type(exc).__name__)
        time.sleep(1)
else:
    raise AssertionError('TLS proxy did not serve authenticated status')
for uri in ('/', '/api/report.html', '/api/admin/branding'):
    try:
        urlopen(base+uri,context=ctx,timeout=3)
    except HTTPError as exc:
        assert exc.code == 401, (uri,exc.code)
    else:
        raise AssertionError('Anonymous request not rejected: '+uri)
with urlopen(Request(base+'/api/report.html',headers={'Authorization':auth}),context=ctx,timeout=3) as response:
    text=response.read().decode()
    assert response.status == 200 and 'Monitoring report' in text and '@media print' in text
print('Synthetic HTTPS proxy, authenticated API/report and anonymous access checks passed')
PY
