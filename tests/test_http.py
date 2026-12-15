"""Exercise admin API over loopback with temporary test storage."""
import base64
import importlib.util
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import unittest

spec = importlib.util.spec_from_file_location('watchdog_http', Path(__file__).resolve().parents[1] / 'watchdog.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

class AdminApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        w.DATA = Path(cls.tmp.name)
        w.jobs = {'feed':{'id':'feed','name':'Test feed','interval_seconds':30,'grace_seconds':5}}
        w.ADMIN_TOKEN = 'x' * 40
        w.WEBHOOK_URL = ''
        with w.connection() as db:
            db.execute('CREATE TABLE events (id INTEGER PRIMARY KEY, job TEXT, kind TEXT, timestamp REAL, details TEXT)')
            db.execute('CREATE TABLE alerts (job TEXT PRIMARY KEY, active INTEGER, reason TEXT, since REAL, last_notified REAL)')
            db.execute('INSERT INTO alerts(job,active) VALUES (?,0)', ('feed',))
            db.execute('CREATE TABLE notification_queue (id INTEGER PRIMARY KEY,job TEXT,reason TEXT,created REAL,attempt INTEGER DEFAULT 0,next_attempt REAL,delivered REAL)')
            db.execute('CREATE TABLE job_settings (job TEXT PRIMARY KEY,interval_seconds INTEGER,grace_seconds INTEGER,updated REAL)')
        cls.server = ThreadingHTTPServer(('127.0.0.1',0), w.Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.server.server_port)
        cls.auth = 'Basic ' + base64.b64encode(('admin:'+w.ADMIN_TOKEN).encode()).decode()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.tmp.cleanup()

    def request(self, path, method='GET', payload=None, authorized=True, extra=None):
        headers = {'Authorization':self.auth} if authorized else {}
        headers.update(extra or {})
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.base+path, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=3) as result:
                return result.status, result.read().decode()
        except HTTPError as error:
            return error.code, error.read().decode()

    def test_admin_api_protection_and_schedule(self):
        path='/api/admin/jobs/feed'
        payload={'interval_seconds':120, 'grace_seconds':10}
        self.assertEqual(self.request('/api/admin/jobs',authorized=False)[0],401)
        self.assertEqual(self.request(path,method='PUT',payload=payload,authorized=False)[0],403)
        self.assertEqual(self.request(path,method='PUT',payload=payload)[0],403)
        correct={'Content-Type':'application/json','X-Watchdog-Action':'update-schedule'}
        bad={**correct,'Origin':'https://evil.example'}
        self.assertEqual(self.request(path,'PUT',payload,extra=bad)[0],403)
        self.assertEqual(self.request(path,'PUT',payload,extra=correct)[0],200)
        status, body=self.request('/api/admin/jobs')
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)['jobs'][0]['interval_seconds'],120)
        status, page=self.request('/')
        self.assertEqual(status,200)
        self.assertIn('id="settings"',page)
        self.assertEqual(self.request('/assets/admin.js')[0],200)
        self.assertEqual(self.request('/api/jobs/feed/delivery')[0],200)
        self.assertEqual(self.request('/api/jobs/feed/delivery',authorized=False)[0],401)
        self.assertIn('data-history-job="feed"',page)
        self.assertIn('id="delivery-panel"',page)
        self.assertIn('id="delivery-rows"',page)
        script_status, script = self.request('/assets/admin.js')
        self.assertEqual(script_status,200)
        self.assertIn("data-history-job",script)
        self.assertIn("cell.textContent =",script)
        self.assertNotIn("innerHTML",script)

    def test_branding_api_and_dashboard_escape(self):
        url='/api/admin/branding'
        headers={'Content-Type':'application/json','X-Watchdog-Action':'update-branding'}
        self.assertEqual(self.request(url,authorized=False)[0],401)
        self.assertEqual(self.request(url,'PUT',{'name':'Sample Client','accent':'#66aacc'})[0],403)
        self.assertEqual(self.request(url,'PUT',{'name':'Sample Client','accent':'#66aacc'},extra=headers)[0],200)
        status, current = self.request(url)
        self.assertEqual(status,200)
        self.assertEqual(json.loads(current)['name'],'Sample Client')
        self.assertEqual(json.loads(current)['accent'],'#66aacc')
        self.assertEqual(self.request(url,'PUT',{'name':'Bad','accent':'red'},extra=headers)[0],400)
        self.assertEqual(self.request(url,'PUT',{'name':'Bad\rName','accent':'#ffffff'},extra=headers)[0],400)
        self.assertEqual(self.request(url,'PUT',{'name':'Bad','accent':'#ffffff'},extra={**headers,'Origin':'https://not-our-domain.example'})[0],403)
        crafted='<script>alert(1)</script>'
        self.assertEqual(self.request(url,'PUT',{'name':crafted,'accent':'#aabbcc'},extra=headers)[0],200)
        status, page = self.request('/')
        self.assertEqual(status,200)
        self.assertIn('&lt;script&gt;',page)
        self.assertNotIn(crafted,page)
        self.assertIn('id="branding"',page)
        self.assertIn('var(--accent)',page)
        script=self.request('/assets/admin.js')[1]
        self.assertIn('update-branding',script)
        self.assertNotIn('innerHTML',script)
        self.assertEqual(self.request(url,'PUT',{'name':'Automation Monitor','accent':'#86daca'},extra=headers)[0],200)

    def test_customer_logo_upload_is_authenticated_and_served_privately(self):
        import base64 as b64
        logo = b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/cZkAAAAASUVORK5CYII=")
        url = self.base + "/api/admin/logo"
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        for headers, data, expected in [
            ({'Content-Type':'image/png'}, logo, 403),
            ({'Authorization':self.auth,'Content-Type':'image/png','X-Watchdog-Action':'upload-logo',
              'Origin':'https://untrusted.example'}, logo, 403),
            ({'Authorization':self.auth,'Content-Type':'image/svg+xml','X-Watchdog-Action':'upload-logo'}, logo, 415),
            ({'Authorization':self.auth,'Content-Type':'image/png','X-Watchdog-Action':'upload-logo'}, b'<svg/>', 413)
        ]:
            with self.assertRaises(HTTPError) as cm:
                urlopen(Request(url, data=data, headers=headers, method='POST'), timeout=3)
            self.assertEqual(cm.exception.code, expected)
        headers={'Authorization':self.auth,'Content-Type':'image/png','X-Watchdog-Action':'upload-logo'}
        with urlopen(Request(url, data=logo, headers=headers, method='POST'),timeout=3) as response:
            self.assertEqual(response.status,200)
        with urlopen(Request(self.base+'/assets/brand.png',headers={'Authorization':self.auth}), timeout=3) as response:
            self.assertEqual(response.headers['Content-Type'],'image/png')
            self.assertEqual(response.read(),logo)
        with self.assertRaises(HTTPError) as cm:
            urlopen(self.base+'/assets/brand.png',timeout=3)
        self.assertEqual(cm.exception.code,401)
        status,page=self.request('/')
        self.assertEqual(status,200)
        self.assertIn('href="/assets/brand.png"',page)
        self.assertIn('id="logo-upload"',page)

    def test_branded_printable_report_is_private_and_redacted(self):
        self.assertEqual(self.request('/api/report.html',authorized=False)[0],401)
        headers={'Content-Type':'application/json','X-Watchdog-Action':'update-branding'}
        try:
            status, data=self.request('/api/admin/branding','PUT',
                {'name':'Acme <Testing>','accent':'#667788'},extra=headers)
            self.assertEqual(status,200)
            with w.connection() as db:
                db.execute("INSERT INTO events(job,kind,timestamp,details) VALUES (?,?,?,?)",
                           ("feed","success",1000000000,"sensitive-raw-output-should-not-appear"))
                db.execute("UPDATE alerts SET active=1,reason=? WHERE job=?",
                           ("Untrusted <script>alert(1)</script>", "feed"))
            status,page=self.request('/api/report.html')
            self.assertEqual(status,200)
            self.assertIn('<title>Acme &lt;Testing&gt; — Monitoring report</title>',page)
            self.assertIn('#667788',page)
            from unittest.mock import patch
            with patch.object(w, 'read_logo', return_value=b'fake-logo-for-rendering'):
                status, branded_page=self.request('/api/report.html')
                self.assertEqual(status,200)
                self.assertIn('src="/assets/brand.png"',branded_page)
            self.assertIn('Untrusted &lt;script&gt;alert(1)&lt;/script&gt;',page)
            self.assertNotIn('Untrusted <script>',page)
            self.assertNotIn('sensitive-raw-output-should-not-appear',page)
            self.assertNotIn(w.ADMIN_TOKEN,page)
            self.assertIn('Recorded events',page)
            self.assertIn('Last validated success',page)
            self.assertIn('Print branded monitoring summary',self.request('/')[1])
            self.assertNotIn('onclick=',page)
        finally:
            with w.connection() as db:
                db.execute("UPDATE alerts SET active=0,reason=NULL WHERE job='feed'")
                db.execute("DELETE FROM events WHERE details='sensitive-raw-output-should-not-appear'")
            self.request('/api/admin/branding','PUT',
                         {'name':'Automation Monitor','accent':'#86daca'},extra=headers)

    def test_job_details_editor_persists_and_rejects_bad_inputs(self):
        path = "/api/admin/jobs/feed/details"
        headers = {"Content-Type":"application/json","X-Watchdog-Action":"update-job-details"}
        data = {"name":"Customer Inventory", "output_type":"file",
                "output_path":"daily/inventory.csv","max_age_seconds":600}
        self.assertEqual(self.request(path, 'PUT', data, authorized=False, extra=headers)[0],403)
        self.assertEqual(self.request(path, 'PUT', data)[0],403)
        self.assertEqual(self.request(path, 'PUT', data, extra={
            **headers,"Origin":"https://other.example"})[0],403)
        self.assertEqual(self.request(path, 'PUT', data, extra=headers)[0],200)
        current = json.loads(self.request("/api/admin/jobs")[1])["jobs"][0]
        self.assertEqual(current["name"], "Customer Inventory")
        self.assertEqual(current["output_check"]["path"], "daily/inventory.csv")
        self.assertEqual(current["output_check"]["max_age_seconds"],600)
        self.assertNotIn("_token",str(current))
        with w.connection() as db:
            saved = db.execute("SELECT name,output_type,output_path,max_age_seconds "
                               "FROM job_details WHERE job='feed'").fetchone()
        self.assertEqual(saved, ("Customer Inventory","file","daily/inventory.csv",600))
        status, page = self.request("/")
        self.assertEqual(status,200)
        self.assertIn('id="job-details"',page)
        self.assertIn('value="Customer Inventory"',page)
        self.assertIn('data-save-details="feed"',page)
        self.assertIn("update-job-details", self.request("/assets/admin.js")[1])
        for invalid in [
            {**data,"output_path":"../secrets"},
            {**data,"output_path":"/etc/passwd"},
            {**data,"output_path":"folder//out.csv"},
            {**data,"output_path":"test\\bad"},
            {**data,"max_age_seconds":True},
            {**data,"max_age_seconds":10},
            {**data,"name":"<script>alert(1)</script>\n"},
            {**data,"output_type":"none","output_path":"","max_age_seconds":None}
        ]:
            self.assertEqual(self.request(path,'PUT',invalid,extra=headers)[0],400)
        self.assertEqual(self.request("/api/admin/jobs")[0],200)
        with w.connection() as db:
            self.assertEqual(db.execute("SELECT name FROM job_details WHERE job='feed'").fetchone()[0],
                             "Customer Inventory")
        # Restore this shared HTTP test fixture to avoid order coupling.
        with w.connection() as db:
            db.execute("DELETE FROM job_details WHERE job='feed'")
        with w.lock:
            w.jobs['feed']['name'] = 'Test feed'
            w.jobs['feed'].pop('output_check', None)

    def test_invalid_configuration_fails_closed(self):
        headers={'Content-Type':'application/json','X-Watchdog-Action':'update-schedule'}
        self.assertEqual(self.request('/api/admin/jobs/feed','PUT',{'interval_seconds':0,'grace_seconds':0},extra=headers)[0],400)
        self.assertEqual(self.request('/api/admin/jobs/missing','PUT',{'interval_seconds':50,'grace_seconds':0},extra=headers)[0],404)
        self.assertEqual(self.request('/api/jobs/missing/delivery')[0],404)

if __name__=='__main__':
    unittest.main()
