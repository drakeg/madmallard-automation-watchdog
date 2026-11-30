"""Synthetic regression coverage for backup freshness and integrity checks."""
from pathlib import Path
import os
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_backup_freshness as freshness
from scheduled_backup import run_once


class BackupFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "watchdog.sqlite3"
        self.directory = self.root / "backup"
        with sqlite3.connect(self.source) as db:
            for table in ("events", "alerts", "notification_queue", "job_settings"):
                db.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, details TEXT)')
            db.execute("INSERT INTO events(details) VALUES ('synthetic')")

    def test_fresh_verified_snapshot(self):
        path, _, _ = run_once(self.source, self.directory)
        result = freshness.check_backups(self.directory)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["backup"], path.name)
        self.assertEqual(result["table_counts"]["events"], 1)

    def test_no_backup_and_unrelated_file(self):
        self.directory.mkdir()
        (self.directory / "notes.txt").write_text("not a backup")
        with self.assertRaisesRegex(ValueError, "No scheduler-owned"):
            freshness.check_backups(self.directory)

    def test_stale_snapshot_and_future_timestamp(self):
        path, _, _ = run_once(self.source, self.directory)
        now = time.time()
        os.utime(path, (now - 3 * 86400, now - 3 * 86400))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            freshness.check_backups(self.directory, max_age_hours=48, now=now)
        os.utime(path, (now + 500, now + 500))
        with self.assertRaisesRegex(ValueError, "future"):
            freshness.check_backups(self.directory, now=now)

    def test_corruption_and_missing_tables(self):
        path, _, _ = run_once(self.source, self.directory)
        path.write_text("not SQLite")
        with self.assertRaises(sqlite3.DatabaseError):
            freshness.check_backups(self.directory)

    def test_symlinks_ignored(self):
        path, _, _ = run_once(self.source, self.directory)
        link = self.directory / "watchdog-29990101T000000Z-abcdef12.sqlite3"
        link.symlink_to(path)
        self.assertEqual(freshness.check_backups(self.directory)["backup"], path.name)
        other = self.root / "alias"
        other.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            freshness.check_backups(other)

    def test_invalid_threshold_rejected(self):
        self.directory.mkdir()
        for value in (0, -1, 8761, True, 1.2):
            with self.subTest(value=value), self.assertRaises(ValueError):
                freshness.check_backups(self.directory, max_age_hours=value)


if __name__ == "__main__":
    unittest.main()
