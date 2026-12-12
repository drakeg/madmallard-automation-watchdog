#!/usr/bin/env bash
set -euo pipefail
# Synthetic-only first-run smoke test. Never touch the repository's live .env.
root="$(mktemp -d)"
cleanup() { rm -rf "$root"; }
trap cleanup EXIT
cp .env.example jobs.example.json compose.yml "$root/"
python3 scripts/customer_setup.py --init --root "$root" --dry-run
test ! -e "$root/.env"
test ! -e "$root/jobs.json"
python3 scripts/customer_setup.py --init --root "$root"
python3 scripts/customer_setup.py --check --root "$root"
(cd "$root" && docker compose config -q)
python3 - "$root" <<'PY'
import json
import os
from pathlib import Path
import stat
import sys
root = Path(sys.argv[1])
env = dict(line.split("=", 1) for line in (root / ".env").read_text().splitlines()
           if "=" in line and not line.startswith("#"))
tokens = [env[key] for key in ("ADMIN_TOKEN", "JOB_INVENTORY_TOKEN", "JOB_REPORT_TOKEN")]
assert all(len(t) >= 20 and "REPLACE_" not in t for t in tokens)
assert len(tokens) == len(set(tokens))
assert env["WATCHDOG_BIND"] == "127.0.0.1"
assert len(json.loads((root / "jobs.json").read_text())["jobs"]) == 2
if os.name == "posix":
    assert stat.S_IMODE((root / ".env").stat().st_mode) == 0o600
    assert stat.S_IMODE((root / "jobs.json").stat().st_mode) == 0o600
print("Customer setup smoke: generated credentials, private files, and valid configuration")
PY
if python3 scripts/customer_setup.py --init --root "$root" >/dev/null 2>&1; then
  echo "ERROR: second initializer unexpectedly succeeded" >&2
  exit 1
fi
# The original configuration is still valid after refused reinstall.
python3 scripts/customer_setup.py --check --root "$root"
echo "Customer setup smoke: refused overwrite and preserved initial configuration"
