"""Customer identity persistence and notification presentation tests (synthetic only)."""
import importlib.util
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

spec = importlib.util.spec_from_file_location("brand_watchdog", Path(__file__).resolve().parents[1] / "watchdog.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


class BrandTests(unittest.TestCase):
    def test_persist_restart_and_reject_invalid_data(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "jobs.json").write_text(json.dumps({"jobs": [
                {"id": "daily", "token_env": "JOB_DAILY_TOKEN", "name": "Daily job",
                 "interval_seconds": 60, "grace_seconds": 5}
            ]}))
            with patch.object(w, "DATA", root), patch.object(w, "CONFIG", root / "jobs.json"), \
                 patch.object(w, "ADMIN_TOKEN", "synthetic-token-for-tests-123456789"), \
                 patch.dict(w.os.environ, {"JOB_DAILY_TOKEN": "synthetic-job-token-for-tests-123456789"}):
                w.jobs.clear()
                w.init()
                self.assertEqual(w.brand_config()["name"], "Automation Monitor")
                self.assertEqual(w.update_brand("Acme <Ops>", "#aAbBcC"),
                                 {"name": "Acme <Ops>", "accent": "#aabbcc"})
                with self.assertRaises(ValueError):
                    w.update_brand("Acme\nHeader", "#aabbcc")
                with self.assertRaises(ValueError):
                    w.update_brand("Acme", "red; background:url(evil)")
                self.assertEqual(w.brand_config()["name"], "Acme <Ops>")
                logo = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/cZkAAAAASUVORK5CYII=")
                self.assertEqual(w.save_logo(logo), len(logo))
                self.assertEqual(w.read_logo(), logo)
                with self.assertRaises(ValueError):
                    w.save_logo(b"<svg/onload=alert(1)>")
                w.brand.clear()
                w.jobs.clear()
                w.init()
                self.assertEqual(w.brand_config(), {"name": "Acme <Ops>", "accent": "#aabbcc"})
                self.assertEqual(w.read_logo(), logo)
                with w.connection() as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM branding").fetchone()[0], 1)

    def test_customer_job_details_survive_restart(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "jobs.json").write_text(json.dumps({"jobs": [
                {"id":"daily","name":"Synthetic daily","token_env":"JOB_DAILY_TOKEN",
                 "interval_seconds":60,"grace_seconds":5,
                 "output_check":{"type":"file","path":"daily.txt","max_age_seconds":300}}
            ]}))
            with patch.object(w,"DATA",root), patch.object(w,"CONFIG",root/"jobs.json"), \
                 patch.object(w,"ADMIN_TOKEN","synthetic-token-for-tests-123456789"), \
                 patch.dict(w.os.environ,{"JOB_DAILY_TOKEN":"synthetic-job-token-for-tests-123456789"}):
                w.jobs.clear()
                w.init()
                self.assertEqual(
                    w.update_job_details("daily","Client Sales","csv","reports/sales.csv",1800)["name"],
                    "Client Sales")
                self.assertEqual(w.jobs["daily"]["output_check"]["type"],"csv")
                w.jobs.clear()
                w.init()
                self.assertEqual(w.jobs["daily"]["name"],"Client Sales")
                self.assertEqual(w.jobs["daily"]["output_check"]["path"],"reports/sales.csv")
                self.assertEqual(w.jobs["daily"]["_token"],
                                 "synthetic-job-token-for-tests-123456789")
                w.jobs.clear()

    def test_brand_name_used_in_notification_payload(self):
        with patch.object(w, "WEBHOOK_URL", "http://127.0.0.1:9988"), \
             patch.object(w, "NOTIFICATION_CHANNEL", "webhook"), \
             patch.dict(w.brand, {"name": "Sample Company", "accent": "#86daca"}, clear=True), \
             patch.object(w.request, "urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b""
            self.assertTrue(w.notify("daily", "Job signaled failure"))
            request_obj = urlopen.call_args.args[0]
            self.assertEqual(json.loads(request_obj.data)["text"],
                             "Sample Company: daily - Job signaled failure")


if __name__ == "__main__":
    unittest.main()
