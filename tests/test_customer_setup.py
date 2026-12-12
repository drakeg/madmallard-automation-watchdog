"""Isolated installer tests. They never read or modify real .env files."""
import json
import os
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import customer_setup as setup

SOURCE = Path(__file__).resolve().parents[1]


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in setup.REQUIRED:
            shutil.copyfile(SOURCE / name, self.root / name)

    def test_bootstrap_generates_unique_private_tokens(self):
        result = setup.bootstrap(self.root, "127.0.0.1", 18888)
        self.assertIn("Created", result)
        settings = setup.read_environment(self.root / ".env")
        self.assertEqual(settings["WATCHDOG_BIND"], "127.0.0.1")
        self.assertEqual(settings["WATCHDOG_PORT"], "18888")
        tokens = [settings[key] for key in ("ADMIN_TOKEN", "JOB_INVENTORY_TOKEN", "JOB_REPORT_TOKEN")]
        self.assertEqual(len(tokens), len(set(tokens)))
        self.assertTrue(all(len(token) >= 20 for token in tokens))
        self.assertTrue(all(token not in result for token in tokens))
        self.assertEqual(json.loads((self.root / "jobs.json").read_text()), json.loads((self.root / "jobs.example.json").read_text()))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE((self.root / ".env").stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((self.root / "jobs.json").stat().st_mode), 0o600)
        check = setup.check(self.root)
        self.assertIn("2 jobs", check)
        self.assertIn("synthetic jobs unchanged", check)
        self.assertFalse(any(token in check for token in tokens))

    def test_refuses_overwrite_and_preserves_existing(self):
        (self.root / ".env").write_text("CUSTOM=keep\n")
        with self.assertRaises(FileExistsError):
            setup.bootstrap(self.root, "127.0.0.1", 18765)
        self.assertEqual((self.root / ".env").read_text(), "CUSTOM=keep\n")
        self.assertFalse((self.root / "jobs.json").exists())

    def test_refuses_partial_install(self):
        (self.root / "jobs.json").write_text("existing")
        with self.assertRaises(FileExistsError):
            setup.bootstrap(self.root, "127.0.0.1", 18765)
        self.assertFalse((self.root / ".env").exists())
        self.assertEqual((self.root / "jobs.json").read_text(), "existing")

    def test_dry_run_does_not_create_any_file(self):
        message = setup.bootstrap(self.root, "0.0.0.0", 18000, dry_run=True)
        self.assertIn("No files changed", message)
        self.assertFalse((self.root / ".env").exists())
        self.assertFalse((self.root / "jobs.json").exists())

    def test_invalid_input_fails_before_create(self):
        for bind, port in [("bad", 18765), ("127.0.0.1", 0), ("127.0.0.1", 65536)]:
            with self.assertRaises(ValueError):
                setup.bootstrap(self.root, bind, port)
        self.assertFalse((self.root / ".env").exists())

    def test_rejects_template_missing_token_mapping(self):
        env = self.root / ".env.example"
        env.write_text(env.read_text().replace("JOB_REPORT_TOKEN=", "WRONG_NAME="))
        with self.assertRaisesRegex(ValueError, "missing token"):
            setup.bootstrap(self.root, "127.0.0.1", 18765)

    def test_rejects_repeated_ids(self):
        jobs = json.loads((self.root / "jobs.example.json").read_text())
        jobs["jobs"][1]["id"] = jobs["jobs"][0]["id"]
        (self.root / "jobs.example.json").write_text(json.dumps(jobs))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            setup.bootstrap(self.root, "127.0.0.1", 18765)

    def test_rejects_symlink_target(self):
        target = self.root / "out"
        target.write_text("safe\n")
        (self.root / ".env").symlink_to(target)
        with self.assertRaises(FileExistsError):
            setup.bootstrap(self.root, "127.0.0.1", 18765)
        self.assertEqual(target.read_text(), "safe\n")

    def test_preflight_rejects_world_readable_secrets(self):
        setup.bootstrap(self.root, "127.0.0.1", 18765)
        if os.name != "posix":
            self.skipTest("POSIX permission check")
        (self.root / ".env").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "chmod 600"):
            setup.check(self.root)

    def test_rejects_admin_token_reuse_for_job(self):
        jobs = json.loads((self.root / "jobs.example.json").read_text())
        jobs["jobs"][0]["token_env"] = "ADMIN_TOKEN"
        (self.root / "jobs.example.json").write_text(json.dumps(jobs))
        with self.assertRaisesRegex(ValueError, "token"):
            setup.bootstrap(self.root, "127.0.0.1", 18765)

    def test_preflight_rejects_placeholder(self):
        shutil.copyfile(self.root / ".env.example", self.root / ".env")
        (self.root / ".env").chmod(0o600)
        shutil.copyfile(self.root / "jobs.example.json", self.root / "jobs.json")
        with self.assertRaisesRegex(ValueError, "placeholder"):
            setup.check(self.root)

    def test_cli_exit_and_output_are_redacted(self):
        with patch("sys.stdout") as output:
            self.assertEqual(setup.main(["--init", "--root", str(self.root)]), 0)
            message = output.write.call_args_list
            combined = "".join(str(item) for item in message)
            settings = setup.read_environment(self.root / ".env")
            self.assertNotIn(settings["ADMIN_TOKEN"], combined)
        self.assertEqual(setup.main(["--check", "--root", str(self.root)]), 0)
        self.assertEqual(setup.main(["--init", "--root", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
