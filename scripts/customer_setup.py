"""Safe first-run bootstrap and read-only preflight for a customer-owned installation.

Standard library only. This tool never starts Docker, changes branding,
connects to external services, or prints generated secrets.
"""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import sys

DEFAULT_BIND = "127.0.0.1"
TOKEN_LENGTH = 36
REQUIRED = ("compose.yml", ".env.example", "jobs.example.json")
PLACEHOLDER = "REPLACE_WITH_"
KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")


def read_environment(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError("Invalid environment configuration format")
        key, value = line.split("=", 1)
        if not KEY_RE.fullmatch(key) or key in result:
            raise ValueError("Invalid or duplicate environment setting")
        result[key] = value
    return result


def require_root(root):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Installation directory must be a real directory")
    for name in REQUIRED:
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing required repository template: " + name)


def validate_jobs(spec):
    jobs = spec.get("jobs") if isinstance(spec, dict) else None
    if not isinstance(jobs, list) or not 1 <= len(jobs) <= 5:
        raise ValueError("Configure between one and five jobs")
    ids = set()
    token_names = set()
    for job in jobs:
        if not isinstance(job, dict):
            raise ValueError("Invalid job configuration")
        ident = job.get("id")
        token = job.get("token_env")
        if not isinstance(ident, str) or not ID_RE.fullmatch(ident) or ident in ids:
            raise ValueError("Invalid or duplicate job ID")
        if (not isinstance(token, str) or not KEY_RE.fullmatch(token) or
                not token.startswith("JOB_") or token in token_names):
            raise ValueError("Invalid or repeated job token variable")
        ids.add(ident)
        token_names.add(token)
        try:
            interval = job["interval_seconds"]
            grace = job["grace_seconds"]
            if (type(interval) is not int or not 5 <= interval <= 31536000 or
                    type(grace) is not int or not 0 <= grace <= 2592000):
                raise ValueError()
        except (KeyError, ValueError):
            raise ValueError("Invalid job schedule") from None
    return token_names


def validate_port(port):
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    return port


def make_environment(template, tokens, bind, port):
    config = read_environment(template)
    required_tokens = {"ADMIN_TOKEN", *tokens}
    missing = required_tokens - set(config)
    if missing:
        raise ValueError("Environment template missing token keys: " + ", ".join(sorted(missing)))
    replacements = {
        **{name: secrets.token_urlsafe(TOKEN_LENGTH) for name in required_tokens},
        "WATCHDOG_BIND": bind,
        "WATCHDOG_PORT": str(port),
    }
    lines = []
    for line in template.read_text(encoding="utf-8").splitlines(keepends=True):
        key = line.split("=", 1)[0] if "=" in line else None
        if key in replacements and not line.lstrip().startswith("#"):
            line = key + "=" + replacements[key] + "\n"
        lines.append(line)
    return "".join(lines)


def create_private(path, contents):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(contents)
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def bootstrap(root, bind, port, dry_run=False):
    require_root(root)
    if bind not in ("127.0.0.1", "0.0.0.0"):
        raise ValueError("Bind must be 127.0.0.1 or 0.0.0.0")
    validate_port(port)
    jobs = json.loads((root / "jobs.example.json").read_text(encoding="utf-8"))
    tokens = validate_jobs(jobs)
    paths = [root / ".env", root / "jobs.json"]
    if any(path.exists() or path.is_symlink() for path in paths):
        raise FileExistsError("Existing .env or jobs.json detected; refusing to overwrite")
    template = make_environment(root / ".env.example", tokens, bind, port)
    if dry_run:
        return f"Preflight passed. Would create private .env and jobs.json; bind={bind}, port={port}. No files changed."
    created = []
    try:
        create_private(paths[0], template)
        created.append(paths[0])
        create_private(paths[1], json.dumps(jobs, indent=2) + "\n")
        created.append(paths[1])
    except BaseException:
        for path in reversed(created):
            path.unlink()
        raise
    return (
        f"Created .env and jobs.json with mode 0600; bind={bind}, port={port}. "
        "Secrets were generated but not printed. Replace synthetic jobs and review "
        "notification settings before any customer use."
    )


def check(root):
    require_root(root)
    paths = [root / ".env", root / "jobs.json"]
    if not all(p.is_file() and not p.is_symlink() for p in paths):
        raise ValueError("Missing or unsafe customer configuration; run --init first")
    if os.name == "posix" and (paths[0].stat().st_mode & 0o077):
        raise ValueError("The .env file is accessible to group/others; use chmod 600")
    settings = read_environment(paths[0])
    spec = json.loads(paths[1].read_text(encoding="utf-8"))
    tokens = {"ADMIN_TOKEN", *validate_jobs(spec)}
    if any(len(settings.get(key, "")) < 20 or
           settings[key].startswith(PLACEHOLDER) for key in tokens):
        raise ValueError("Missing or placeholder credentials")
    bind = settings.get("WATCHDOG_BIND", DEFAULT_BIND)
    if bind not in ("127.0.0.1", "0.0.0.0"):
        raise ValueError("Invalid network bind")
    port = validate_port(int(settings.get("WATCHDOG_PORT", "18765")))
    notes = []
    if bind == "0.0.0.0":
        notes.append("LAN exposure enabled: restrict access with firewall and TLS")
    if spec == json.loads((root / "jobs.example.json").read_text(encoding="utf-8")):
        notes.append("Example synthetic jobs unchanged: configure real jobs before customer use")
    if not notes:
        notes.append("Job definitions customized; verify output mounts and notification delivery")
    return f"Configuration valid for {len(spec['jobs'])} jobs on {bind}:{port}. " + "; ".join(notes) + "."


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", action="store_true", help="Create new private customer files")
    mode.add_argument("--check", action="store_true", help="Validate existing customer files (read-only)")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository checkout directory")
    parser.add_argument("--bind", choices=("127.0.0.1", "0.0.0.0"), default=DEFAULT_BIND)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--dry-run", action="store_true", help="Inspect init plan without writing")
    args = parser.parse_args(argv)
    if args.check and args.dry_run:
        parser.error("--dry-run applies only to --init")
    try:
        result = (bootstrap(args.root, args.bind, args.port, args.dry_run)
                  if args.init else check(args.root))
        print(result)
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"Setup blocked: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
