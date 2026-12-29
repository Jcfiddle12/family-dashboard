"""Tests for who may open the dashboard, what it accepts, and how updates and imports are checked.
Standard library only, no internet needed.  python3 -m unittest discover tests"""
import base64
import hashlib
import http.client
import http.server
import io
import json
import os
import re
import shutil
import socket
import stat
import threading
import time
import unittest
import zipfile
from datetime import datetime
from unittest import mock

import test_server as base  # not "from": unittest would run its tests twice
from test_server import DATA, REPO, SETUP, VERSION, build, get, put, without_ids

ELSEWHERE = "127.0.0.2"  # stands in for another device: not one of the addresses this device uses for itself
OPEN = dict(SETUP, host="0.0.0.0", feed_key="the-right-key-0123456789")


def ask(port, method, path, body=None, headers=None, source=None, to="127.0.0.1"):
    """(status, headers, content) of one request."""
    c = http.client.HTTPConnection(to, port, timeout=30, source_address=(source, 0) if source else None)
    try:
        c.request(method, path, json.dumps(body) if body is not None else None, headers or {})
        r = c.getresponse()
        return r.status, r.headers, r.read()
    finally:
        c.close()


def raw(port, content, wait=30):
    """What comes back for exactly these bytes. Empty when the connection was just dropped."""
    with socket.create_connection(("127.0.0.1", port), timeout=wait) as s:
        s.sendall(content)
        got = b""
        while True:
            part = s.recv(65536)
            if not part:
                return got
            got += part


class Web(base.Case):
    """The web handler, answering on every address, in a folder with the app's own pages."""

    def setUp(self):
        super().setUp()
        for f in ("index.html", "setup.html", "js", "css"):
            (shutil.copytree if os.path.isdir(os.path.join(REPO, f)) else shutil.copy)(os.path.join(REPO, f), os.path.join(self.dir, f))
        for name, data in DATA.items():
            put(self.dir, name, data)
        self.use(OPEN)
        self.web = http.server.ThreadingHTTPServer(("0.0.0.0", 0), self.s.Handler)
        self.port = self.web.server_address[1]
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)

    def use(self, cfg, **more):
        put(self.dir, "config.json", dict(cfg, **more))

    def here(self, method, path, body=None, **headers):
        return ask(self.port, method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})

    def there(self, method, path, body=None, **headers):
        """The same from another device, which opens the dashboard by its address on the Wi-Fi."""
        headers.setdefault("Host", "192.168.1.20:%d" % self.port)
        return ask(self.port, method, path, body, {k.replace("_", "-"): v for k, v in headers.items()}, ELSEWHERE)


EVERYDAY = ("/", "/index.html", "/js/app.js", "/css/dashboard.css", "/api/config", "/api/inbox", "/api/board", "/api/overrides",
            "/api/events?start=2026-07-06&end=2026-07-07")
SETTINGS = ("/api/setup", "/api/people", "/api/backups", "/api/backups/export", "/api/log", "/api/health")


class OtherDevices(Web):
    def test_nothing_but_the_family_calendar_with_its_key(self):
        for path in EVERYDAY + SETTINGS + ("/setup", "/setup.html", "/favicon.ico", "/nothing", "/family.ics"):
            for method in ("GET", "HEAD", "POST", "DELETE", "PUT", "OPTIONS", "PATCH", "ODD"):
                self.assertEqual(self.there(method, path, {} if method == "POST" else None)[0], 403, (method, path))
        self.assertEqual(self.there("DELETE", "/api/family/abc123")[0], 403)
        self.assertEqual(self.there("POST", "/api/board", {"note": {"text": "changed"}})[0], 403)
        self.assertEqual({n: get(self.dir, n) for n in DATA}, DATA)
        key = OPEN["feed_key"]
        status, headers, body = self.there("GET", "/family.ics?key=" + key)
        self.assertEqual((status, headers["Content-Type"]), (200, "text/calendar; charset=utf-8"))
        self.assertIn(b"SUMMARY:Dentist", body)
        status, headers, body = self.there("HEAD", "/family.ics?key=" + key)
        self.assertEqual((status, body), (200, b""))
        self.assertGreater(int(headers["Content-Length"]), 100)
        for wrong in ("?key=", "?key=" + key[:-1], "?key=%C3%A9", "?Key=" + key, "?key=wrong&key=" + key, "?" + key):
            self.assertEqual(self.there("GET", "/family.ics" + wrong)[0], 403, wrong)
        for method in ("POST", "DELETE", "PUT"):
            self.assertEqual(self.there(method, "/family.ics?key=" + key)[0], 403, method)
        self.assertEqual(self.there("GET", "/api/config?key=" + key)[0], 403)

    def test_this_device_works_as_before(self):
        for cfg in (OPEN, dict(OPEN, host="127.0.0.1")):
            self.use(cfg)
            for host in ("localhost", "127.0.0.1", "[::1]", "LOCALHOST"):
                for path in EVERYDAY + SETTINGS + ("/setup", "/family.ics"):
                    self.assertEqual(self.here("GET", path, Host="%s:%d" % (host, self.port))[0], 200, (host, path))

    def test_the_page_another_device_sees(self):
        for lang, words, where in (("en", "This dashboard only opens on its own device", "Settings, Calendars"),
                                   ("es", "Este panel solo se abre en su propio dispositivo", "Ajustes, Calendarios")):
            self.use(OPEN, language=lang)
            for path in ("/", "/setup"):
                status, headers, body = self.there("GET", path)
                page = body.decode("utf-8")
                self.assertEqual((status, headers["Content-Type"]), (403, "text/html; charset=utf-8"))
                self.assertIn(words, page)
                self.assertIn(where, page)
                self.assertIn('lang="%s"' % lang, page)
                self.assertNotRegex(page, "src=|href=|Austin|Alex|the-right-key")
        # it names the switch the way Settings does, in both languages
        switch = "Other devices on your Wi-Fi can open the dashboard"
        with open(os.path.join(REPO, "js", "i18n.js"), encoding="utf-8") as f:
            spanish = re.search(re.escape('"%s": ' % switch) + '"([^"]+)"', f.read()).group(1)
        self.assertIn('"%s"' % switch, self.s.ONLY_HERE["en"][2])
        self.assertIn('"%s"' % spanish, self.s.ONLY_HERE["es"][2])

    def test_when_the_family_lets_them_in(self):
        self.use(OPEN, wifi_dashboard=True)
        for path in EVERYDAY + ("/family.ics",):
            self.assertEqual(self.there("GET", path)[0], 200, path)
        self.assertEqual(self.there("POST", "/api/board", {"note": {"text": "Bread"}}, Origin="http://192.168.1.20:%d" % self.port)[0], 200)
        for path in SETTINGS + ("/api/hue", "/api/update"):
            self.assertEqual(self.there("GET", path)[0], 403, path)
        self.use(OPEN, allow_remote_setup=True)
        for path in EVERYDAY + SETTINGS:
            self.assertEqual(self.there("GET", path)[0], 200, path)

    def test_a_proxy_on_this_device_is_not_this_device(self):
        """tailscale serve and web servers answer on the network and pass requests on from 127.0.0.1."""
        self.use(OPEN, host="127.0.0.1")
        for headers in ({"X_Forwarded_For": "100.64.0.9"}, {"Forwarded": "for=100.64.0.9"}, {"X_Real_IP": "192.168.1.30"},
                        {"Host": "tablet.example.ts.net", "X_Forwarded_For": "100.64.0.9"}, {"Host": "tablet.example.ts.net"}, {"Host": "kitchen-pi"}):
            for path in EVERYDAY + SETTINGS:
                self.assertEqual(self.here("GET", path, **headers)[0], 403, (headers, path))
        # let in, it gets the everyday pages, and Settings still not
        self.use(OPEN, host="127.0.0.1", wifi_dashboard=True)
        self.assertEqual(self.here("GET", "/api/config", X_Forwarded_For="100.64.0.9")[0], 200)
        self.assertEqual(self.here("GET", "/api/setup", X_Forwarded_For="100.64.0.9")[0], 403)

    def test_this_device_by_its_own_wifi_address(self):
        """A kiosk browser whose start page is the tablet's own address keeps showing the dashboard."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.168.1.1", 9))
            except OSError:
                self.skipTest("no network")
            me = s.getsockname()[0]
        host = {"Host": "%s:%d" % (me, self.port)}
        self.assertEqual(ask(self.port, "GET", "/api/config", headers=host, to=me)[0], 200)
        self.assertEqual(ask(self.port, "GET", "/api/setup", headers=host, to=me)[0], 403)  # as before
        self.assertEqual(ask(self.port, "GET", "/api/config", headers=host, to=me, source=ELSEWHERE)[0], 403)
        self.assertEqual(ask(self.port, "GET", "/api/config", headers=dict(host, **{"X-Forwarded-For": "1.2.3.4"}), to=me)[0], 403)


class PhoneLink(Web):
    def test_the_key_is_made_once_and_kept(self):
        s = self.s
        old = dict(SETUP, host="0.0.0.0")
        put(self.dir, "config.json", old)
        cfg = s.ready_for_phones(s.load_config())
        self.assertGreater(len(cfg["feed_key"]), 20)
        self.assertEqual(get(self.dir, "config.json"), dict(old, feed_key=cfg["feed_key"], feed_old_link=True))
        self.assertEqual(self.there("GET", "/family.ics")[0], 200)  # phones that have the old link
        self.assertEqual(self.there("GET", "/family.ics?key=wrong")[0], 403)
        self.assertEqual(self.there("GET", "/")[0], 403)
        saved, errors = s.save_setup(dict(SETUP, feed_old_link=False))
        self.assertEqual((errors, saved["feed_old_link"], saved["feed_key"]), ([], False, cfg["feed_key"]))
        self.assertEqual(self.there("GET", "/family.ics")[0], 403)
        self.assertEqual(s.ready_for_phones(s.load_config()), saved)  # the next start changes nothing
        s.save_setup(dict(SETUP, feed_old_link=True))  # and it can't come back
        self.assertFalse(s.load_config()["feed_old_link"])

    def test_who_gets_the_old_link(self):
        for change, old_link, wifi in (({}, None, None), ({"host": "127.0.0.1"}, None, None), ({"host": "localhost"}, None, None),
                                       ({"host": "0.0.0.0"}, True, None), ({"host": ""}, True, None), ({"host": "192.168.1.20"}, True, None),
                                       ({"host": "0.0.0.0", "setup_complete": False}, None, None),
                                       ({"allowed_hosts": ["dash.example.com"]}, None, True),  # opened by a name of its own through a proxy
                                       ({"allowed_hosts": ["dash.example.com"], "wifi_dashboard": False}, None, False), ({"allowed_hosts": []}, None, None)):
            put(self.dir, "config.json", dict(SETUP, **change))
            cfg = self.s.ready_for_phones(self.s.load_config())
            self.assertEqual((cfg.get("feed_old_link"), cfg.get("wifi_dashboard")), (old_link, wifi), change)
            self.assertEqual(get(self.dir, "config.json"), cfg)

    def test_a_new_setup_that_is_opened_up_later(self):
        blank = dict(get(REPO, "config.json"), setup_complete=False)
        put(self.dir, "config.json", blank)
        self.s.ready_for_phones(self.s.load_config())  # its first start
        cfg, errors = self.s.save_setup(SETUP)
        self.assertEqual(errors, [])
        cfg["host"] = "0.0.0.0"  # typed into config.json, as the README says
        put(self.dir, "config.json", cfg)
        self.assertNotIn("feed_old_link", self.s.ready_for_phones(self.s.load_config()))

    def test_what_settings_shows(self):
        s = self.s
        self.assertNotIn("network", s.setup_view(dict(OPEN, host="127.0.0.1")))  # nothing new
        self.assertNotIn("network", s.setup_view(SETUP))
        view = s.setup_view(dict(OPEN, port=9000))
        self.assertRegex(view["network"]["links"][0], r"^http://(\d+\.\d+\.\d+\.\d+|<this tablet's address>):9000/family\.ics\?key=the-right-key-0123456789$")
        self.assertNotRegex(view["network"]["links"][0], r"//(127|0)\.")
        self.assertFalse(view["network"]["old_link"])
        self.assertTrue(s.setup_view(dict(OPEN, feed_old_link=True))["network"]["old_link"])
        self.assertEqual(s.phone_links(dict(OPEN, host="192.168.1.77", port=8765)), ["http://192.168.1.77:8765/family.ics?key=the-right-key-0123456789"])
        with mock.patch.object(s.socket, "socket", side_effect=OSError("no network")):
            for lang, address in (("en", "<this tablet's address>"), ("es", "<dirección de esta tableta>")):
                self.assertEqual(s.phone_links(dict(OPEN, port=8765, language=lang)), ["http://%s:8765/family.ics?key=the-right-key-0123456789" % address])
        # a proxy was turned away: the page it got says where the switch is, so the switch has to be there
        self.use(OPEN, host="127.0.0.1")
        self.here("GET", "/", X_Forwarded_For="100.64.0.9")
        self.assertEqual(s.setup_view(dict(OPEN, host="127.0.0.1"))["network"], {"links": [], "old_link": False})

    def test_saving_settings(self):
        s = self.s
        self.use(OPEN, wifi_dashboard=True, feed_old_link=True)
        cfg, errors = s.save_setup(SETUP)  # an older page, that doesn't know about them
        self.assertEqual((errors, cfg["wifi_dashboard"], cfg["feed_old_link"], cfg["feed_key"], cfg["host"]), ([], True, True, OPEN["feed_key"], "0.0.0.0"))
        cfg, errors = s.save_setup(dict(SETUP, wifi_dashboard=False, feed_key="mine", host="0.0.0.0"))
        self.assertEqual((errors, cfg["wifi_dashboard"], cfg["feed_key"]), ([], False, OPEN["feed_key"]))
        self.use(SETUP)
        self.assertNotIn("wifi_dashboard", s.save_setup(SETUP)[0])

    def test_restoring_a_backup_from_before_keeps_the_phones_link(self):
        self.use(SETUP)
        name = self.s.backup_now()
        self.use(OPEN, wifi_dashboard=True)
        self.s.restore_backup(name)
        self.assertEqual(get(self.dir, "config.json"), dict(SETUP, feed_key=OPEN["feed_key"], wifi_dashboard=True))

    def test_the_key_stays_out_of_logs_and_exports(self):
        self.use(OPEN, wifi_dashboard=True, feed_old_link=True)
        self.assertNotIn(OPEN["feed_key"], self.s.without_secrets("GET /family.ics?key=" + OPEN["feed_key"], OPEN))
        files = self.s.export_settings()["files"]["config.json"]
        self.assertEqual([k for k in files if k.startswith(("feed_", "wifi_"))], [])


class OtherWebsites(Web):
    def test_reading_is_refused_too(self):
        for path in ("/api/config", "/api/events?start=2026-07-06&end=2026-07-07", "/api/setup", "/api/backups/export", "/family.ics", "/js/app.js"):
            for headers in ({"Sec_Fetch_Site": "cross-site"}, {"Sec_Fetch_Site": "same-site"}, {"Origin": "https://example.com"}, {"Origin": "null"}):
                for method in ("GET", "HEAD"):
                    self.assertEqual(self.here(method, path, **headers)[0], 403, (method, path, headers))
            for headers in ({}, {"Sec_Fetch_Site": "same-origin"}, {"Sec_Fetch_Site": "none"}, {"Origin": "http://localhost:%d" % self.port, "Host": "localhost:%d" % self.port}):
                self.assertEqual(self.here("GET", path, **headers)[0], 200, (path, headers))
        for page in ("/", "/setup"):  # a link to it still opens it
            self.assertEqual(self.here("GET", page, Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="navigate")[0], 200)

    def test_headers_on_every_answer(self):
        for path in ("/", "/setup", "/js/app.js", "/api/config", "/nothing", "/family.ics"):
            for ask_it in (self.here, self.there):
                headers = ask_it("GET", path)[1]
                rules = headers["Content-Security-Policy"]
                self.assertEqual((headers["X-Frame-Options"], headers["X-Content-Type-Options"], headers["Referrer-Policy"]), ("SAMEORIGIN", "nosniff", "same-origin"), path)
                self.assertIn("frame-ancestors 'self'", rules)
                script = re.search(r"script-src ([^;]+)", rules).group(1)
                self.assertNotRegex(script, "unsafe|http|\\*")
        self.assertEqual(self.here("GET", "/api/nothing")[0], 404)

    def test_only_the_scripts_that_are_ours(self):
        rules, page = (lambda r: (r[1]["Content-Security-Policy"], r[2].decode("utf-8")))(self.here("GET", "/setup"))
        script = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
        self.assertIn("'sha256-%s'" % base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode(), rules)
        with open(os.path.join(self.dir, "setup.html"), "w", encoding="utf-8", newline="\r\n") as f:  # unzipped on Windows; browsers read it the same
            f.write(page)
        self.assertEqual(self.here("GET", "/setup")[1]["Content-Security-Policy"], rules)
        # no script inside an attribute, which these rules would stop
        for f in ["index.html", "setup.html"] + ["js/" + f for f in os.listdir(os.path.join(REPO, "js")) if f not in ("leaflet.js", "qrcode.js", "notes.js")]:
            with open(os.path.join(REPO, f), encoding="utf-8") as text:
                self.assertEqual(re.findall(r"[\s'\"]on[a-z]+=\\?[\"'][^\"']*", text.read()), [], f)

    def test_the_test_page_is_gone(self):
        self.assertEqual(self.here("POST", "/api/email", {"from": "alex@example.com", "subject": "Dentist July 6 3pm", "body": ""})[0], 404)
        self.assertEqual(get(self.dir, "family_calendar.json"), DATA["family_calendar.json"])
        for f in os.listdir(os.path.join(REPO, "js")):
            with open(os.path.join(REPO, "js", f), encoding="utf-8") as text:
                self.assertNotRegex(text.read(), "(?i)testbed|/api/email", f)


class Limits(Web):
    def test_odd_content_gets_an_answer(self):
        for body in (b"", b"{", b"[]", b'"x"', b"5", b"null", b"\xff\xfe"):
            request = b"POST /api/family HTTP/1.1\r\nHost: localhost\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)
            self.assertRegex(raw(self.port, request), rb"^HTTP/1.0 400 ", body)
        for path, body in (("/api/family", {"start": 5, "end": 6}), ("/api/family", {"start": "2026-07-06", "end": "2026-07-06T10:00:00-05:00"}), ("/api/board", {"note": "x"}),
                           ("/api/board", {"world": 5}), ("/api/overrides", {"key": "x", "color": 5}), ("/api/people", {"people": ["x"]}), ("/api/setup", {"calendars": ["x"]}),
                           ("/api/setup", {"location": [1]})):
            status, _, answer = self.here("POST", path, body)
            self.assertEqual((status, "error" in json.loads(answer) or "errors" in json.loads(answer)), (400, True), (path, body))
        self.assertEqual(get(self.dir, "config.json"), OPEN)
        self.assertEqual({n: get(self.dir, n) for n in DATA}, DATA)

    def test_requests_that_are_not_even_http(self):
        with mock.patch("sys.stderr", io.StringIO()) as said:
            for request in (b"\x16\x03\x01\x02\x00\x01\x00\x01\xfc\r\n", b"GET\r\n\r\n", b"GET / HTTP/9.9\r\n\r\n", b"\r\n", b"GET //[ HTTP/1.1\r\nHost: localhost\r\n\r\n",
                            b"GET / HTTP/1.1\r\nHost: [\r\n\r\n", b"GET http://localhost/api/setup HTTP/1.1\r\nHost: example.com\r\n\r\n", b"GET /family.ics?key=%zz HTTP/1.1\r\nHost: kitchen-pi\r\n\r\n"):
                self.assertNotIn(b" 200 ", raw(self.port, request)[:20], request)
            self.assertEqual(self.here("GET", "/api/config")[0], 200)
        self.assertNotIn("Traceback", said.getvalue())

    def test_content_length(self):
        for length in (b"-1", b"-99999999", b"99999999999", b"x", b"2000001"):
            request = b"POST /api/board HTTP/1.1\r\nHost: localhost\r\nContent-Length: %s\r\n\r\n{}" % length
            began = time.time()
            self.assertRegex(raw(self.port, request), rb"^HTTP/1.0 400 ", length)
            self.assertLess(time.time() - began, 5)

    def test_a_connection_that_stops_halfway_is_dropped(self):
        self.assertEqual(self.s.Handler.timeout, 30)
        self.s.Handler.timeout = 1
        for start in (b"", b"GET / HT", b"GET / HTTP/1.1\r\nHost: localhost\r\n", b"POST /api/board HTTP/1.1\r\nHost: localhost\r\nContent-Length: 50\r\n\r\n{"):
            began = time.time()
            raw(self.port, start, wait=15)
            self.assertLess(time.time() - began, 10, start)

    def test_head_is_get_without_the_content(self):
        for path in ("/", "/js/app.js", "/api/config", "/api/setup", "/nothing"):
            got, head = self.here("GET", path), self.here("HEAD", path)
            self.assertEqual((head[0], head[2]), (got[0], b""), path)
            for name in ("Content-Type", "Content-Length", "Content-Security-Policy"):
                self.assertEqual(head[1][name], got[1][name], (path, name))
        self.assertEqual(self.here("HEAD", "/", Host="example.com")[0], 403)

    def test_events_for_a_sensible_time(self):
        def status(start, end):
            return self.here("GET", "/api/events?start=%s&end=%s" % (start, end))[0]
        self.assertEqual(status("2026-10-27", "2027-12-29"), 200)  # what the search asks for
        self.assertEqual(status("2026-07-06", "2026-07-06"), 200)
        for start, end in (("2026-01-01", "2036-01-01"), ("0001-01-01", "9999-12-31"), ("9999-12-01", "9999-12-31"), ("2026-07-06", "2026-07-05"), ("x", "2026-07-05")):
            self.assertEqual(status(start, end), 400, (start, end))
        with open(os.path.join(REPO, "js", "calendar-tools.js"), encoding="utf-8") as f:
            self.assertIn("api.events(addDays(t,-62),addDays(t,366),false)", f.read())

    def test_downloads_stop_at_a_limit(self):
        big = b"X" * 5000

        class Quiet(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                if self.path == "/says":
                    self.send_header("Content-Length", "5000")
                if self.path == "/short":
                    self.send_header("Content-Length", "9000")
                self.end_headers()
                self.wfile.write(big)
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        url = "http://127.0.0.1:%d/" % web.server_address[1]
        self.assertEqual((self.s.http_get(url), self.s.http_get(url + "says")), (big, big))
        self.assertEqual(self.s.MAX_DOWNLOAD, 30_000_000)
        with self.assertRaises(http.client.IncompleteRead):  # half a calendar is never taken for a whole one
            self.s.http_get(url + "short")
        self.s.MAX_DOWNLOAD = 4999
        for path in ("", "says"):
            with self.assertRaisesRegex(ValueError, "too big"):
                self.s.http_get(url + path)


def zipped(files, folder="Family Dashboard/"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(folder + name, content)
    return b.getvalue()


def version(v):
    return zipped({"server.py": 'APP_VERSION = "%s"\n' % v, "index.html": "new page", "setup.html": "new page"})


class SafeUpdates(base.Case):
    def setUp(self):
        super().setUp()
        self.downloads = os.path.join(self.dir, "Downloads")
        os.mkdir(self.downloads)
        self.s.downloads_folders = lambda: [self.downloads]
        self.s.try_out = mock.Mock()
        put(self.dir, "index.html", "old page")
        put(self.dir, "setup.html", "old page")
        self.online = {}  # what GitHub answers: address -> content
        self.s.http_get = self.github
        self.live, self.dev = self.s.CHANNELS["live"], self.s.CHANNELS["dev"]

    def github(self, url, **how):
        if url not in self.online:
            raise OSError("no internet")
        return self.online[url]

    def release(self, v, content=None, channel=None, **change):
        content = version(v) if content is None else content
        man = dict({"version": v, "url": "https://example.com/new.zip", "sha256": hashlib.sha256(content).hexdigest()}, **change)
        self.online[man["url"]] = content
        self.online[channel or self.live] = json.dumps(man).encode()

    def drop(self, v, content=None):
        with open(os.path.join(self.downloads, "Family-Dashboard-%s.zip" % v), "wb") as f:
            f.write(version(v) if content is None else content)

    def page(self):
        with open(os.path.join(self.dir, "index.html"), encoding="utf-8") as f:
            return f.read()

    def refused(self, words, **how):
        with self.assertRaisesRegex(ValueError, words):
            self.s.apply_update(SETUP, **how)
        self.assertEqual(self.page(), "old page")
        self.assertFalse(self.s.try_out.called)
        self.assertFalse(self.s.schedule_restart.called)

    def test_a_zip_in_downloads_never_installs_by_itself(self):
        s, cfg = self.s, dict(SETUP, auto_update=True)
        self.release(VERSION)
        for online in (True, False):
            if not online:
                self.online.clear()
            self.drop("99.0")
            s._update_state.update(checked=0, available=None, tries=("", 0))
            with mock.patch.object(s, "_install", wraps=s._install) as install:
                for minute in range(0, 120, 10):
                    s.daily_update_check(cfg, datetime(2026, 12, 29, 3).replace(hour=3 + minute // 60, minute=minute % 60))
            self.assertFalse(install.called)
            self.assertIsNone(s._update_state["available"])  # no orange dot either
        self.assertEqual(self.page(), "old page")
        # nor when GitHub stops answering between the check and the install
        self.refused("newest version", overnight=True)
        self.release("1.0")  # nor going back to Live
        self.refused("newest version", overnight=True)
        self.online.clear()
        # but someone can install it
        self.assertEqual(s.apply_update(cfg), {"ok": True, "version": "99.0"})
        self.assertEqual(self.page(), "new page")

    def test_opening_settings_does_not_light_the_dot(self):
        self.release(VERSION)
        self.drop("99.0")
        h = object.__new__(self.s.Handler)
        h.path, h.command, h.client_address, h.headers, h.send_json = "/api/update", "GET", ("127.0.0.1", 1), {"Host": "localhost"}, mock.Mock()
        h.do_GET()
        info = h.send_json.call_args[0][0]
        self.assertEqual((info["available"], info["source"]), ("99.0", "downloads"))
        self.assertIsNone(self.s._update_state["available"])

    def test_a_zip_in_downloads_is_compared_with_github(self):
        def verified():
            return self.s.check_update(SETUP).get("verified")
        self.drop("99.0")
        self.assertIsNone(verified())  # GitHub can't be reached
        self.release(VERSION)
        self.assertIsNone(verified())  # it doesn't have that version
        self.release("99.0", channel=self.dev)
        self.assertTrue(verified())  # the newest Dev build, on a tablet that gets Live
        self.release("99.0", version("99.0") + b"\0", channel=self.dev)
        self.assertIs(verified(), False)
        self.refused("isn't the same")

    def test_what_an_online_update_needs(self):
        self.release("99.0", url="http://example.com/new.zip")
        self.refused("isn't secure")
        self.release("99.0", sha256="")
        self.refused("without a checksum")
        self.release("99.0", sha256="0" * 64)
        self.refused("didn't match")
        self.release("99.0", version("98.0"))
        self.refused("isn't the version")
        self.release("99.0", version(VERSION))
        self.refused("isn't the version")
        self.release("99.0")
        self.online["http://example.com/m.json"] = self.online[self.live]
        with self.assertRaisesRegex(ValueError, "isn't secure"):
            self.s.apply_update(dict(SETUP, update_url="http://example.com/m.json"))
        self.assertEqual(self.s.apply_update(SETUP), {"ok": True, "version": "99.0"})
        self.assertEqual(self.page(), "new page")
        self.assertEqual(get(self.dir, "update_state.json") if os.path.exists(self.s.UPDATE_PATH) else {}, {})  # the test build knows nothing about it

    def test_a_zip_that_unpacks_to_too_much(self):
        many = zipped(dict({"server.py": 'APP_VERSION = "99.0"\n'}, **{"js/a%d.js" % i: "" for i in range(2000)}))
        huge = zipped({"server.py": b'APP_VERSION = "99.0"\n' + b"\0" * 61_000_000, "index.html": "x", "setup.html": "x"})
        self.assertLess(len(huge), 100_000)
        for content in (many, huge):
            self.release("99.0", content)
            self.refused("too big")
            self.online.clear()
            self.drop("99.0", content)
            self.assertIsNone(self.s.check_update(SETUP)["available"])
        with zipfile.ZipFile(io.BytesIO(version("99.0"))) as z:
            self.assertEqual(len(self.s.build_files(z)), 3)

    def test_a_full_disk_changes_nothing(self):
        settle = zipped({"server.py": 'APP_VERSION = "99.0"\ndef settle_update(): pass\n', "index.html": "new page", "setup.html": "new page", "js/new.js": "new"})
        self.release("99.0", settle)
        with open(os.path.join(self.dir, "server.py"), "rb") as f:
            before = f.read()
        real_replace, real_sync = os.replace, os.fsync

        def full(*a):  # while the new files are being written
            raise OSError(28, "No space left on device")

        def stuck(a, b):  # while they take the place of the old ones, after some already did
            if b.endswith("setup.html"):
                stuck.times += 1
                if stuck.times == 1:
                    raise OSError(5, "Input/output error")
            real_replace(a, b)
        stuck.times = 0
        code = self.s._write_code
        for how in ("full", "stuck"):
            def write(files):
                with mock.patch.object(self.s.os, "fsync", full if how == "full" and b"99.0" in files["server.py"] else real_sync), \
                        mock.patch.object(self.s.os, "replace", stuck if how == "stuck" else real_replace):
                    code(files)
            with mock.patch.object(self.s, "_write_code", write), self.assertRaisesRegex(ValueError, "Your current version stays"):
                self.s.apply_update(SETUP)
            self.assertEqual(self.page(), "old page", how)
            with open(os.path.join(self.dir, "server.py"), "rb") as f:
                self.assertEqual(f.read(), before, how)
            self.assertEqual([f for d, _, fs in os.walk(self.dir) for f in fs if f.endswith(".new")], [], how)
            self.assertEqual(get(self.dir, "update_state.json"), {}, how)
            self.assertFalse(self.s.schedule_restart.called)
        self.assertEqual(self.s.apply_update(SETUP)["version"], "99.0")  # once there is room again
        self.assertEqual(get(self.dir, "update_state.json")["pending"]["version"], "99.0")

    def test_two_installs_at_once(self):
        self.release("99.0")
        started, go_on = threading.Event(), threading.Event()
        self.s.try_out.side_effect = lambda *a: (started.set(), go_on.wait(20))
        first = []
        t = threading.Thread(target=lambda: first.append(self.s.apply_update(SETUP)))
        t.start()
        self.assertTrue(started.wait(20))
        with self.assertRaisesRegex(ValueError, "already being installed"):
            self.s.apply_update(SETUP)
        go_on.set()
        t.join()
        self.assertEqual(first, [{"ok": True, "version": "99.0"}])
        self.assertEqual((self.s.try_out.call_count, self.s.schedule_restart.call_count), (1, 1))
        with self.assertRaisesRegex(ValueError, "already being installed"):  # until the restart
            self.s.apply_update(SETUP)

    def test_a_failed_install_can_be_tried_again(self):
        self.release("99.0")
        self.s.try_out.side_effect = [ValueError("test run"), None]
        with self.assertRaisesRegex(ValueError, "test run"):
            self.s.apply_update(SETUP)
        self.assertEqual(self.s.apply_update(SETUP)["version"], "99.0")


class Private(Web):
    def test_flight_feeds_get_a_rounded_position(self):
        s = self.s
        home = {"name": "Home", "lat": 30.26729, "lon": -97.74306}
        cfg = dict(SETUP, location=home, flights={"radius_miles": 10})
        asked = []

        def feed(url, **how):
            asked.append(url)
            planes = [{"hex": "aaaaa1", "flight": "NEAR1", "lat": 30.27729, "lon": -97.74306}, {"hex": "aaaaa2", "flight": "EDGE1", "lat": 30.26729 + 9.9 / 69.09, "lon": -97.74306},
                      {"hex": "aaaaa3", "flight": "FAR1", "lat": 30.26729 + 10.2 / 69.09, "lon": -97.74306}]
            return json.dumps({"ac": [dict(p, alt_baro=3000, t="A321") for p in planes]}).encode()
        with mock.patch.object(s, "http_get", feed):
            got = s.get_flights(cfg)
        self.assertEqual(asked, ["https://api.airplanes.live/v2/point/30.27/-97.74/10"])  # 11 miles are 9.6 nautical ones
        self.assertEqual([(f["callsign"], f["dist"], f["dir"]) for f in got["flights"]], [("NEAR1", 0.7, "N"), ("EDGE1", 9.9, "N")])
        self.assertEqual(got["home"], {"lat": 30.26729, "lon": -97.74306})  # for the map on the screen
        # rounding moves the center by up to half a mile, and the mile more covers it
        for lat, lon in ((0.005, 0.005), (30.005, -97.745), (64.995, 20.005)):
            self.assertLess(s.haversine_miles(lat, lon, round(lat, 2), round(lon, 2)), 1)
        del asked[:]
        s._flight_cache["data"] = s._flight_state["good"] = None
        with mock.patch.object(s, "http_get", feed):  # a feed of the family's own choice is an outside one too
            s.get_flights(dict(cfg, flights={"radius_miles": 10, "online_url": "https://example.com/{lat}/{lon}/{radius_nm}"}))
        self.assertEqual(asked, ["https://example.com/30.27/-97.74/10"])

    def test_storm_warnings_keep_the_exact_place(self):
        with mock.patch.object(self.s.urllib.request, "urlopen", side_effect=OSError("off")) as opened:
            self.s.weather_alerts(dict(SETUP, location={"lat": 30.26729, "lon": -97.74306}))
        self.assertTrue(opened.call_args[0][0].full_url.endswith("point=30.267,-97.743"))

    def test_settings_page_gets_no_keys(self):
        self.use(OPEN, hue={"bridge_ip": "192.168.1.20", "username": "HueUserName1234567890", "rooms": ["1"]})
        text = self.here("GET", "/api/setup")[2].decode("utf-8")
        self.assertNotIn("HueUserName", text)
        self.assertEqual(json.loads(text)["hue"], {"bridge_ip": "192.168.1.20", "rooms": ["1"]})
        self.assertNotIn("feed_key", json.loads(text))
        self.assertEqual(get(self.dir, "config.json")["hue"]["username"], "HueUserName1234567890")
        self.assertEqual(self.s.save_setup(json.loads(text))[0]["hue"]["username"], "HueUserName1234567890")

    def test_the_saved_email_password_only_goes_where_it_was_saved_for(self):
        saved = {"imap_host": "imap.example.com", "username": "dash@example.com", "app_password": "secret"}
        for asked, want in (({"imap_host": "imap.example.com", "username": "dash@example.com", "app_password": ""}, "secret"),
                            ({"username": " Dash@Example.com "}, "secret"), ({"imap_host": "IMAP.example.com", "username": "dash@example.com"}, "secret"),
                            ({"imap_host": "mail.other.example", "username": "dash@example.com"}, ""), ({"username": "other@example.com"}, ""), ({}, ""),
                            ({"imap_host": "mail.other.example", "username": "x@example.com", "app_password": "typed"}, "typed")):
            self.assertEqual(self.s.login_to_test(saved, asked)[2], want, asked)
        self.assertEqual(self.s.login_to_test({"username": "dash@gmail.com", "app_password": "secret"}, {"imap_host": "imap.gmail.com", "username": "dash@gmail.com"})[2], "secret")
        with mock.patch.object(self.s, "test_email_login", return_value={"ok": True}) as login:
            self.here("POST", "/api/setup/test-email", {"imap_host": "mail.other.example", "username": "dashboard@example.com", "app_password": ""})
            self.here("POST", "/api/setup/test-email", {"username": "dashboard@example.com", "app_password": ""})
        self.assertEqual([c[0] for c in login.call_args_list], [("mail.other.example", "dashboard@example.com", ""), ("imap.gmail.com", "dashboard@example.com", "not-a-real-one")])

    def test_links_in_capitals(self):
        cals = [{"name": "Alex", "color": "#111111", "ics": link} for link in ("Https://example.com/Alex/Private.ics", "WEBCAL://example.com/A.ics", "https://example.com/B.ics")]
        cfg, errors = self.s.save_setup(dict(SETUP, calendars=cals, update_url="HTTPS://example.com/M.json"))
        self.assertEqual(errors, [])
        self.assertEqual([c["ics"] for c in cfg["calendars"][1:]], ["https://example.com/Alex/Private.ics", "webcal://example.com/A.ics", "https://example.com/B.ics"])
        self.assertEqual(cfg["update_url"], "https://example.com/M.json")
        with mock.patch.object(self.s.urllib.request, "urlopen", side_effect=OSError("stop")) as fetch:  # one saved like that before
            self.assertRaises(OSError, self.s._download_ics, "Webcal://example.com/A.ics")
        self.assertEqual(fetch.call_args[0][0].full_url, "https://example.com/A.ics")

    def test_errors_do_not_show_private_links(self):
        secret = "private-0123456789abcdef0123"
        links = ["https://calendar.google.com/calendar/ical/alex%%40example.com/%s/basic .ics" % secret,  # a space: Python's error repeats the link
                 "gopher://example.com/%s" % secret, "http://127.0.0.1:1/%s.ics" % secret, "https://[bad/%s" % secret]
        self.use(OPEN, calendars=[{"name": "Cal %d" % i, "ics": link} for i, link in enumerate(links)])
        for refresh in ("", "&refresh=1"):
            events = self.here("GET", "/api/events?start=2026-07-06&end=2026-07-07" + refresh)[2].decode("utf-8")
            self.assertEqual(len(json.loads(events)["errors"]), 4)
            health = self.here("GET", "/api/health")[2].decode("utf-8")
            self.assertGreaterEqual(len(json.loads(health)["problems"]), 4)
            for text in (events, health):
                self.assertNotRegex(text, "0123456789|alex")
        answer = self.here("POST", "/api/setup/test-calendar", {"ics": links[0]})[2].decode("utf-8")
        self.assertIn("Couldn't reach that link", answer)
        self.assertNotRegex(answer, "0123456789|alex")

    def exported(self, change):
        data = json.loads(json.dumps(self.s.export_settings()))
        change(data["files"])
        return data

    def test_an_import_only_brings_links_that_are_links(self):
        put(self.dir, "ours.ics", "BEGIN:VCALENDAR")
        for link, fine in (("https://example.com/a.ics", True), ("WEBCAL://example.com/a.ics", True), ("http://192.168.1.9/a.ics", True), ("ours.ics", True), ("calendars/ours.ics", True), ("", True),
                           ("/etc/passwd", False), ("../secret.ics", False), ("calendars/../../secret.ics", False), ("file:///etc/passwd", False), ("ftp://example.com/a.ics", False), ("javascript://x", False)):
            data = self.exported(lambda f: f["config.json"].update(calendars=[{"name": "Work", "color": "#111111", "ics": link}]))
            if fine:
                self.assertEqual(self.s.check_export(data)["config.json"]["calendars"][0]["ics"], self.s.clean_link(link), link)
            else:
                with self.assertRaisesRegex(ValueError, 'The calendar "Work" in that file has a link', msg=link):
                    self.s.check_export(data)

    def test_an_import_only_brings_colors_that_are_colors(self):
        bad = '#111111"><img src=x>'

        def change(f):
            f["config.json"]["people"][0]["color"] = f["config.json"]["calendars"][1]["color"] = f["config.json"]["filters"][0]["color"] = bad
            f["config.json"]["flights"] = {"radius_miles": bad, "source": "online"}
            f["config.json"]["update_url"] = "http://example.com/m.json"
            f["overrides.json"].update({"card|clock": {"color": "#00ff00", "strong": True}, "x": {"color": bad, "emoji": "x"}, "y": {"color": "#12345g"}, "z": {"color": "#123456\n"}})
        files = self.s.check_export(self.exported(change))
        cfg = files["config.json"]
        self.assertNotIn("<img", json.dumps(files))
        self.assertEqual([cfg["people"][0]["color"], cfg["people"][1]["color"], cfg["calendars"][1]["color"], cfg["calendars"][0]["color"], cfg["filters"][0]["color"]],
                         ["#4f8cff", "#654321", "#4f8cff", "#2bb673", ""])
        self.assertEqual(files["overrides.json"], {"card|note": {"color": "#ff0000"}, "card|clock": {"color": "#00ff00", "strong": True}, "x": {"emoji": "x"}, "y": {}, "z": {}})
        self.assertNotIn("update_url", cfg)
        self.assertEqual(cfg["flights"], {"source": "online"})
        # and what is fine goes along as it is
        fine = self.exported(lambda f: f["config.json"].update(update_url="https://example.com/m.json"))
        self.assertEqual(self.s.check_export(fine), fine["files"])

    def test_an_import_keeps_this_devices_own_link(self):
        self.s.try_out = mock.Mock()
        self.use(OPEN, wifi_dashboard=False)
        data = self.exported(lambda f: f["config.json"].update(feed_key="from another device", feed_old_link=True, wifi_dashboard=True))
        self.s.import_settings(data)
        cfg = get(self.dir, "config.json")
        self.assertEqual((cfg["feed_key"], cfg["wifi_dashboard"], cfg.get("feed_old_link")), (OPEN["feed_key"], False, None))

    def test_the_map_library_is_our_own(self):
        with open(os.path.join(REPO, "js", "leaflet.js"), encoding="utf-8") as f:
            script = f.read()
        with open(os.path.join(REPO, "css", "leaflet.css"), encoding="utf-8") as f:
            style = f.read()
        for text in (script, style):
            self.assertIn("Redistribution and use in source and binary forms", text[:2000])
            self.assertIn("Agafonkin", text[:2000])
            self.assertNotIn("sourceMappingURL", text)
        self.assertNotIn("images/", style)
        # an update notices when one is missing, also from 1.4.2
        with open(os.path.join(REPO, "index.html"), encoding="utf-8") as f:
            self.assertLessEqual({"js/leaflet.js", "css/leaflet.css"}, set(self.s.PAGE_FILE_RE.findall(f.read())))
        for f in ("index.html", "setup.html", "js/details.js", "js/core.js"):
            with open(os.path.join(REPO, f), encoding="utf-8") as text:
                self.assertNotIn("cdnjs", text.read(), f)


class RealStart(unittest.TestCase):
    """A real dashboard. Borrows its start and stop from test_server.Running, without running those tests again."""
    setUp, install, run_app, call, wait_for, serve = (getattr(base.Running, n) for n in ("setUp", "install", "run_app", "call", "wait_for", "serve"))

    def test_a_1_4_2_setup_keeps_working(self):
        before = dict(SETUP, host="127.0.0.1", port=self.port, extra="kept")
        self.install(REPO, "")
        put(self.app, "config.json", before)
        os.chmod(os.path.join(self.app, "config.json"), 0o644)
        self.run_app()
        cfg = get(self.app, "config.json")
        self.assertEqual(dict(before, feed_key=cfg["feed_key"]), without_ids(cfg))  # nothing else is new
        self.assertEqual(get(self.app, "config.backup.json"), cfg)
        view = self.call("GET", "/api/setup")[1]
        self.assertNotIn("network", view)
        self.assertEqual(self.call("POST", "/api/setup", view), (200, {"ok": True, "errors": []}))
        saved = get(self.app, "config.json")
        self.assertEqual([k for k in ("wifi_dashboard", "feed_old_link", "network") if k in saved], [])
        self.assertEqual((saved["feed_key"], saved["hue"], saved["extra"]), (cfg["feed_key"], before["hue"], "kept"))

    @unittest.skipUnless(hasattr(os, "geteuid"), "not on Windows")
    def test_other_users_cannot_read_the_familys_files(self):
        self.install(REPO, "")
        for f in ("config.json", "family_calendar.json"):
            os.chmod(os.path.join(self.app, f), 0o644)  # as older versions left them
        put(self.app, "config.damaged-20260101-000000.json", SETUP)
        self.run_app()
        self.call("POST", "/api/backups", {})
        self.call("POST", "/api/board", {"note": {"text": "x"}})

        def mode(*path):
            return stat.S_IMODE(os.stat(os.path.join(self.app, *path)).st_mode)
        for f in ("config.json", "config.backup.json", "family_calendar.json", "board.json", "whatsnew.json", "config.damaged-20260101-000000.json"):
            self.assertEqual(oct(mode(f)), "0o600", f)
        self.assertEqual(oct(mode("backups")), "0o700")
        for f in os.listdir(os.path.join(self.app, "backups")):
            self.assertEqual(oct(mode("backups", f)), "0o600", f)

    def test_an_update_leaves_the_program_readable(self):
        self.install(REPO, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9")))
        self.run_app()
        self.assertEqual(self.call("POST", "/api/update", {}), (200, {"ok": True, "version": "9.9.9"}))
        self.wait_for("9.9.9")
        for f in ("server.py", "index.html", "js/leaflet.js"):
            self.assertEqual(oct(stat.S_IMODE(os.stat(os.path.join(self.app, *f.split("/"))).st_mode)), "0o644", f)

    def test_updating_a_1_4_2_that_phones_use(self):
        zipped = os.path.join(REPO, "builds", "Family-Dashboard-1.4.2.zip")
        if not os.path.exists(zipped):
            self.skipTest("no 1.4.2 zip here")
        self.install(zipped, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9")))
        self.cfg["host"] = "0.0.0.0"
        put(self.app, "config.json", self.cfg)
        self.run_app()
        host = {"Host": "192.168.1.20:%d" % self.port}
        self.assertEqual(ask(self.port, "GET", "/api/config", headers=host, source=ELSEWHERE)[0], 200)  # what 1.4.2 lets anyone do
        self.assertEqual(self.call("POST", "/api/update", {}), (200, {"ok": True, "version": "9.9.9"}))
        self.wait_for("9.9.9")
        cfg = get(self.app, "config.json")
        self.assertEqual(without_ids(cfg), dict(self.cfg, feed_key=cfg["feed_key"], feed_old_link=True))
        self.assertEqual({n: get(self.app, n) for n in DATA}, DATA)
        self.assertEqual(ask(self.port, "GET", "/family.ics", headers=host, source=ELSEWHERE)[0], 200)
        self.assertEqual(ask(self.port, "GET", "/api/config", headers=host, source=ELSEWHERE)[0], 403)

    def test_open_to_the_wifi(self):
        """Started with "host" set the way the README says, and asked by another device."""
        self.install(REPO, "")
        put(self.app, "config.json", dict(SETUP, host="0.0.0.0", port=self.port))
        self.run_app()
        host = {"Host": "192.168.1.20:%d" % self.port}
        for path, status in (("/", 403), ("/api/config", 403), ("/api/setup", 403), ("/family.ics", 200)):  # phones added before 1.4.3
            self.assertEqual(ask(self.port, "GET", path, headers=host, source=ELSEWHERE)[0], status, path)
        view = self.call("GET", "/api/setup")[1]
        link = view["network"]["links"][0]
        self.assertTrue(view["network"]["old_link"])
        self.call("POST", "/api/setup", dict(view, feed_old_link=False))
        self.assertEqual(ask(self.port, "GET", "/family.ics", headers=host, source=ELSEWHERE)[0], 403)
        self.assertEqual(ask(self.port, "GET", "/family.ics" + link[link.index("?"):], headers=host, source=ELSEWHERE)[0], 200)


if __name__ == "__main__":
    unittest.main()
