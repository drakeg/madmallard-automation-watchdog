"""Synthetic scheduled backup and bounded retention regression tests."""
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scheduled_backup as runner


class ScheduledBackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "watchdog.sqlite3"
        self.directory = self.root / "backups"
        with sqlite3.connect(self.source) as db:
            for table in ("events", "alerts", "notification_queue", "job_settings"):
                db.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, details TEXT)')
            db.execute("INSERT INTO events(details) VALUES (?)", ("synthetic",))

    def test_snapshot_verifies_and_preserves_source(self):
        destination, summary, removed = runner.run_once(self.source, self.directory)
        self.assertEqual(removed, [])
        self.assertTrue(destination.is_file())
        self.assertEqual(summary["tables"]["events"], 1)
        self.assertEqual(runner.verify(destination)["sha256"], summary["sha256"])
        with sqlite3.connect(self.source) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)

    def test_rotation_keeps_two_and_ignores_others(self):
        now = time.time()
        self.directory.mkdir()
        owned = []
        for index in range(4):
            filename = f"watchdog-2020010{index+1}T000000Z-abcdef0{index}.sqlite3"
            path = self.directory / filename
            path.write_bytes(b"synthetic")
            aged = now - (30 + index) * 86400
            import os
            os.utime(path, (aged, aged))
            owned.append(path)
        unrelated = self.directory / "customer-important.sqlite3"
        unrelated.write_bytes(b"retain")
        symlink = self.directory / "watchdog-20200105T000000Z-abcdef05.sqlite3"
        symlink.symlink_to(unrelated)
        removed = runner.rotate(self.directory, now=now, retention_days=14)
        self.assertEqual(len(removed), 2)
        self.assertTrue(unrelated.exists())
        self.assertTrue(symlink.is_symlink())
        self.assertEqual(sum(item.exists() for item in owned), 2)

    def test_retention_rejects_unsafe_values(self):
        self.directory.mkdir()
        with self.assertRaises(ValueError):
            runner.rotate(self.directory, retention_days=0)
        with self.assertRaises(ValueError):
            runner.rotate(self.directory, keep_at_least=1)

    def test_missing_source_never_rotates(self):
        self.directory.mkdir()
        path = self.directory / "watchdog-20200101T000000Z-abcdef12.sqlite3"
        path.write_bytes(b"preserve")
        with self.assertRaisesRegex(ValueError, "missing"):
            runner.run_once(self.root / "missing.sqlite3", self.directory)
        self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
