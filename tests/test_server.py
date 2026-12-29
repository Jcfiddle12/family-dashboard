"""Tests for server.py and make_release.py. Standard library only, no internet needed.
Run from the repo folder:  python3 -m unittest discover tests
Everything happens in temporary folders; the repo and any real dashboard are left alone."""
import contextlib
import email.message
import functools
import hashlib
import http.client
import http.server
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from datetime import date, datetime, timedelta, timezone
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(TZ="America/Chicago", no_proxy="127.0.0.1", NO_PROXY="127.0.0.1", PYTHONDONTWRITEBYTECODE="1")
if hasattr(time, "tzset"):
    time.tzset()
sys.dont_write_bytecode = True
VERSION = re.search(r'APP_VERSION = "([^"]+)"', open(os.path.join(REPO, "server.py"), encoding="utf-8").read()).group(1)

FAMILY = {"events": [{"id": "abc123", "title": "Dentist", "allDay": False, "person": "Sam", "start": "2026-07-06T09:00:00-05:00",
                      "end": "2026-07-06T10:00:00-05:00"}], "inbox_log": [{"id": "aaaaaa", "status": "done", "subject": "Real email"}]}
BOARD = {"layout": ["note", "hue", "meals"], "note": {"text": "Milk", "updated": ""}, "meals": {"2099-12-24": {"text": "Tacos", "emoji": ""}}}
COLORS = {"card|note": {"color": "#ff0000"}}
SETUP = {
    "setup_complete": True, "open_browser": False, "timezone": "America/Chicago", "location": {"name": "Austin, TX", "lat": 30.3, "lon": -97.7},
    "people": [{"name": "Alex", "color": "#123456", "emails": ["alex@example.com"]}, {"name": "Sam", "color": "#654321", "emails": []}],
    "calendars": [{"name": "Our Family", "color": "#2bb673", "source": "dashboard"},
                  {"name": "Alex Work", "color": "#111111", "ics": "http://127.0.0.1:1/work.ics", "person": "Alex"}],
    "filters": [{"name": "Trips", "color": "#4f8cff", "emoji": ""}], "language": "es", "idle_minutes": 7,
    "hue": {"bridge_ip": "127.0.0.1", "username": "test", "rooms": ["1", "2"]},
    "email_inbox": {"enabled": False, "username": "dashboard@example.com", "app_password": "not-a-real-one", "allowed_senders": ["chris@example.com"]},
}
DATA = {"family_calendar.json": FAMILY, "board.json": BOARD, "overrides.json": COLORS}


def put(folder, name, data):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def get(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return json.load(f)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Case(unittest.TestCase):
    """Each test gets its own copy of server.py in an empty folder, loaded as self.s."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fd-test-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        shutil.copy(os.path.join(REPO, "server.py"), self.dir)
        spec = importlib.util.spec_from_file_location("fd_server", os.path.join(self.dir, "server.py"))
        self.s = importlib.util.module_from_spec(spec)
        out = contextlib.redirect_stdout(io.StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)
        spec.loader.exec_module(self.s)
        self.s.schedule_restart = mock.Mock()
        put(self.dir, "config.json", SETUP)

    def events(self, body, start, end):
        ics = "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\nUID:%d\r\n%s\r\nEND:VEVENT\r\n" % (i, "\r\n".join(e.split("|")))
                                              for i, e in enumerate(body)) + "END:VCALENDAR\r\n"
        return self.s.events_in_range(self.s.parse_ics(ics), date.fromisoformat(start), date.fromisoformat(end), "Test", "#000000")

    def starts(self, body, start, end):
        return sorted(e["start"][:16] for e in self.events([body], start, end))


class TimeZones(Case):
    def weekly(self, tzid):
        return self.starts("DTSTART;TZID=%s:20260105T090000|DTEND;TZID=%s:20260105T100000|RRULE:FREQ=WEEKLY" % (tzid, tzid), "2026-07-06", "2026-07-07")

    def test_repeats_keep_their_time_all_year(self):
        self.assertEqual(self.weekly("America/Chicago"), ["2026-07-06T09:00"])
        self.assertEqual(self.weekly("Central Standard Time"), ["2026-07-06T09:00"])  # Outlook's name for it
        self.assertEqual(self.weekly('"Eastern Standard Time"'), ["2026-07-06T08:00"])
        self.assertEqual(self.weekly("Some Zone Nobody Knows"), ["2026-07-06T09:00"])
        self.assertEqual(self.weekly("/example.org/20260101/America/New_York"), ["2026-07-06T08:00"])

    def test_every_windows_name_is_a_real_zone(self):
        self.assertGreater(len(self.s.WINDOWS_ZONES), 130)
        for name in self.s.WINDOWS_ZONES:
            self.assertIsNotNone(self.s._get_tz(name), name)

    def test_device_zone_matches_the_real_one(self):
        zone = self.s.ZoneInfo("America/Chicago")
        for hour in range(0, 24 * 365, 7):
            t = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=hour)
            self.assertEqual(t.astimezone(self.s.LOCAL).replace(tzinfo=None), t.astimezone(zone).replace(tzinfo=None))
            self.assertEqual(t.astimezone(self.s.LOCAL).astimezone(timezone.utc), t)
        for t in ("2026-11-01T06:30", "2026-11-01T07:30", "2026-03-08T07:59", "2026-03-08T08:00"):  # around the clock changes
            t = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            self.assertEqual(t.astimezone(self.s.LOCAL).astimezone(timezone.utc), t)

    def invite(self, tzid):
        msg = email.message.EmailMessage()
        msg["Authentication-Results"] = "mx.google.com; dmarc=pass header.from=example.com"
        msg["From"], msg["Subject"] = "alex@example.com", "Practice"
        msg.set_content("See the invite")
        msg.add_attachment(("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:p\r\nSUMMARY:Practice\r\nDTSTART%s:20260105T180000\r\nDTEND%s:20260105T190000\r\n"
                            "RRULE:FREQ=WEEKLY\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n" % (tzid, tzid)).encode(), maintype="text", subtype="calendar")
        self.assertEqual(self.s.process_email_message(msg, SETUP), "added")

    def test_emailed_repeats(self):
        for tzid, want in ((";TZID=America/Chicago", "18:00"), (";TZID=Eastern Standard Time", "17:00"), ("", "18:00")):
            put(self.dir, "family_calendar.json", {})
            self.invite(tzid)
            got = self.s.family_events_in_range(date(2026, 7, 6), date(2026, 7, 7), "Family", "#000000")
            self.assertEqual([e["start"][11:16] for e in got], [want], tzid)
            # the copy phones subscribe to says the same
            back = self.s.events_in_range(self.s.parse_ics(self.s.family_ics()), date(2026, 7, 6), date(2026, 7, 7), "x", "#000000")
            self.assertEqual([e["start"][11:16] for e in back], [want], tzid)
            self.assertIn("BEGIN:VTIMEZONE", self.s.family_ics())

    def test_repeats_saved_by_older_versions(self):
        put(self.dir, "family_calendar.json", {"events": [{"id": "abc123", "title": "Practice", "allDay": False, "rrule": "FREQ=WEEKLY",
                                               "start": "2026-01-05T18:00:00-06:00", "end": "2026-01-05T19:00:00-06:00"}]})
        got = self.s.family_events_in_range(date(2026, 7, 6), date(2026, 7, 7), "Family", "#000000")
        self.assertEqual(got[0]["start"], "2026-07-06T18:00:00-05:00")

    def test_family_ics_clock_changes(self):
        lines = self.s._ics_timezone("America/Chicago", self.s.ZoneInfo("America/Chicago"), 2026, 2026)
        self.assertIn("DTSTART:20260308T020000", lines)
        self.assertIn("DTSTART:20261101T020000", lines)
        self.assertEqual(lines[-3:], ["TZOFFSETTO:-0600", "END:STANDARD", "END:VTIMEZONE"])

    def test_setup_saves_a_usable_zone(self):
        cfg, errors = self.s.save_setup(dict(SETUP, timezone="Central Standard Time"))
        self.assertEqual((errors, cfg["timezone"]), ([], "America/Chicago"))


class RepeatRules(Case):
    """Expected dates were checked against python-dateutil."""

    def rule(self, start, rule, frm, to):
        return [x[:10] for x in self.starts("DTSTART;VALUE=DATE:%s|RRULE:%s" % (start, rule), frm, to)]

    def test_rules(self):
        for start, rule, frm, to, want in [
            ("20260101", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=1", "2026-08-01", "2026-09-01", ["2026-08-03"]),
            ("20260101", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", "2026-05-01", "2026-06-01", ["2026-05-29"]),
            ("20260105", "FREQ=WEEKLY;BYMONTH=1,2", "2026-07-01", "2026-08-01", []),
            ("20260105", "FREQ=DAILY;BYDAY=MO,WE", "2026-07-06", "2026-07-11", ["2026-07-06", "2026-07-08"]),
            ("20260105", "FREQ=WEEKLY;INTERVAL=2;BYDAY=SU,MO;WKST=SU", "2026-01-05", "2026-02-02", ["2026-01-05", "2026-01-18", "2026-01-19", "2026-02-01"]),
            ("20260101", "FREQ=MONTHLY;BYDAY=2TU", "2026-07-01", "2026-08-01", ["2026-07-14"]),
            ("20260131", "FREQ=MONTHLY", "2026-02-01", "2026-04-01", ["2026-03-31"]),
            ("20260101", "FREQ=MONTHLY;BYMONTHDAY=-1", "2026-02-01", "2026-03-01", ["2026-02-28"]),
            ("20260101", "FREQ=MONTHLY;BYDAY=FR;BYMONTHDAY=13", "2026-01-01", "2027-01-01", ["2026-02-13", "2026-03-13", "2026-11-13"]),
            ("20251127", "FREQ=YEARLY;BYMONTH=11;BYDAY=4TH", "2026-01-01", "2027-01-01", ["2026-11-26"]),
            ("20260101", "FREQ=YEARLY;BYDAY=-1FR", "2026-06-01", "2027-01-01", ["2026-12-25"]),
            ("20260101", "FREQ=YEARLY;BYYEARDAY=100", "2026-01-01", "2027-01-01", ["2026-04-10"]),
            ("20240229", "FREQ=YEARLY", "2026-01-01", "2029-01-01", ["2028-02-29"]),
            ("20260101", "FREQ=DAILY;COUNT=3", "2026-01-01", "2026-02-01", ["2026-01-01", "2026-01-02", "2026-01-03"]),
            ("20260101", "FREQ=DAILY;UNTIL=20260102", "2026-01-01", "2026-02-01", ["2026-01-01", "2026-01-02"]),
            ("20260101", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30", "2026-01-01", "2028-01-01", []),  # never happens, and has to end
        ]:
            self.assertEqual(self.rule(start, rule, frm, to), want, rule)

    def test_one_bad_event_does_not_hide_the_rest(self):
        got = self.events(["SUMMARY:Good|DTSTART:20260706T150000Z|DTEND:20260706T160000Z", "SUMMARY:Mixed|DTSTART:20260706T150000Z|DTEND;VALUE=DATE:20260707",
                           "SUMMARY:Broken|DTSTART:20260706T150000Z|RRULE:FREQ=DAILY;INTERVAL=often"], "2026-07-01", "2026-08-01")
        self.assertEqual(sorted(e["title"] for e in got), ["Good", "Mixed"])


class SavedData(Case):
    def fill(self):
        for name, data in DATA.items():
            put(self.dir, name, data)

    def test_damaged_files_come_back_from_the_backup(self):
        self.fill()
        self.s.backup_now("nightly")
        for damage in ("", '{"events": [', "\0" * 40, "[]"):
            for name in ("config.json",) + tuple(DATA):
                put(self.dir, name, damage)
            self.assertEqual(self.s.load_config(), SETUP)
            self.assertEqual(self.s._load_family(), FAMILY)
            self.assertEqual(self.s.load_board()["note"]["text"], "Milk")
            self.assertEqual(self.s.load_overrides(), COLORS)
        self.assertEqual(len(self.s.health_list()), 4)
        self.assertTrue([f for f in os.listdir(self.dir) if f.startswith("family_calendar.damaged-")])
        # and adding something keeps what was there
        put(self.dir, "family_calendar.json", "")
        self.s.add_family_event("New", datetime(2026, 7, 7, 9).astimezone(), datetime(2026, 7, 7, 10).astimezone(), False)
        self.assertEqual([e["title"] for e in get(self.dir, "family_calendar.json")["events"]], ["Dentist", "New"])

    def test_damaged_without_a_backup(self):
        put(self.dir, "board.json", "{oops")
        self.assertEqual(self.s.load_board()["layout"], self.s.DEFAULT_BOARD["layout"])
        self.assertEqual([p["title"] for p in self.s.health_list()], ["Widgets file was damaged"])
        kept = [f for f in os.listdir(self.dir) if f.startswith("board.damaged-")]
        self.assertEqual(open(os.path.join(self.dir, kept[0])).read(), "{oops")

    def test_a_disk_that_cannot_be_read_right_now_is_not_an_empty_file(self):
        self.fill()
        with mock.patch.object(self.s, "_read_dict", side_effect=PermissionError("busy")):
            with self.assertRaises(OSError):
                self.s.add_family_event("New", datetime(2026, 7, 7), datetime(2026, 7, 8), True)
        self.assertEqual(get(self.dir, "family_calendar.json"), FAMILY)

    def test_missing_files_are_a_fresh_start(self):
        self.assertEqual(self.s._load_family()["events"], [])
        self.assertEqual(self.s.health_list(), [])

    def test_unzipping_over_the_folder_keeps_the_settings(self):
        blank = get(REPO, "config.json")
        self.assertFalse(blank.get("setup_complete"))
        self.s.write_config(SETUP)
        put(self.dir, "config.json", blank)
        self.assertEqual(self.s.check_settings_file(), SETUP)
        self.assertEqual(get(self.dir, "config.json"), SETUP)

    def test_unzipping_over_an_older_version(self):
        self.s.backup_now("nightly")  # older versions have only these
        put(self.dir, "config.json", get(REPO, "config.json"))
        self.assertEqual(self.s.check_settings_file(), SETUP)

    def test_a_new_tablet_still_gets_the_wizard(self):
        put(self.dir, "config.json", get(REPO, "config.json"))
        self.assertFalse(self.s.check_settings_file().get("setup_complete"))
        self.assertEqual(self.s.health_list(), [])

    def test_backups_keep_three_weeks(self):
        os.makedirs(self.s.BACKUP_DIR)
        for i in range(25):
            put(self.s.BACKUP_DIR, "backup-2026-11-%02d.zip" % (i + 1), "")
            put(self.s.BACKUP_DIR, "backup-2026-12-01-0000%02d-before-update.zip" % i, "")
            put(self.s.BACKUP_DIR, "code-1.4-202612010000%02d.zip" % i, "")
        self.s.backup_now()
        left = os.listdir(self.s.BACKUP_DIR)
        self.assertEqual(sorted(b for b in left if self.s.NIGHTLY_RE.fullmatch(b)), ["backup-2026-11-%02d.zip" % i for i in range(5, 26)])
        self.assertEqual(len([b for b in left if b.startswith("code-")]), 5)
        self.assertEqual(len(left), 21 + 10 + 5)


class Email(Case):
    def test_a_silent_mail_server_does_not_stop_the_checks(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            began = time.time()
            with self.assertRaises(OSError):
                self.s.imap_connect("127.0.0.1", server.getsockname()[1], timeout=1)
            self.assertLess(time.time() - began, 10)
        with mock.patch.object(self.s.imaplib, "IMAP4_SSL") as ssl:
            ssl.return_value.search.return_value = ("OK", [b""])
            self.s.check_imap({"email_inbox": {"enabled": True, "username": "a@example.com", "app_password": "x", "imap_host": "mail.example.com"}})
            self.assertEqual(ssl.call_args, mock.call("mail.example.com", 993, ssl_context=mock.ANY, timeout=30))

    def loops(self, n):
        """Runs the inbox worker's loop n times."""
        naps = mock.Mock(side_effect=[None] * (n - 1) + [KeyboardInterrupt])
        clock = mock.Mock(time=lambda: 1e6 * (naps.call_count + 1), sleep=naps)
        with mock.patch.object(self.s, "time", clock), self.assertRaises(KeyboardInterrupt):
            self.s.inbox_worker()

    def test_failed_checks_leave_the_history_alone(self):
        put(self.dir, "family_calendar.json", FAMILY)
        with mock.patch.object(self.s, "check_imap", side_effect=OSError("no internet")) as check:
            self.loops(45)
        self.assertEqual(check.call_count, 45)
        self.assertEqual(self.s._load_family()["inbox_log"], FAMILY["inbox_log"])
        self.assertEqual(self.s.health_list()[0]["title"], "Email forwarding can't connect")

    def test_one_bad_dropped_file(self):
        os.makedirs(self.s.DROP_DIR)
        put(self.s.DROP_DIR, "a.eml", "From: x\n\nbad")
        put(self.s.DROP_DIR, "b.txt", "Dentist\nJuly 6 2099 at 3pm")
        real = self.s.process_email_message
        with mock.patch.object(self.s, "process_email_message", side_effect=[ValueError("bad"), real]) as proc, mock.patch.object(self.s, "check_imap") as check:
            proc.side_effect = lambda msg, *a, **k: real(msg, *a, **k) if msg["Subject"] == "Dentist" else int("bad")
            self.loops(3)
        self.assertEqual(check.call_count, 3)
        self.assertEqual(len(os.listdir(os.path.join(self.s.DROP_DIR, "failed"))), 1)
        self.assertEqual(len(os.listdir(os.path.join(self.s.DROP_DIR, "done"))), 1)
        self.assertEqual([e["title"] for e in self.s._load_family()["events"]], ["Dentist"])


class Bridge:
    """Stands in for a Hue Bridge: keeps the lights' state and what it was told."""

    def __init__(self, case, lights, sensors=None):
        self.lights, self.sensors, self.sent, bridge = lights, sensors or {}, [], self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, data):
                body = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.answer({"lights": bridge.lights, "sensors": bridge.sensors}.get(self.path.split("/")[3], {}))

            def do_PUT(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                path = self.path.split("/", 3)[3]
                bridge.sent.append((path, body))
                for lid, light in bridge.lights.items():
                    if path in ("groups/0/action", "lights/%s/state" % lid):
                        mode = [m for m, k in (("xy", "xy"), ("ct", "ct"), ("hs", "hue")) if k in body]
                        light["state"].update(body, **({"colormode": mode[0]} if mode else {}))
                self.answer([{"success": {}}])

        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        case.addCleanup(web.server_close)
        case.addCleanup(web.shutdown)
        put(case.dir, "config.json", dict(SETUP, hue={"bridge_ip": "127.0.0.1:%d" % web.server_address[1], "username": "test"}))


class Lights(Case):
    def test_undo_after_all_off(self):
        def light(**state):
            return {"name": "Lamp", "state": dict({"reachable": True}, **state)}
        bridge = Bridge(self, {
            "1": light(on=True, bri=201, colormode="xy", xy=[0.5, 0.4], ct=300, hue=10, sat=20),
            "2": light(on=True, bri=77, colormode="ct", xy=[0.4, 0.4], ct=366),
            "3": light(on=True, bri=5, colormode="hs", xy=[0.3, 0.3], hue=40000, sat=200),
            "4": light(on=True, bri=120),  # only dims
            "5": light(on=True),  # a plug
            "6": light(on=False, bri=90, colormode="ct", ct=250),
            "7": dict(name="Off at the wall", state={"on": True, "reachable": False, "bri": 50}),
        })
        before = json.loads(json.dumps(bridge.lights))
        self.assertEqual(self.s.hue_all(False), {"ok": True, "error": "", "undo": True})
        self.assertFalse([i for i, l in bridge.lights.items() if l["state"]["on"]])
        for l in bridge.lights.values():  # something else changes them meanwhile
            l["state"].update(bri=1, xy=[0.1, 0.1], ct=153, colormode="ct")
        del bridge.sent[:]
        self.assertEqual(self.s.hue_undo_off(), {"ok": True, "error": ""})
        self.assertEqual(sorted(p for p, _ in bridge.sent), ["lights/%d/state" % i for i in range(1, 6)])
        for i, keys in (("1", ("bri", "colormode", "xy")), ("2", ("bri", "colormode", "ct")), ("3", ("bri", "colormode", "hue", "sat")), ("4", ("bri",)), ("5", ())):
            for k in ("on",) + keys:
                self.assertEqual(bridge.lights[i]["state"][k], before[i]["state"][k], (i, k))
        self.assertFalse(bridge.lights["6"]["state"]["on"])
        del bridge.sent[:]
        self.s.hue_undo_off()  # only once
        self.assertEqual(bridge.sent, [])
        self.assertFalse(self.s.hue_all(True)["undo"])


    def test_low_batteries(self):
        def sensor(battery, kind="ZLLPresence", device="00:17:88:01", name="Garage sensor"):
            return {"type": kind, "name": name, "uniqueid": device + "-02-0406", "config": {"on": True, "reachable": True, "battery": battery}, "state": {}}
        s = self.s
        bridge = Bridge(self, {}, {"1": sensor(12), "2": sensor(80, device="00:17:88:02", name="Hall sensor"), "3": sensor(15, "ZLLSwitch", "00:17:88:03", "Dial"),
                                   "4": sensor(15, "ZLLRelativeRotary", "00:17:88:03", "Dial"), "5": sensor(None, "ZGPSwitch", "00:17:88:04", "Tap"),
                                   "6": dict(sensor(12), type="ZLLTemperature")})

        def titles():
            s.check_bridge()
            return sorted(p["title"] for p in s.health_list())
        self.assertEqual(titles(), ["Dial battery is low (15%)", "Garage sensor battery is low (12%)"])
        self.assertEqual({p["hint"] for p in s.health_list()}, {"Replace its battery soon."})
        report = s.make_bug_report(SETUP, {"text": "Hi"})
        self.assertIn("A%20sensor%20battery%20is%20low", report["url"].replace("+", "%20"))
        self.assertNotIn("Garage", report["url"])
        with s._health_lock:
            for p in s._health.values():
                p["since"] = "2026-01-01T00:00:00-06:00"
        bridge.sensors["1"]["config"]["battery"] = 11
        self.assertIn("Garage sensor battery is low (11%)", titles())
        self.assertEqual({p["since"] for p in s.health_list()}, {"2026-01-01T00:00:00-06:00"})  # still the same problem
        bridge.sensors["1"]["config"]["battery"] = 16
        self.assertEqual(titles(), ["Dial battery is low (15%)"])
        put(self.dir, "config.json", dict(SETUP, hue={}))
        self.assertEqual(titles(), [])


class Updates(Case):
    def test_retired_zip_in_downloads(self):
        def zipped(v):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                z.writestr("Family Dashboard/server.py", 'APP_VERSION = "%s"\n' % v)
            return b.getvalue()
        home = os.path.join(self.dir, "home")
        os.makedirs(os.path.join(home, "Downloads"))
        for v in ("1.5", "1.4", "1.4.1"):
            with open(os.path.join(home, "Downloads", "Family-Dashboard-%s.zip" % v), "wb") as f:
                f.write(zipped(v))
        with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            self.assertEqual([os.path.basename(p) for p in self.s._download_candidates()], ["Family-Dashboard-1.4.1.zip", "Family-Dashboard-1.4.zip"])

    def test_a_failing_overnight_update_stops_after_three_tries(self):
        cfg = dict(SETUP, auto_update=True)
        with mock.patch.object(self.s, "check_update", return_value={"available": "9.9.9"}), \
                mock.patch.object(self.s, "apply_update", side_effect=ValueError("bad download")) as install:
            for night in (20, 21):
                for minute in range(0, 120, 10):
                    self.s.daily_update_check(cfg, datetime(2026, 12, night, 3) + timedelta(minutes=minute))
            self.assertEqual(install.call_count, 6)
            put(self.dir, "update_state.json", {"failed": {"version": "9.9.9", "from": VERSION, "time": time.time()}})
            self.s.daily_update_check(cfg, datetime(2026, 12, 22, 3))
            self.assertEqual(install.call_count, 6)

    def test_last_checked(self):
        s = self.s
        s._download_candidates = lambda: []
        self.assertEqual(s.last_checked(), "")
        release = {"version": VERSION, "url": "x"}

        def github(url, **how):
            if isinstance(release, Exception):
                raise release
            return json.dumps(release).encode()
        with mock.patch.object(s, "http_get", github), mock.patch.object(s, "datetime", wraps=datetime) as clock:
            clock.now.side_effect = lambda *a: datetime.now().replace(hour=21, minute=41)
            for release, found in ((release, "you're up to date"), (dict(release, version="9.9.9"), "9.9.9 is ready"), (OSError("no internet"), "couldn't reach GitHub"),
                                   ({}, "no release has been published yet"), (dict(release, version="1.0"), "Live 1.0 is ready")):
                self.assertEqual(s.check_update({})["checked"], "Checked 9:41 PM, " + found)
                self.assertEqual(s.last_checked(), "Checked 9:41 PM, " + found)
            release = {"version": VERSION, "url": "x"}
            s.daily_update_check({}, datetime.now().replace(hour=12))  # the daily check keeps it too
        self.assertIn("you're up to date", s.last_checked())
        s._update_state["last"] = (datetime(2026, 1, 5, 0, 7), "couldn't reach GitHub")
        self.assertEqual(s.last_checked(), "Checked Jan 5, 12:07 AM, couldn't reach GitHub")

    def test_power_cut_while_copying_files(self):
        os.makedirs(self.s.BACKUP_DIR)
        with zipfile.ZipFile(os.path.join(self.s.BACKUP_DIR, "code-x.zip"), "w") as z:
            z.write(os.path.join(REPO, "server.py"), "server.py")
            z.writestr("index.html", "old page")
        put(self.dir, "index.html", "new page")
        put(self.dir, "update_state.json", {"pending": {"version": "9.9.9", "from": VERSION, "code": "code-x.zip", "data": "", "starts": 0}})
        self.assertFalse(self.s.settle_update())
        self.assertEqual(open(os.path.join(self.dir, "index.html")).read(), "old page")
        self.assertEqual(get(self.dir, "update_state.json"), {})

    def test_a_version_that_lasts_a_minute_is_kept(self):
        put(self.dir, "update_state.json", {"pending": {"version": VERSION, "from": "1.4", "code": "", "data": "", "starts": 1}})
        with mock.patch.object(self.s.threading, "Timer") as timer:
            self.assertFalse(self.s.settle_update())
        self.assertEqual(get(self.dir, "update_state.json")["pending"]["starts"], 2)
        wait, done = timer.call_args[0]
        self.assertEqual(wait, 60)
        done()
        self.assertEqual(get(self.dir, "update_state.json"), {})

    def test_a_missing_backup_never_stops_the_start(self):
        put(self.dir, "update_state.json", {"pending": {"version": VERSION, "from": "1.4", "code": "gone.zip", "data": "gone.zip", "starts": 3}})
        self.assertFalse(self.s.settle_update())
        self.assertEqual(get(self.dir, "update_state.json"), {})


def build(folder, version, branch="dev", change=lambda code: code, without=(), extra={}):
    """Makes a release of the repo in folder with make_release.py, with extra files when given. Returns the folder with manifest.json."""
    shutil.copytree(REPO, folder, ignore=shutil.ignore_patterns(".git", "builds", "backups", "cache", "__pycache__", "node_modules"))
    path = os.path.join(folder, "server.py")
    with open(path, encoding="utf-8") as f:
        code = f.read().replace('APP_VERSION = "%s"' % VERSION, 'APP_VERSION = "%s"' % version, 1)
    put(folder, "server.py", change(code))
    with open(os.path.join(folder, "CHANGELOG.md"), encoding="utf-8") as f:
        log = f.read()
    if version != VERSION:
        put(folder, "CHANGELOG.md", log.replace("\n## ", "\n## %s (test)\n- Test build.\n\n## " % version, 1))
    for f in without:
        os.remove(os.path.join(folder, *f.split("/")))
    for f, text in extra.items():
        os.makedirs(os.path.dirname(os.path.join(folder, f)), exist_ok=True)
        put(folder, f, text)
        with open(os.path.join(folder, "make_release.py"), encoding="utf-8") as m:
            script = m.read()
        put(folder, "make_release.py", script.replace("FILES = [", "FILES = [%r, " % f, 1))
    subprocess.run([sys.executable, "make_release.py", ".", branch], cwd=folder, check=True, stdout=subprocess.DEVNULL)
    return folder


class Release(Case):
    def test_channel_and_contents(self):
        for branch in ("dev", "live"):
            folder = build(os.path.join(self.dir, branch), VERSION, branch)
            man = get(folder, "manifest.json")
            path = os.path.join(folder, "builds", man["url"].split("/")[-1])
            self.assertEqual(man["sha256"], hashlib.sha256(open(path, "rb").read()).hexdigest())
            with zipfile.ZipFile(path) as z:
                self.assertIn('\nBUILD_CHANNEL = "%s"' % branch, z.read("Family Dashboard/server.py").decode("utf-8"))
                self.assertFalse(json.loads(z.read("Family Dashboard/config.json").decode("utf-8")).get("setup_complete"))
                listed = json.loads(z.read("Family Dashboard/files.json").decode("utf-8"))
                self.assertEqual(sorted("Family Dashboard/" + f for f in listed + ["config.json"]), sorted(z.namelist()))
                self.assertEqual(listed, man["files"])
                self.assertEqual(sorted(self.s.build_files(z)), sorted(listed))  # and an update takes all of them
        for branch in ("dev", "live"):  # the repo itself can be either
            self.s.BUILD_CHANNEL = branch
            self.assertEqual(self.s.is_dev_build(), branch == "dev")

    def test_only_listed_files_go_in_the_zip(self):
        repo = build(os.path.join(self.dir, "repo"), VERSION)
        private = ["family_calendar.json", "board.json", "notes.txt", "js/old.js.bak", "backups/data.zip", "photos/a.jpg", ".env"]
        for f in private:
            os.makedirs(os.path.dirname(os.path.join(repo, *f.split("/"))), exist_ok=True)
            put(repo, f, "private")
        out = subprocess.run([sys.executable, "make_release.py", ".", "dev"], cwd=repo, check=True, capture_output=True, text=True).stdout
        with zipfile.ZipFile(os.path.join(repo, "builds", "Family-Dashboard-%s.zip" % VERSION)) as z:
            names = [n.split("/", 1)[1] for n in z.namelist()]
        self.assertEqual([n for n in names if not re.fullmatch(r"(js|css)/[a-z0-9-]+\.(js|css)", n)],
                         ["files.json", "server.py", "index.html", "setup.html", "config.json", "README.txt", "install-android.sh", "install-pi.sh", "Start Dashboard.bat"])
        self.assertEqual(sorted(n for n in names if n.startswith("js/")), sorted("js/" + f for f in os.listdir(os.path.join(REPO, "js"))))
        self.assertIn("photos", out)  # says what it left out
        self.assertNotIn("manifest.json", out)

    def test_an_update_only_writes_program_files(self):
        def zipped(listed, *names):
            path = os.path.join(self.dir, "b.zip")
            with zipfile.ZipFile(path, "w") as z:
                for n in ("server.py", "js/app.js", "config.json", "family_calendar.json", "lib/test.py", "lib/deep/er.py", "backups/b.zip", "extra.py") + names:
                    z.writestr("Family Dashboard/" + n, n)
                if listed is not None:
                    z.writestr("Family Dashboard/files.json", listed if isinstance(listed, str) else json.dumps(listed))
            return zipfile.ZipFile(path)

        def takes(listed, *names):
            with zipped(listed, *names) as z:
                return sorted(self.s.build_files(z))
        self.assertEqual(takes(["server.py", "lib/test.py", "lib/deep/er.py"]), ["lib/deep/er.py", "lib/test.py", "server.py"])
        self.assertEqual(takes(None), ["js/app.js", "server.py"])  # an older build without a list
        kept = ["config.json", "Config.JSON", "config.backup.json", "family_calendar.json", "overrides.json", "board.json", "inbox_log.json", "whatsnew.json",
                "update_state.json", "bug_reports.json", "backups/b.zip", "cache/x.ics", "inbox_drop/a.eml", "config.damaged-20260101-000000.json"]
        self.assertEqual(takes(["server.py"] + kept), ["server.py"])
        for bad in ("/etc/passwd", "../x.py", "lib/../../x.py", "lib/..", "C:/x.py", "C:x.py", "lib\\x.py", ".bashrc", "lib/.x", "config.json.", "config.json ", "lib/", "lib//x.py", "", 5, None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                takes(["server.py", bad], str(bad))
        for bad in ('{"server.py": 1}', "[", '"server.py"', ["server.py", "not/there.py"]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                takes(bad)

    def test_new_folders_are_in_the_copy_of_the_old_version(self):
        for f in ("lib/test.py", "js/app.js", "lib/not_ours.py"):
            os.makedirs(os.path.dirname(os.path.join(self.dir, f)), exist_ok=True)
            put(self.dir, f, "x")
        self.assertEqual(self.s._code_paths(), ["server.py", "js/app.js"])
        put(self.dir, "files.json", ["server.py", "files.json", "lib/test.py", "lib/gone.py", "config.json"])
        self.assertEqual(self.s._code_paths(), ["server.py", "js/app.js", "files.json", "lib/test.py"])

    def test_a_familys_own_settings_are_never_released(self):
        repo = build(os.path.join(self.dir, "repo"), VERSION)
        put(repo, "config.json", json.dumps(SETUP))
        done = subprocess.run([sys.executable, "make_release.py", ".", "dev"], cwd=repo, capture_output=True, text=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("config.json", done.stderr)


class Export(Case):
    def setUp(self):
        super().setUp()
        for name, data in DATA.items():
            put(self.dir, name, data)
        self.downloads = os.path.join(self.dir, "Downloads")
        os.mkdir(self.downloads)
        self.s.downloads_folders = lambda: [self.downloads, self.downloads + os.sep]  # one folder by two names, like on Android
        self.s.try_out = mock.Mock()

    def state(self):
        return {n: get(self.dir, n) for n in self.s.EXPORT_FILES}, os.listdir(self.s.BACKUP_DIR) if os.path.isdir(self.s.BACKUP_DIR) else []

    def test_everything_goes_along(self):
        s, name = self.s, self.s.export_to_downloads()
        self.assertEqual(os.listdir(self.downloads), [name])
        self.assertEqual([x["name"] for x in s.list_exports()], [name])
        data = get(self.downloads, name)
        self.assertEqual(data["files"], dict(DATA, **{"config.json": SETUP}))
        # a device of its own, already set up differently
        put(self.dir, "config.json", {"setup_complete": True, "port": 9000, "host": "0.0.0.0", "people": [], "language": "en", "auto_update": True})
        put(self.dir, "board.json", {"layout": ["clock"]})
        os.remove(os.path.join(self.dir, "overrides.json"))
        self.assertEqual(s.import_settings(data), {"ok": True})
        want = {k: v for k, v in SETUP.items() if k != "open_browser"}
        self.assertEqual(get(self.dir, "config.json"), dict(want, port=9000, host="0.0.0.0"))
        self.assertEqual(get(self.dir, "config.backup.json"), get(self.dir, "config.json"))
        for n, d in DATA.items():
            self.assertEqual(get(self.dir, n), d)
        backup = [b for b in os.listdir(s.BACKUP_DIR) if "before-import" in b]
        with zipfile.ZipFile(os.path.join(s.BACKUP_DIR, backup[0])) as z:
            self.assertEqual(json.loads(z.read("board.json").decode()), {"layout": ["clock"]})
        self.assertTrue(s.schedule_restart.called)

    def test_never_opens_the_dashboard_to_the_network(self):
        data = self.s.export_settings()
        data["files"]["config.json"].update(host="0.0.0.0", port=1, allow_remote_setup=True, allowed_hosts=["example.com"])
        self.s.import_settings(data)
        self.assertEqual(get(self.dir, "config.json"), SETUP)

    def test_a_wrong_or_damaged_file_changes_nothing(self):
        s, before = self.s, self.state()
        good = json.dumps(s.export_settings())

        def changed(change):
            data = json.loads(good)
            change(data["files"])
            return data
        for bad in (None, [], "x", {}, {"app": "Something else", "files": {}}, dict(json.loads(good), files=[]), SETUP):
            with self.assertRaisesRegex(ValueError, "isn't a settings file", msg=repr(bad)[:60]):
                s.import_settings(bad)
        with self.assertRaisesRegex(ValueError, "newer version"):
            s.import_settings(dict(json.loads(good), format=2))
        for change in (lambda f: f.pop("board.json"), lambda f: f.update({"overrides.json": []}), lambda f: f["config.json"].update(people="Alex"),
                       lambda f: f["config.json"].update(calendars=["x"]), lambda f: f["config.json"].update(timezone=5), lambda f: f["config.json"].update(setup_complete=False),
                       lambda f: f["family_calendar.json"]["events"].append({"id": "x"}), lambda f: f["overrides.json"].update({"card|clock": "red"}),
                       lambda f: f["board.json"].update(layout={"0": "clock"})):
            with self.assertRaisesRegex(ValueError, "damaged"):
                s.import_settings(changed(change))
        s.try_out.side_effect = ValueError("The update didn't work in a test run")
        with self.assertRaisesRegex(ValueError, "couldn't start with those settings"):
            s.import_settings(json.loads(good))
        self.assertEqual(self.state(), before)
        self.assertFalse(s.schedule_restart.called)

    def test_no_downloads_folder(self):
        self.s.downloads_folders = lambda: []
        self.assertIsNone(self.s.export_to_downloads())
        self.assertEqual(self.s.list_exports(), [])


class Log(Case):
    def test_passwords_and_private_links_never_show(self):
        s, link = self.s, "https://calendar.google.com/calendar/ical/alex%40example.com/private-0123456789abcdef0123/basic.ics"
        cfg = dict(SETUP, hue={"username": "HueUserName1234567890"}, calendars=[{"name": "Alex", "ics": link}],
                   email_inbox={"username": "dashboard@example.com", "app_password": "abcd efgh ijkl mnop", "anthropic_api_key": "sk-ant-0123456789"})
        for line, want in (
            ("Sign-in as abcd efgh ijkl mnop failed", "Sign-in as [hidden] failed"),
            ("Sign-in as abcdefghijklmnop failed", "Sign-in as [hidden] failed"),
            ("key sk-ant-0123456789, again sk-ant-0123456789", "key [hidden], again [hidden]"),
            ("Couldn't open %s: timed out" % link, "Couldn't open https://calendar.google.com timed out"),
            ("Couldn't open %s" % link.replace("https", "webcal"), "Couldn't open webcal://calendar.google.com"),
            ("404 for /calendar/ical/x/private-0123456789abcdef0123/basic.ics", "404 for /calendar/ical/x/[hidden]/basic.ics"),
            ("GET http://192.168.1.20/api/HueUserName1234567890/lights", "GET http://192.168.1.20"),
            ("PUT /api/HueUserName1234567890/lights/1", "PUT /api/[hidden]/lights/1"),
            ("https://alex:secret@example.com/feed and http://localhost:8765", "https://example.com and http://localhost:8765"),
            ("Flights: using adsb.lol", "Flights: using adsb.lol"),
        ):
            self.assertEqual(s.without_secrets(line, cfg), want)
            self.assertNotRegex(s._scrub(line, cfg), "(?i)mnop|sk-ant|0123456789|calendar.google|secret")
        for empty in ({}, {"email_inbox": None, "hue": None}, {"email_inbox": {"app_password": ""}, "calendars": [{"source": "dashboard"}]}):
            self.assertEqual(s.without_secrets("Nightly backup saved", empty), "Nightly backup saved")

    def test_only_on_this_device(self):
        h = object.__new__(self.s.Handler)
        h.send_json = mock.Mock()
        h.headers = {"Host": "localhost:8765"}
        for address, stopped in (("192.168.1.50", True), ("127.0.0.1", False)):
            h.client_address = (address, 5000)
            for path in ("/api/log", "/api/backups", "/api/backups/export", "/api/backups/import"):
                self.assertEqual(h.blocked(path, SETUP), stopped, (address, path))

    def test_keeps_the_last_200_lines(self):
        with mock.patch("builtins.print"):
            for n in range(250):
                self.s._log("Line %d" % n)
        self.assertEqual((len(self.s.LOG_LINES), self.s.LOG_LINES[0][20:], self.s.LOG_LINES[-1][20:]), (200, "Line 50", "Line 249"))


class WhatsNew(Case):
    def test_once_after_each_update(self):
        s, path = self.s, os.path.join(self.dir, "whatsnew.json")
        self.assertTrue(s.whats_new())  # unzipped or installed by hand: nothing saved yet
        for old in ('{"version": "%s", "notes": "- New."}' % VERSION, '[]', '{"seen": "1.0"}', '{"se'):  # the first is what 1.4.1 writes
            put(self.dir, "whatsnew.json", old)
            self.assertTrue(s.whats_new(), old)
        s.whats_new_seen()
        self.assertFalse(s.whats_new())
        s.APP_VERSION = "9.9.9"
        self.assertTrue(s.whats_new())
        self.assertTrue(os.path.exists(path))

    def test_install_time(self):
        s = self.s
        s.whats_new_seen()
        with mock.patch.object(s, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 20, 3, 5)
            first = s.installed_at()
            self.assertEqual(first, "2026-12-20T03:05-06:00")
            clock.now.return_value = datetime(2026, 12, 22, 9, 0)
            self.assertEqual(s.installed_at(), first)  # a restart isn't an install
            self.assertFalse(s.whats_new())
            s.APP_VERSION = "9.9.9"
            self.assertEqual(s.installed_at(), "2026-12-22T09:00-06:00")
        s.whats_new_seen()
        self.assertEqual(s.installed_at(), "2026-12-22T09:00-06:00")
        self.assertFalse(s.whats_new())


def without_ids(cfg):
    """The settings without the ids 1.4.3 gives everyone and everything."""
    return dict(cfg, **{kind: [{k: v for k, v in x.items() if k != "id"} for x in cfg[kind]] for kind in ("people", "calendars", "filters") if kind in cfg})


class Running(unittest.TestCase):
    """A real dashboard, started and restarted the way the tablet does it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fd-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.app, self.port, self.stop, self.proc = os.path.join(self.tmp, "app"), free_port(), False, None

    def serve(self, folder):
        """Stands in for GitHub: serves a release folder's manifest and zip."""
        man = get(folder, "manifest.json")
        handler = functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=folder)
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        base = "http://127.0.0.1:%d/" % web.server_address[1]
        man["url"] = base + "builds/" + man["url"].split("/")[-1]
        put(folder, "manifest.json", man)
        return base + "manifest.json"

    def install(self, source, link):
        if source.endswith(".zip"):
            with zipfile.ZipFile(source) as z:
                z.extractall(self.tmp)
            os.rename(os.path.join(self.tmp, "Family Dashboard"), self.app)
        else:
            shutil.copytree(source, self.app)
        self.cfg = dict(SETUP, port=self.port, update_url=link)
        put(self.app, "config.json", self.cfg)
        for name, data in DATA.items():
            put(self.app, name, data)

    def run_app(self):
        def keep_running():
            with open(os.path.join(self.tmp, "log"), "w") as log:
                while not self.stop:
                    self.proc = subprocess.Popen([sys.executable, "server.py", "--no-browser"], cwd=self.app, stdout=log, stderr=log,
                                                 env=dict(os.environ, HOME=self.tmp, USERPROFILE=self.tmp))  # its own Downloads folder
                    self.proc.wait()
                    time.sleep(0.2)
        t = threading.Thread(target=keep_running)
        t.start()

        def end():
            self.stop = True
            self.proc.kill()
            t.join()
        self.end = end
        self.addCleanup(end)
        self.wait_for(None)

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=90)
        try:
            c.request(method, path, json.dumps(body) if body is not None else None, headers or {})
            r = c.getresponse()
            data = r.read()
            return r.status, json.loads(data) if "json" in (r.getheader("Content-Type") or "") else data
        finally:
            c.close()

    def wait_for(self, version, seconds=40):
        until = time.time() + seconds
        while time.time() < until:
            try:
                got = self.call("GET", "/api/config")[1]["version"]
                if version in (None, got):
                    return got
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(0.2)
        self.fail("version %s didn't show up:\n%s" % (version, open(os.path.join(self.tmp, "log")).read()[-2000:]))

    def check_kept(self):
        cfg = get(self.app, "config.json")
        self.assertRegex(cfg.pop("feed_key"), r"^[\w-]{20,}$")  # made at the first start, for the phones' link
        self.assertEqual(without_ids(cfg), self.cfg)
        self.assertEqual(len({x["id"] for kind in ("people", "calendars", "filters") for x in cfg[kind]}), 5)
        for name, data in DATA.items():
            self.assertEqual(get(self.app, name), data, name)
        self.assertEqual([p["name"] for p in self.call("GET", "/api/people")[1]["people"]], ["Alex", "Sam"])
        self.assertEqual(self.call("GET", "/api/board")[1]["board"]["note"]["text"], "Milk")
        self.assertEqual([e["title"] for e in self.call("GET", "/api/events?start=2026-07-06&end=2026-07-07")[1]["events"]], ["Dentist"])

    def update_from(self, old):
        zipped = os.path.join(REPO, "builds", "Family-Dashboard-%s.zip" % old)
        if not os.path.exists(zipped):
            self.skipTest("no %s zip here" % old)
        self.install(zipped, self.serve(build(os.path.join(self.tmp, "new"), VERSION)))
        self.run_app()
        self.assertEqual(self.wait_for(old), old)
        self.assertEqual(self.call("POST", "/api/update", {}), (200, {"ok": True, "version": VERSION}))
        self.wait_for(VERSION)
        self.check_kept()
        self.assertIn(VERSION.encode(), self.call("GET", "/js/notes.js")[1])  # for the What's new popup
        for page in ("/", "/setup.html", "/js/notes.js", "/js/demo.js", "/js/qrcode.js"):
            self.assertEqual(self.call("GET", page)[0], 200)
        self.assertTrue(self.call("GET", "/api/config")[1]["whats_new"])
        self.assertEqual(self.call("POST", "/api/whatsnew/seen", {})[0], 200)
        self.assertFalse(self.call("GET", "/api/config")[1]["whats_new"])

    def test_nothing_is_new_on_a_new_tablet(self):
        self.install(REPO, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9")))
        blank = get(REPO, "config.json")
        blank["port"] = self.cfg["port"]
        put(self.app, "config.json", json.dumps(blank))
        for f in DATA:
            os.remove(os.path.join(self.app, f))
        self.run_app()
        self.assertFalse(self.call("GET", "/api/config")[1]["whats_new"])
        put(self.app, "config.json", json.dumps(self.cfg))  # set up, then the first update
        self.assertFalse(self.call("GET", "/api/config")[1]["whats_new"])

    def test_update_from_live(self):
        self.update_from("1.4")

    def test_update_from_dev(self):
        self.update_from("1.4.1")

    def test_update_to_the_next_version(self):
        self.install(REPO, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9")))
        self.run_app()
        self.assertEqual(self.call("POST", "/api/update", {}), (200, {"ok": True, "version": "9.9.9"}))
        self.wait_for("9.9.9")
        self.check_kept()
        self.assertEqual(get(self.app, "update_state.json")["pending"]["starts"], 1)
        self.assertTrue([b for b in os.listdir(os.path.join(self.app, "backups")) if b.endswith("-before-update.zip")])
        self.assertFalse([d for d in os.listdir(os.path.join(self.app, "cache")) if d.startswith("try-")])

    def test_an_update_can_bring_new_folders(self):
        new = build(os.path.join(self.tmp, "new"), "9.9.9", extra={"lib/__init__.py": "", "lib/test.py": "NAME = 'from lib'\n"},
                    change=lambda code: code.replace("\ndef main():\n", "\ndef main():\n    from lib.test import NAME\n    _log(NAME)\n"))
        self.install(REPO, self.serve(new))
        self.run_app()
        self.assertEqual(self.call("POST", "/api/update", {}), (200, {"ok": True, "version": "9.9.9"}))
        self.wait_for("9.9.9")
        self.check_kept()
        with open(os.path.join(self.app, "lib", "test.py")) as f:
            self.assertEqual(f.read(), "NAME = 'from lib'\n")
        self.assertIn("lib/test.py", get(self.app, "files.json"))

    def test_log(self):
        self.install(REPO, "")
        self.run_app()
        status, answer = self.call("GET", "/api/log")
        self.assertEqual(status, 200)
        self.assertIn("Version %s started" % VERSION, [line[20:] for line in answer["lines"]])  # the first nightly backup can log its line after it
        self.call("POST", "/api/backups", {})
        self.call("POST", "/api/backups/import", {"data": {"app": "Family Dashboard", "format": 1, "files": {}}})
        self.assertIn("Import refused", "\n".join(self.call("GET", "/api/log")[1]["lines"]))

    def test_moving_to_another_device(self):
        os.mkdir(os.path.join(self.tmp, "Downloads"))
        self.install(REPO, "")
        self.run_app()
        status, answer = self.call("POST", "/api/backups/export", {})
        self.assertEqual(status, 200)
        name = answer["saved"]
        self.assertEqual(self.call("GET", "/api/backups/export")[1]["files"], get(os.path.join(self.tmp, "Downloads"), name)["files"])
        self.end()
        # a fresh install, with the file brought over
        old, self.app, self.stop = self.cfg, os.path.join(self.tmp, "fresh"), False
        shutil.copytree(REPO, self.app)
        blank = dict(get(REPO, "config.json"), port=self.port)
        put(self.app, "config.json", blank)
        self.run_app()
        self.assertFalse(self.call("GET", "/api/config")[1]["setup_complete"])
        self.assertEqual([x["name"] for x in self.call("GET", "/api/backups")[1]["exports"]], [name])
        self.assertEqual(self.call("POST", "/api/backups/import", {"name": "../fresh/config.json"})[0], 400)
        broken = dict(get(os.path.join(self.tmp, "Downloads"), name))
        broken["files"] = dict(broken["files"], **{"config.json": dict(old, idle_minutes="soon")})  # looks right, but the dashboard can't use it
        status, answer = self.call("POST", "/api/backups/import", {"data": broken})
        self.assertEqual((status, answer["error"][:33]), (400, "The dashboard couldn't start with"))
        self.assertFalse(self.call("GET", "/api/config")[1]["setup_complete"])
        self.assertEqual(self.call("POST", "/api/backups/import", {"name": name}), (200, {"ok": True}))
        time.sleep(1.5)
        self.wait_for(None)
        self.cfg = dict({k: v for k, v in old.items() if k != "open_browser"}, port=self.port, host=blank["host"], open_browser=blank["open_browser"])
        self.check_kept()
        got = self.call("GET", "/api/config")[1]
        self.assertTrue(got["setup_complete"])
        self.assertFalse(got["whats_new"])
        self.assertEqual([c["name"] for c in got["calendars"]], ["Our Family", "Alex Work"])

    def refuses(self, **how):
        self.install(REPO, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9", **how)))
        self.run_app()
        status, answer = self.call("POST", "/api/update", {})
        self.assertEqual(status, 400)
        self.assertIn("test run", answer["error"])
        self.assertEqual(self.wait_for(None), VERSION)
        self.check_kept()
        self.assertFalse(os.path.exists(os.path.join(self.app, "update_state.json")))

    def test_a_version_that_crashes_is_not_installed(self):
        self.refuses(change=lambda code: code.replace("\ndef main():\n", "\ndef main():\n    int('broken')\n"))

    def test_a_version_missing_a_script_is_not_installed(self):
        self.refuses(without=["js/widgets.js"])

    def test_nor_one_missing_a_script_that_loads_later(self):
        self.refuses(without=["js/qrcode.js"])

    def test_a_version_that_keeps_stopping_is_taken_back_out(self):
        # passes its test run, then stops a second after every real start, after changing the settings
        bad = '''
def main():
    if "try-" not in HERE:
        cfg = load_config()
        cfg["people"] = []
        write_config(cfg)
        threading.Timer(1, lambda: os._exit(1)).start()
'''
        self.install(REPO, self.serve(build(os.path.join(self.tmp, "new"), "9.9.9", change=lambda code: code.replace("\ndef main():\n", bad))))
        self.run_app()
        self.assertEqual(self.call("POST", "/api/update", {})[0], 200)
        self.wait_for("9.9.9")
        self.wait_for(VERSION)
        self.check_kept()
        self.assertEqual(get(self.app, "update_state.json")["failed"]["version"], "9.9.9")
        self.assertIn("Version 9.9.9 didn't start, so version %s was put back" % VERSION,
                      [p["title"] for p in self.call("GET", "/api/health")[1]["problems"]])

    def test_other_websites(self):
        self.install(REPO, "")
        self.run_app()
        note = {"note": {"text": "changed"}}
        home = "localhost:%d" % self.port
        for headers in ({"Origin": "https://example.com"}, {"Origin": "null"}, {"Origin": "http://localhost:1"}, {"Sec-Fetch-Site": "cross-site"},
                        {"Host": "example.com"}, {"Host": "example.com", "Origin": "http://example.com"}):
            self.assertEqual(self.call("POST", "/api/board", note, dict({"Host": home}, **headers))[0], 403, headers)
            self.assertEqual(self.call("DELETE", "/api/family/abc123", None, dict({"Host": home}, **headers))[0], 403, headers)
        for path in ("/", "/api/setup", "/api/config", "/family.ics"):
            self.assertEqual(self.call("GET", path, None, {"Host": "example.com:%d" % self.port})[0], 403)
        self.check_kept()
        elsewhere = ("192.168.1.20:8765", "kitchen-pi", "kitchen-pi.local:8765")  # not how this device is opened
        for host in elsewhere:
            self.assertEqual(self.call("GET", "/api/config", None, {"Host": host})[0], 403, host)
        put(self.app, "config.json", dict(self.cfg, wifi_dashboard=True))
        for host in (home, "127.0.0.1:%d" % self.port, "[::1]:8765") + elsewhere:
            self.assertEqual(self.call("GET", "/api/config", None, {"Host": host})[0], 200, host)
            self.assertEqual(self.call("POST", "/api/board", note, {"Host": host, "Origin": "http://" + host, "Sec-Fetch-Site": "same-origin"})[0], 200, host)
        self.assertEqual(self.call("POST", "/api/board", note)[0], 200)  # not a browser
        put(self.app, "config.json", dict(self.cfg, wifi_dashboard=True, allowed_hosts=["dash.example.com"]))
        self.assertEqual(self.call("GET", "/api/config", None, {"Host": "dash.example.com"})[0], 200)


if __name__ == "__main__":
    unittest.main()
