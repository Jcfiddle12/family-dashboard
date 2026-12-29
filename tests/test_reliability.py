"""Tests for calendars, emails, the date reader, renames and saving. Standard library only, no internet needed.
Run from the repo folder:  python3 -m unittest discover tests"""
import contextlib
import email
import email.message
import email.policy
import gzip
import http.server
import imaplib
import json
import os
import random
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_server as base
from test_server import SETUP, get, put


class Saving(base.Case):
    def left_over(self):
        return [f for f in os.listdir(self.dir) if f.endswith(".tmp")]

    def test_several_writes_at_once(self):
        path, problems = os.path.join(self.dir, "x.json"), []

        def write(n):
            try:
                for _ in range(40):
                    self.s.write_json(path, {"n": n, "text": "x" * 5000 * n})
            except Exception as e:
                problems.append(e)
        threads = [threading.Thread(target=write, args=(n,)) for n in range(1, 5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(problems, [])
        self.assertIn(get(self.dir, "x.json")["n"], (1, 2, 3, 4))
        self.assertEqual(self.left_over(), [])

    def test_a_write_that_fails_leaves_the_old_file_and_no_other(self):
        put(self.dir, "x.json", {"old": 1})
        with mock.patch.object(self.s.os, "fsync", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                self.s.write_json(os.path.join(self.dir, "x.json"), {"new": 1})
        with self.assertRaises(TypeError):
            self.s.write_json(os.path.join(self.dir, "x.json"), {"new": object()})
        self.assertEqual(get(self.dir, "x.json"), {"old": 1})
        self.assertEqual(self.left_over(), [])
        put(self.dir, "x.json.0123abcd.tmp", "half a file")  # after a power cut
        put(self.dir, "notes.tmp", "not ours")
        self.s.tidy_temp_files()
        self.assertEqual(self.left_over(), ["notes.tmp"])

    def test_two_settings_saved_at_the_same_moment(self):
        s = self.s
        slow, real = threading.Event(), s.load_config

        def load():
            cfg = real()
            slow.wait(0.05)  # long enough for the other one to load the same settings
            return cfg
        with mock.patch.object(s, "hue_status", return_value={}), mock.patch.object(s, "load_config", load):
            changes = [lambda: s.save_people([{"name": "Chris", "color": "#111111"}], []), lambda: s.hue_set_rooms(["7"]),
                       lambda: s.save_setup(dict(SETUP, people=[{"name": "Chris", "color": "#111111"}], idle_minutes=9))]
            threads = [threading.Thread(target=c) for c in changes]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        cfg = get(self.dir, "config.json")
        self.assertEqual(([p["name"] for p in cfg["people"]], cfg["hue"]["rooms"], cfg["idle_minutes"]), (["Chris"], ["7"], 9))

    def test_a_full_disk_never_stops_the_workers(self):
        s, full = self.s, OSError(28, "No space left on device")
        naps = mock.Mock(side_effect=[None] * 5 + [KeyboardInterrupt])
        clock = mock.Mock(time=lambda: 1e6 * (naps.call_count + 1), sleep=naps)
        for worker in ("inbox_worker", "nightly_worker", "health_worker"):
            naps.reset_mock()
            naps.side_effect = [None] * 5 + [KeyboardInterrupt]
            with mock.patch("builtins.print", side_effect=full), mock.patch.object(s, "time", clock), mock.patch.object(s, "check_imap", side_effect=full), \
                    mock.patch.object(s, "backup_now", side_effect=full), mock.patch.object(s, "check_update", side_effect=full), \
                    mock.patch.object(s, "check_drop_folder", side_effect=full), mock.patch.object(s, "check_bridge", side_effect=full):
                with self.assertRaises(KeyboardInterrupt):
                    getattr(s, worker)()
            self.assertEqual(naps.call_count, 6, worker)
        self.assertTrue(s.LOG_LINES)


class Repeats(base.Case):
    def test_skipping_ahead_gives_the_same_days(self):
        s, rnd = self.s, random.Random(143)
        every, days = s.expand_rrule, s.WEEKDAYS

        def one_by_one(start, rule, window_end, window_start=None):
            return every(start, rule, window_end)  # how it was before: from the first one each time
        shown = 0
        for n in range(700):
            start = datetime(2006, 1, 1, rnd.randrange(24), rnd.choice((0, 30))) + timedelta(days=rnd.randrange(7000))
            freq = rnd.choice(("DAILY", "WEEKLY", "MONTHLY", "YEARLY"))
            rule = ["FREQ=" + freq, "INTERVAL=%d" % rnd.choice((1, 1, 2, 3, 5, 7, 13)), "WKST=" + rnd.choice(days)]
            for chance, part in ((.4, "BYDAY=" + ",".join(rnd.choice(("", "1", "-1", "5") if freq in ("MONTHLY", "YEARLY") else ("",)) + d for d in rnd.sample(days, 2))),
                                 (.2, "BYMONTH=%d,%d" % tuple(rnd.sample(range(1, 13), 2))), (.2, "BYMONTHDAY=%d,%d" % tuple(rnd.sample((1, 13, 29, 30, 31, -1, -2), 2))),
                                 (.1, "BYSETPOS=" + rnd.choice(("1", "-1", "2,-1"))), (.1, "BYYEARDAY=60,-1"), (.15, "COUNT=%d" % rnd.randint(1, 300)),
                                 (.2, "UNTIL=" + (start + timedelta(days=rnd.randrange(4000))).strftime("%Y%m%dT%H%M%SZ"))):
                if rnd.random() < chance:
                    rule.append(part)
            if n % 3:
                zone = rnd.choice(("America/Chicago", "Asia/Tokyo", "Pacific/Auckland"))
                when = "DTSTART;TZID=%s:%s|DURATION:PT%dM" % (zone, start.strftime("%Y%m%dT%H%M%S"), rnd.choice((0, 60, 4000)))
            else:
                when = "DTSTART;VALUE=DATE:%s|DURATION:P%dD" % (start.strftime("%Y%m%d"), rnd.choice((1, 3, 40)))
            first = date(2005, 6, 1) + timedelta(days=rnd.randrange(8500))
            window = first.isoformat(), (first + timedelta(days=rnd.choice((1, 42, 400)))).isoformat()
            new = self.events([when + "|RRULE:" + ";".join(rule)], *window)
            with mock.patch.object(s, "expand_rrule", one_by_one):
                self.assertEqual(new, self.events([when + "|RRULE:" + ";".join(rule)], *window), (when, rule, window))
            shown += len(new)
        self.assertGreater(shown, 2000)

    def test_an_old_repeat_does_not_walk_through_the_years(self):
        s, made = self.s, []
        real = s._month_end
        with mock.patch.object(s, "_month_end", side_effect=lambda *a: made.append(a) or real(*a)):
            self.assertEqual(self.starts("DTSTART;VALUE=DATE:19010131|RRULE:FREQ=MONTHLY;BYMONTHDAY=-1", "2026-07-01", "2026-08-01"), ["2026-07-31"])
        self.assertLess(len(made), 20)

    def test_repeats_nobody_could_mean(self):
        began = time.time()
        for start, rule, want in (("00010101", "FREQ=DAILY;BYMONTHDAY=" + ",".join(map(str, range(1, 32))), []),
                                  ("00010101", "FREQ=MONTHLY;COUNT=999999;BYDAY=" + ",".join("%d%s" % (n, d) for n in (1, 2, 3, -1) for d in self.s.WEEKDAYS), []),
                                  ("20260706", "FREQ=YEARLY;BYYEARDAY=" + ",".join(map(str, range(1, 366))), ["2026-07-06"])):  # still there once, on its own day
            self.assertEqual(self.starts("DTSTART;VALUE=DATE:%s|RRULE:%s" % (start, rule), "2026-07-01", "2026-08-01"), want, rule[:40])
        self.assertLess(time.time() - began, 1)
        self.assertTrue([line for line in self.s.LOG_LINES if "repeats were left out" in line])
        # contacts apps write a birthday without its year like this
        self.assertEqual(self.starts("DTSTART;VALUE=DATE:16040715|RRULE:FREQ=YEARLY", "2026-07-01", "2026-08-01"), ["2026-07-15"])

    def test_small_gaps(self):
        day = "DTSTART;VALUE=DATE:20260706|"
        for end in ("DTEND;VALUE=DATE:20260706", "DTEND;VALUE=DATE:20260705", "DURATION:PT0S", "DURATION:PT1H"):  # a birthday that ends on the day it starts
            got = self.events([day + end], "2026-07-06", "2026-07-07")
            self.assertEqual([(e["start"], e["end"]) for e in got], [("2026-07-06", "2026-07-07")], end)
            self.assertEqual(self.events([day + end], "2026-07-07", "2026-07-08"), [])
        timed = "DTSTART;TZID=America/Chicago:20260706T180000|DURATION:PT1H|"
        self.assertEqual(self.starts(timed + "RRULE:FREQ=WEEKLY;COUNT=3|EXDATE;VALUE=DATE:20260713", "2026-07-01", "2026-08-01"), ["2026-07-06T18:00", "2026-07-20T18:00"])
        extra = "RDATE;TZID=America/Chicago:20260708T180000,20260730T090000,20260706T180000"
        self.assertEqual(self.starts(timed + extra, "2026-07-01", "2026-08-01"), ["2026-07-06T18:00", "2026-07-08T18:00", "2026-07-30T09:00"])
        self.assertEqual(self.starts(timed + "RRULE:FREQ=WEEKLY;COUNT=2|" + extra + "|EXDATE;TZID=America/Chicago:20260708T180000", "2026-07-01", "2026-08-01"),
                         ["2026-07-06T18:00", "2026-07-13T18:00", "2026-07-30T09:00"])
        self.assertEqual(self.starts(timed + "RDATE;VALUE=PERIOD:20260708T230000Z/PT2H", "2026-07-07", "2026-08-01"), ["2026-07-08T18:00"])
        self.assertEqual([e["title"] for e in self.events([timed + "SUMMARY:Dinner\u2028with \x85Sam"], "2026-07-01", "2026-08-01")], ["Dinner\u2028with \x85Sam"])

    def test_a_line_in_very_many_pieces(self):
        began = time.time()
        got = self.events(["DTSTART;VALUE=DATE:20260706|SUMMARY:Long|DESCRIPTION:" + "|".join([" word"] * 300_000)], "2026-07-01", "2026-08-01")
        self.assertEqual((got[0]["title"], len(got[0]["description"])), ("Long", 1_200_001))
        self.assertLess(time.time() - began, 3)

    def test_missing_time_zone_data_shows(self):
        s = self.s
        s.check_zones()
        self.assertEqual(s.health_list(), [])
        for broken in (None, mock.Mock(side_effect=KeyError("No time zone found"))):
            with mock.patch.object(s, "ZoneInfo", broken):
                s.check_zones()
            self.assertEqual([(p["title"], bool(p["hint"])) for p in s.health_list()], [("Time zone data is missing", True)])
        s.check_zones()
        self.assertEqual(s.health_list(), [])


def feed(*events, stamp="20260701T000000Z"):
    return "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\nUID:u%d\r\nDTSTAMP:%s\r\n%s\r\nEND:VEVENT\r\n" % (n, stamp, e.replace("|", "\r\n"))
                                          for n, e in enumerate(events)) + "END:VCALENDAR\r\n"


DENTIST = "SUMMARY:Dentist|DTSTART;VALUE=DATE:20260706"


class Calendars(base.Case):
    """Calendar links, answered by a small web server."""

    def setUp(self):
        super().setUp()
        self.body, self.headers, self.status, self.asked = feed(DENTIST), {}, 200, []
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                case.asked.append(dict(self.headers))
                tag = case.headers.get("ETag")
                status = 304 if tag and self.headers.get("If-None-Match") == tag else case.status
                body = b"" if status == 304 else case.body.encode("utf-8")
                self.send_response(status)
                if "gzip" in self.headers.get("Accept-Encoding", "") and body:
                    body = gzip.compress(body)
                    self.send_header("Content-Encoding", "gzip")
                for k, v in case.headers.items():
                    self.send_header(k, v)
                self.end_headers()  # no length, so a cut off answer looks complete
                self.wfile.write(body)

        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        self.link = "http://127.0.0.1:%d/school.ics" % web.server_address[1]
        self.cfg = dict(SETUP, language="en", calendars=[{"name": "School", "color": "#111111", "ics": self.link}])

    def show(self, force=False):
        events, errors, stale = self.s.get_calendar_events(self.cfg, date(2026, 7, 1), date(2026, 8, 1), force)
        return [e["title"] for e in events], errors, [x["name"] for x in stale]

    def wait(self, asked=0):
        """Until the refresh in the background is done, and the server was asked that often."""
        for _ in range(1000):
            if len(self.asked) >= asked and not self.s._ics_refreshing:
                return
            time.sleep(0.01)
        self.fail("no refresh")

    def refresh(self):
        self.wait()  # for one that is still on its way
        with self.s._ics_lock:
            old = self.s._ics_cache.get(self.link)
            if old:
                self.s._ics_cache[self.link] = (time.time() - 200,) + old[1:]
        before = len(self.asked)
        self.show()
        self.wait(before + 1)
        return self.show()

    def on_disk(self):
        with open(self.s._cache_path(self.link), encoding="utf-8", newline="") as f:
            return f.read()

    def test_an_answer_that_is_not_a_calendar_keeps_the_events(self):
        good = self.body
        self.assertEqual(self.show(), (["Dentist"], [], []))
        for body, why in (("<!doctype html><title>Sign in</title>", "The link opened a web page, not a calendar."), ("", "The calendar service sent an empty answer."),
                          (good[:-20], "Only part of the calendar arrived."), (good[:60], "Only part of the calendar arrived.")):
            self.body = body
            for got in (self.refresh(), self.show(force=True), self.show()):
                self.assertEqual(got, (["Dentist"], [], ["School"]), body[:30])
            self.assertEqual([(p["title"], p["detail"]) for p in self.s.health_list()], [('Calendar "School" can\'t refresh', why)])
            self.assertEqual(self.on_disk(), good)
        self.body = good
        self.assertEqual(self.refresh(), (["Dentist"], [], []))
        self.assertEqual(self.s.health_list(), [])
        self.body = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n"  # everything in it was deleted
        self.assertEqual(self.refresh(), ([], [], []))
        self.assertEqual(self.s.health_list(), [])

    def test_a_first_answer_that_is_not_a_calendar(self):
        self.body = "<html>"
        self.assertEqual(self.show(), ([], ["School: The link opened a web page, not a calendar."], []))
        self.assertEqual([p["title"] for p in self.s.health_list()], ['Calendar "School" can\'t load'])
        self.assertFalse(os.path.exists(self.s._cache_path(self.link)))
        os.makedirs(self.s.CACHE_DIR, exist_ok=True)
        with open(self.s._cache_path(self.link), "w") as f:
            f.write("<html>")  # saved by an older version
        self.body = feed(DENTIST)
        self.assertEqual(self.show(), (["Dentist"], [], []))

    def test_an_unchanged_calendar_is_not_read_again(self):
        s = self.s
        self.headers = {"ETag": '"one"', "Last-Modified": "Wed, 01 Jul 2026 00:00:00 GMT"}
        self.show()
        os.utime(s._cache_path(self.link), (1, 1))
        with mock.patch.object(s, "parse_ics", side_effect=AssertionError("read again")), mock.patch.object(s, "write_file", side_effect=AssertionError("written again")):
            self.assertEqual(self.refresh(), (["Dentist"], [], []))  # 304
            self.assertEqual((self.asked[-1].get("If-None-Match"), self.asked[-1].get("If-Modified-Since")), ('"one"', "Wed, 01 Jul 2026 00:00:00 GMT"))
            self.assertLess(time.time() - s._ics_cache[self.link][0], 5)
            self.assertLess(time.time() - os.path.getmtime(s._cache_path(self.link)), 5)
            self.headers = {}
            self.body = feed(DENTIST, stamp="20260702T111111Z")  # Google puts the time of the download on every event
            self.assertEqual(self.refresh(), (["Dentist"], [], []))
            self.assertEqual(self.show(force=True), (["Dentist"], [], []))
            s._ics_cache.clear()  # a restart
        self.show()
        with mock.patch.object(s, "parse_ics", side_effect=AssertionError("read again")):
            self.assertEqual(self.refresh(), (["Dentist"], [], []))
        self.body = feed(DENTIST.replace("Dentist", "Doctor"))
        self.assertEqual(self.refresh(), (["Doctor"], [], []))
        self.assertIn("Doctor", self.on_disk())

    def test_the_refresh_button_gets_the_whole_calendar(self):
        self.headers = {"ETag": '"never changes"'}
        self.show()
        self.body = feed(DENTIST.replace("Dentist", "Doctor"))
        self.assertEqual(self.show(force=True), (["Doctor"], [], []))
        self.assertNotIn("If-None-Match", self.asked[-1])
        self.assertEqual(self.asked[-1]["Accept-Encoding"], "gzip")

    def test_a_copy_from_the_future_still_gets_refreshed(self):
        self.show()
        ahead = time.time() + 86400 * 400  # the tablet's clock was wrong when it was saved
        os.utime(self.s._cache_path(self.link), (ahead, ahead))
        self.s._ics_cache.clear()
        before = len(self.asked)
        self.show()
        self.wait(before + 1)
        self.assertEqual(len(self.asked), before + 1)
        self.assertLess(self.s._ics_cache[self.link][0], time.time() + 1)

    def test_testing_a_link(self):
        self.assertEqual(self.s.test_calendar_link(self.link)["ok"], True)
        self.body = "<html>"
        self.assertIn("web page", self.s.test_calendar_link(self.link)["error"])
        self.body = feed(DENTIST)[:-20]
        self.assertIn("Only part", self.s.test_calendar_link(self.link)["error"])

    def test_a_small_download_that_unpacks_to_a_huge_one(self):
        self.s.MAX_FEED = 100_000
        self.body = feed("SUMMARY:" + "x" * 200_000 + "|DTSTART;VALUE=DATE:20260706")
        self.assertEqual(self.show(), ([], ["School: This calendar is too large."], []))

    PRIVATE = ("SUMMARY:Surprise party|LOCATION:Secret place|DESCRIPTION:Hush|CLASS:PRIVATE|DTSTART;VALUE=DATE:20260706", "SUMMARY:Checkup|CLASS:Confidential|DTSTART;VALUE=DATE:20260707",
               "SUMMARY:Practice|CLASS:PUBLIC|DTSTART;VALUE=DATE:20260708", "SUMMARY:Therapy|CLASS:PRIVATE|DTSTART;TZID=America/Chicago:20260709T090000|DURATION:PT1H|RRULE:FREQ=DAILY;COUNT=2")

    def test_private_events_show_as_busy(self):
        s = self.s
        # one day of the repeating event was moved, and doesn't say it's private; the last event has no UID
        self.body = feed(*self.PRIVATE).replace("END:VCALENDAR", "BEGIN:VEVENT\r\nUID:u3\r\nSUMMARY:Therapy moved\r\nRECURRENCE-ID;TZID=America/Chicago:20260710T090000\r\n"
                                                "DTSTART;TZID=America/Chicago:20260711T090000\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nSUMMARY:No number\r\nCLASS:PRIVATE\r\nDTSTART;VALUE=DATE:20260712\r\nEND:VEVENT\r\nEND:VCALENDAR")
        self.assertEqual(self.show(), (["Busy", "Busy", "Practice", "Busy", "Busy", "Busy"], [], []))
        events = s.get_calendar_events(self.cfg, date(2026, 7, 1), date(2026, 8, 1))[0]
        self.assertNotRegex(json.dumps(events), "Surprise|Secret|Hush|Checkup|Therapy|No number")
        self.assertEqual([e["uid"] for e in events[:4]], ["u0", "u1", "u2", "u3"])  # what colors and hiding go by
        self.assertEqual((events[3]["start"], events[3]["end"]), ("2026-07-09T09:00:00-05:00", "2026-07-09T10:00:00-05:00"))
        self.assertEqual(s.get_calendar_events(dict(self.cfg, language="es"), date(2026, 7, 6), date(2026, 7, 7))[0][0]["title"], "Ocupado")
        # turned off in Settings
        cfg, errors = s.save_setup(dict(SETUP, private_busy=False))
        self.assertEqual((errors, cfg["private_busy"], s.save_setup(SETUP)[0]["private_busy"]), ([], False, False))  # an older page doesn't send it
        self.cfg["private_busy"] = False
        self.assertEqual(self.show()[0], ["Surprise party", "Checkup", "Practice", "Therapy", "Therapy moved", "No number"])

    def test_a_private_title_stays_away_from_the_countdown(self):
        s = self.s
        self.body = feed(*self.PRIVATE)
        put(self.dir, "board.json", {"countdown": {"mode": "date", "label": "Surprise party", "date": "2026-07-06"}})
        put(self.dir, "overrides.json", {"School|u0|2026-07-06": {"hidden": True, "title": "Surprise party"}})
        self.show()
        self.assertEqual(s.public_board(self.cfg)["countdown"]["label"], "Busy")
        self.assertEqual(s.public_board(self.cfg, s.save_board({"note": {"text": "Milk"}}))["countdown"]["label"], "Busy")
        s.public_overrides(self.cfg)
        self.cfg["calendars"] = SETUP["calendars"][:1]  # the event is gone from the calendar, or the calendar from the dashboard
        self.assertEqual(s.public_board(self.cfg)["countdown"]["label"], "Busy")
        self.assertEqual([v["title"] for v in s.public_overrides(self.cfg).values()], ["Busy"])
        self.cfg["private_busy"] = False
        self.assertEqual(s.public_board(self.cfg)["countdown"]["label"], "Surprise party")
        self.assertEqual([v["title"] for v in s.public_overrides(self.cfg).values()], ["Surprise party"])
        self.cfg["private_busy"] = True
        s.save_board({"countdown": {"mode": "date", "label": "Beach", "date": "2026-07-20"}})
        self.assertEqual(s.public_board(self.cfg)["countdown"]["label"], "Beach")

    def test_hiding_and_coloring_private_events(self):
        s = self.s
        self.body = feed(*self.PRIVATE).replace("UID:u1\r\n", "")
        put(self.dir, "overrides.json", {"School|u0|2026-07-06": {"hidden": True, "title": "Surprise party", "date": "Jul 6"}, "School|u3": {"color": "#ff0000"},
                                         "School|Checkup|2026-07-07": {"hidden": True, "title": "Checkup"}, "School|Checkup": {"color": "#00ff00"},
                                         "School|u2|2026-07-08": {"hidden": True, "title": "Practice"}, "card|note": {"color": "#0000ff"}})
        self.show()
        for busy in (True, False):
            self.cfg["private_busy"] = busy
            uids = [e["uid"] for e in s.get_calendar_events(self.cfg, date(2026, 7, 1), date(2026, 8, 1))[0]]
            shown = s.public_overrides(self.cfg)
            self.assertEqual({k: v.get("title") or v["color"] for k, v in shown.items()}, {
                "School|u0|2026-07-06": "Busy" if busy else "Surprise party", "School|u3": "#ff0000", "School|u2|2026-07-08": "Practice", "card|note": "#0000ff",
                "School|%s|2026-07-07" % uids[1]: "Busy" if busy else "Checkup", "School|" + uids[1]: "#00ff00"})
            self.assertNotIn("Checkup", "".join(shown))
        self.assertEqual(get(self.dir, "overrides.json")["School|u0|2026-07-06"]["title"], "Surprise party")  # nothing is lost
        s.save_override({"key": "School|%s|2026-07-07" % uids[1], "hidden": False})
        self.assertNotIn("School|%s|2026-07-07" % uids[1], s.public_overrides(self.cfg))


GMAIL_PASS = ("mx.google.com;\r\n       dkim=pass header.i=@example.com header.s=s1 header.b=abc;\r\n       spf=pass (google.com: domain of alex@example.com designates 1.2.3.4 as "
              "permitted sender) smtp.mailfrom=alex@example.com;\r\n       dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=example.com")
GMAIL_FAIL = ("mx.google.com; spf=softfail (google.com: domain of transitioning alex@example.com does not designate 6.6.6.6 as permitted sender) "
              "smtp.mailfrom=alex@example.com; dmarc=fail (p=NONE sp=NONE dis=NONE) header.from=example.com")


def mail(subject, body="", sender="alex@example.com", ics=(), page=None, **headers):
    msg = email.message.EmailMessage()
    msg["From"], msg["Subject"] = sender, subject
    msg.set_content(body)
    if page is not None:
        msg.add_alternative(page, subtype="html")
    for text in [ics] if isinstance(ics, str) else ics:
        msg.add_attachment(text.encode(), maintype="text", subtype="calendar", filename="invite.ics")
    top = "".join("%s: %s\r\n" % (k.replace("_", "-"), v) for k, v in headers.items())  # the way the mail service puts them there
    return email.message_from_bytes(top.encode() + msg.as_bytes(), policy=email.policy.default)


class MailCase(base.Case):
    def setUp(self):
        super().setUp()
        # a mail service that never says what it found, so most tests can leave that out; Senders has the rest
        self.cfg = dict(SETUP, email_inbox=dict(SETUP["email_inbox"], enabled=True, imap_host="mail.example.org"))
        put(self.dir, "config.json", self.cfg)

    def take(self, *args, **details):
        return self.s.process_email_message(mail(*args, **details), self.cfg)

    def family(self):
        return self.s._load_family()

    def log(self):
        return self.family()["inbox_log"]

    def shown(self, start="2027-01-01", end="2027-02-01"):
        got = [(e["start"][:16], e["title"]) for e in self.s.family_events_in_range(date.fromisoformat(start), date.fromisoformat(end), "Our Family", "#000000")]
        # the copy phones subscribe to has to say the same
        phone = self.s.events_in_range(self.s.parse_ics(self.s.family_ics()), date.fromisoformat(start), date.fromisoformat(end), "x", "#000000")
        self.assertEqual(sorted((e["start"][:16], e["title"]) for e in phone), sorted(got))
        return sorted(got)


class Mailbox:
    """Stands in for the mail server: a list of emails, and which ones were read."""

    def __init__(self, *messages):
        self.messages, self.read, self.asked, self.drop = [m if isinstance(m, bytes) else m.as_bytes() for m in messages], set(), [], 0

    def login(self, *a):
        pass

    def select(self, *a):
        return "OK", [b"1"]

    def search(self, *a):
        return "OK", [b" ".join(b"%d" % n for n in range(1, len(self.messages) + 1) if n not in self.read)]

    def fetch(self, num, what):
        self.asked.append((int(num), what))
        raw = self.messages[int(num) - 1]
        return "OK", [(b"1", raw.split(b"\n\n")[0] + b"\n\n" if "HEADER" in what else raw), b")"]

    def store(self, num, *a):
        if self.drop:
            self.drop -= 1
            raise imaplib.IMAP4.abort("socket error: EOF")
        self.read.add(int(num))

    def logout(self):
        pass


class Senders(MailCase):
    """Who an email is really from."""

    def confirmed(self, results, sender="alex@example.com", **more):
        return self.s.confirmed_sender(mail("x", sender=sender, Authentication_Results=results, **more), sender)

    def test_what_the_mail_service_says(self):
        for results, want in (
                (GMAIL_PASS, "pass"), (GMAIL_FAIL, "fail"),
                ("mx.google.com; dkim=pass header.i=@example.com; spf=pass smtp.mailfrom=example.com", "pass"),  # the domain has no rule about it
                ("mx.google.com; dkim=pass header.d=mail.example.com", "pass"), ("mx.google.com; spf=pass smtp.mailfrom=bounce@send.example.com", "pass"),
                ("spf=pass (sender IP is 1.2.3.4) smtp.mailfrom=example.com; dkim=none; dmarc=none action=none header.from=example.com", "pass"),  # no name in front, like Outlook
                ("mx.google.com; dkim=pass header.i=@evil.example.net; spf=pass smtp.mailfrom=x@evil.example.net", "fail"),
                ("mx.google.com; dkim=pass header.i=@notexample.com", "fail"), ("mx.google.com; dkim=pass header.i=@com", "fail"),
                ("mx.google.com; dkim=fail header.i=@example.com; spf=none smtp.mailfrom=alex@example.com", "fail"),
                ("mx.google.com; dmarc=pass header.from=evil.example.net", "fail"),  # about another address
                ("mx.google.com; dmarc=fail header.from=example.com; dkim=pass header.i=@example.com", "fail"),
                ("mail.example.org; none", "none"), ("mail.example.org; auth=pass smtp.auth=alex", "none")):
            self.assertEqual(self.confirmed(results), want, results)
        self.assertEqual(self.s.confirmed_sender(mail("x"), "alex@example.com"), "missing")  # like one from the dashboard's own address
        self.assertEqual(self.confirmed("x; spf=pass smtp.mailfrom=evil.co.uk", "alex@example.co.uk"), "fail")
        self.assertEqual(self.confirmed("x; spf=pass smtp.mailfrom=co.uk", "alex@example.co.uk"), "fail")

    def test_words_the_sender_chose_do_not_count(self):
        for name in ('"a);dmarc=pass header.from=example.com;("@evil.example.net', '"a;dmarc=pass header.from=example.com;"@evil.example.net', '"\\";dmarc=pass header.from=example.com;\\""@evil.example.net',
                     "a;dmarc=pass@evil.example.net", '"@evil.example.net', "(@evil.example.net"):
            for results in ("mx.google.com; spf=pass (google.com: domain of %s designates 6.6.6.6) smtp.mailfrom=%s" % (name, name),
                            "mx.google.com; spf=pass (google.com: domain of %s designates 6.6.6.6) smtp.mailfrom=evil.example.net" % name):
                if name.startswith("a;"):  # no mail service writes this without quotes
                    continue
                self.assertEqual(self.confirmed(results), "fail", results)

    def test_only_the_header_on_top_counts(self):
        msg = email.message_from_string("Authentication-Results: %s\nReceived: x\nAuthentication-Results: %s\nFrom: alex@example.com\n\nHi" % (" ".join(GMAIL_FAIL.split()), " ".join(GMAIL_PASS.split())),
                                        policy=email.policy.default)
        self.assertEqual(self.s.confirmed_sender(msg, "alex@example.com"), "fail")

    def test_the_address_is_never_one_from_the_name(self):
        for name, want in (("Alex <alex@example.com>", "alex@example.com"), ('"alex@example.com" <x@evil.example.net>', "x@evil.example.net"),
                           ("=?utf-8?q?alex=40example=2Ecom=2C?= <x@evil.example.net>", "x@evil.example.net"), ("ALEX@Example.com", "alex@example.com")):
            msg = email.message_from_string("From: %s\nSubject: x\n\nHi" % name, policy=email.policy.default)
            self.assertEqual(self.s._sender_and_subject(msg)[0], want)
        msg = email.message_from_string("From: x@evil.example.net\nFrom: alex@example.com\nAuthentication-Results: x; dmarc=pass\n\nHi", policy=email.policy.default)
        self.assertEqual(self.s.confirmed_sender(msg, "alex@example.com"), "fail")

    def test_an_unconfirmed_email_waits_in_the_inbox(self):
        box = Mailbox(mail("Fwd: [Sam] Dentist January 12 at 9am", "Click this", Authentication_Results=GMAIL_FAIL, Message_ID="<a@x>"))
        with mock.patch.object(self.s, "imap_connect", return_value=box), mock.patch.object(self.s, "smtplib") as smtp:
            self.s.check_imap(self.cfg)
        self.assertEqual((self.family()["events"], box.read, smtp.mock_calls), ([], {1}, []))
        self.assertEqual([w for _, w in box.asked], ["(BODY.PEEK[HEADER])"])
        item = self.log()[0]
        self.assertEqual((item["status"], item["person"], item["preview"], item["from"]), ("unverified", "Sam", "", "alex@example.com"))
        self.assertIn("couldn't confirm", item["result"])
        self.assertIn("unverified", self.s.NEEDS_LOOK)  # counted on the Inbox button
        self.assertEqual(self.s.inbox_action(item["id"], "dismiss", {"note": "Added by hand"}), ({"ok": True}, 200))
        self.assertEqual(self.log()[0]["status"], "done")

    def test_made_up_emails_do_not_push_out_the_real_ones(self):
        self.take("Hello", "no day in it")
        for n in range(60):
            self.assertEqual(self.take("x", Authentication_Results=GMAIL_FAIL, Message_ID="<%d@x>" % n), "unverified")
        self.assertEqual(self.take("x", Authentication_Results=GMAIL_FAIL, Message_ID="<59@x>"), "repeat")
        self.assertEqual([e["status"] for e in self.log()], ["unverified"] * 10 + ["no-date"])

    def test_a_confirmed_email_is_read(self):
        self.assertEqual(self.take("Dentist January 12 at 9am", Authentication_Results=GMAIL_PASS), "added")
        self.assertEqual(self.take("Haircut January 13 at 9am"), "added")  # a service that never says anything
        self.assertEqual(len(self.family()["events"]), 2)

    def test_when_the_service_says_nothing(self):
        self.assertEqual(self.take("Dentist January 12 at 9am", Authentication_Results="mail.example.org; none"), "unverified")
        for host in ("imap.gmail.com", "", None):  # Gmail always checks what comes from outside
            self.cfg["email_inbox"].update(imap_host=host, allowed_senders=["dashboard@example.com"])
            self.assertEqual(self.take("Haircut January 13 at 9am"), "unverified")
            self.assertEqual(self.take("Haircut January 13 at 9am", sender="dashboard@example.com"), "added")  # sent from its own address
        self.cfg["email_inbox"]["imap_host"] = "imap.gmail.com.example.net"
        self.assertEqual(self.take("Haircut January 14 at 9am"), "added")

    def test_a_stranger_is_never_read(self):
        box = Mailbox(mail("Buy this January 12 at 9am", "Secret text", "x@evil.example.net", Authentication_Results=GMAIL_PASS))
        with mock.patch.object(self.s, "imap_connect", return_value=box), mock.patch.object(self.s, "_email_text", side_effect=AssertionError("read")):
            self.s.check_imap(self.cfg)
            self.assertEqual(self.take("x", "Secret text", "x@evil.example.net"), "ignored")
        self.assertEqual([w for _, w in box.asked], ["(BODY.PEEK[HEADER])"])
        self.assertEqual((box.read, self.family()["events"], self.log()[1]["status"]), ({1}, [], "info"))
        self.assertNotIn("Secret", json.dumps(self.family()))


class Replies(MailCase):
    def reply(self, sender="x@example.net", results="mx.google.com; dkim=pass header.i=@example.net", **inbox):
        cfg = dict(self.cfg, email_inbox=dict(self.cfg["email_inbox"], **inbox))
        with mock.patch.object(self.s.smtplib, "SMTP_SSL") as smtp:
            msg = mail("WIN MONEY now", "Bad words", sender, Authentication_Results=results, Message_ID="<spam words here@x>") if results else mail("WIN MONEY now", "", sender)
            self.assertEqual(self.s.process_email_message(msg, cfg), "ignored")
        sent = smtp.return_value.__enter__.return_value.send_message.call_args
        if sent:
            self.assertEqual(smtp.call_args[1]["context"].verify_mode, ssl.CERT_REQUIRED)
        return sent and sent[0][0]

    def test_off_unless_chosen(self):
        self.assertIsNone(self.reply())
        self.assertFalse(get(base.REPO, "config.json")["email_inbox"]["bounce_unknown_senders"])
        saved = self.s.save_setup(dict(SETUP, email_inbox={}))[0]
        self.assertFalse(saved["email_inbox"]["bounce_unknown_senders"])
        put(self.dir, "config.json", dict(SETUP, email_inbox={"bounce_unknown_senders": True}))  # a family that had it on
        self.assertTrue(self.s.save_setup(dict(SETUP, email_inbox={}))[0]["email_inbox"]["bounce_unknown_senders"])
        self.assertTrue(self.s.save_setup(self.s.setup_view(self.s.load_config()))[0]["email_inbox"]["bounce_unknown_senders"])
        with open(os.path.join(base.REPO, "setup.html"), encoding="utf-8") as f:
            self.assertIn("id=\"emBounce\" ${e.bounce_unknown_senders ? 'checked' : ''}", f.read())

    def test_says_nothing_from_their_email(self):
        got = self.reply(bounce_unknown_senders=True)
        self.assertEqual((got["To"], got["Subject"]), ("x@example.net", "Your email was not added"))
        self.assertNotRegex(got.as_string(), "WIN|MONEY|Bad|words")
        self.assertIsNone(self.reply(bounce_unknown_senders=True))  # once a day

    def test_only_to_confirmed_senders_and_ten_a_day(self):
        for results in (None, GMAIL_FAIL, "mx.google.com; dkim=pass header.i=@example.org"):
            self.assertIsNone(self.reply(results=results, bounce_unknown_senders=True))
        self.assertEqual(len([n for n in range(15) if self.reply("x%d@example.net" % n, bounce_unknown_senders=True)]), 10)
        self.assertIn("enough for today", self.log()[0]["result"])

    def test_no_flood_when_the_disk_is_full(self):
        with mock.patch.object(self.s, "write_json", side_effect=OSError(28, "No space left on device")), mock.patch.object(self.s.smtplib, "SMTP_SSL") as smtp:
            with self.assertRaises(self.s.NotSaved):
                self.s.process_email_message(mail("x", "", "x@example.net", Authentication_Results="mx; dkim=pass header.d=example.net"),
                                             dict(self.cfg, email_inbox=dict(self.cfg["email_inbox"], bounce_unknown_senders=True)))
        self.assertFalse(smtp.called)


class Checks(MailCase):
    """Reading the mailbox: nothing twice, nothing lost."""

    def check(self, box):
        with mock.patch.object(self.s, "imap_connect", return_value=box):
            self.s.check_imap(self.cfg)

    def titles(self):
        return [e["title"] for e in self.family()["events"]]

    def test_the_connection_drops_before_an_email_is_marked_as_read(self):
        box = Mailbox(mail("Dentist January 12 at 9am", Message_ID="<a@x>"), mail("Haircut January 13 at 9am", Message_ID="<b@x>"))
        box.drop = 2
        for _ in range(2):
            with self.assertRaises(imaplib.IMAP4.abort):
                self.check(box)
        self.assertEqual(self.titles(), ["Dentist January 12 at 9am"])
        self.check(box)
        self.assertEqual((self.titles(), box.read), (["Dentist January 12 at 9am", "Haircut January 13 at 9am"], {1, 2}))
        self.assertEqual(len(self.log()), 2)
        self.assertEqual(self.take("Dentist January 12 at 9am", Message_ID="<a@x>"), "repeat")  # the list is in the file, so it survives a restart
        for n in range(400):
            self.s.change_family(lambda data: self.s._remember_email(data, "<%d@x>" % n))
        self.assertEqual(len(self.family()["seen_emails"]), 300)
        # emails without a Message-ID are all different
        self.assertEqual([self.take("Lunch January 14 at noon") for _ in range(2)], ["added", "added"])

    def test_an_email_that_cannot_be_saved_is_tried_again(self):
        box = Mailbox(mail("Dentist January 12 at 9am", Message_ID="<a@x>"), mail("Haircut January 13 at 9am", Message_ID="<b@x>"))
        real, full = self.s.write_json, [True]
        with mock.patch.object(self.s, "write_json", side_effect=lambda *a, **k: (_ for _ in ()).throw(OSError(28, "No space left on device")) if full[0] else real(*a, **k)):
            with self.assertRaises(self.s.NotSaved):
                self.check(box)
            self.assertEqual((self.titles(), self.log(), box.read), ([], [], set()))
            naps = mock.Mock(side_effect=[None, KeyboardInterrupt])
            with mock.patch.object(self.s, "imap_connect", return_value=box), mock.patch.object(self.s, "time", mock.Mock(time=lambda: 1e9 * (1 + naps.call_count), sleep=naps)):
                with self.assertRaises(KeyboardInterrupt):
                    self.s.inbox_worker()
            self.assertEqual([(p["title"], p["detail"]) for p in self.s.health_list()], [("An email couldn't be saved", "This device's storage is full.")])
            full[0] = False
            self.check(box)
        self.assertEqual((len(self.titles()), box.read), (2, {1, 2}))

    def test_one_bad_email_does_not_stop_the_rest(self):
        good = mail("Dentist January 12 at 9am")
        box = Mailbox(b"From: " + b"(" * 60_000 + b"\n\nx", b"From: alex@example.com\nSubject: Odd\nContent-Type: text/plain; charset=nonsense\n\n\xff\xfe", b"\xff\x00\n\n", good)
        self.check(box)
        self.assertEqual((self.titles(), box.read), (["Dentist January 12 at 9am"], {1, 2, 3, 4}))
        real = self.s.parse_event_text
        with mock.patch.object(self.s, "parse_event_text", side_effect=lambda subject, *a: int("x") if subject == "Bad" else real(subject, *a)):
            box = Mailbox(mail("Bad", "text"), good)
            self.check(box)
        self.assertEqual((len(self.titles()), box.read), (2, {1, 2}))
        self.assertEqual([(e["subject"], e["status"]) for e in self.log() if "couldn't be read" in e["result"]], [("Bad", "no-date")])  # the family sees it

    def test_the_whole_email_is_not_kept(self):
        put(self.dir, "family_calendar.json", {"events": [], "inbox_log": [{"id": "aaaaaa", "status": "no-date", "subject": "Old", "raw": "Everything in it"}]})
        self.assertEqual(self.take("Hello", "Nothing with a day. " * 50 + "The end"), "no-date")
        log = self.log()
        self.assertEqual([e["subject"] for e in log], ["Hello", "Old"])
        self.assertFalse([e for e in log if "raw" in e])
        self.assertNotIn("The end", json.dumps(log))

    def test_dropped_files_need_no_confirmation(self):
        os.makedirs(self.s.DROP_DIR)
        for name, sender in (("a.eml", "someone@example.net"), ("b.eml", "alex@example.com")):
            with open(os.path.join(self.s.DROP_DIR, name), "wb") as f:
                f.write(mail("Dentist January 12 at 9am", sender=sender, Authentication_Results=GMAIL_FAIL, Message_ID="<same@x>").as_bytes())
        with mock.patch.object(self.s, "write_json", side_effect=OSError(28, "full")), self.assertRaises(self.s.NotSaved):
            self.s.check_drop_folder(self.cfg)
        self.assertEqual(len(os.listdir(self.s.DROP_DIR)), 2)  # still there for the next try
        self.s.check_drop_folder(self.cfg)
        self.assertEqual(len(self.titles()), 2)
        self.assertEqual(len(os.listdir(os.path.join(self.s.DROP_DIR, "done"))), 2)

    @unittest.skipUnless(shutil.which("openssl"), "needs openssl to make a certificate")
    def test_a_server_with_the_wrong_certificate_never_gets_the_password(self):
        key = os.path.join(self.dir, "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", key + ".crt", "-days", "2", "-subj", "/CN=localhost"], check=True, capture_output=True)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(key + ".crt", key)
        server, got = socket.create_server(("127.0.0.1", 0)), []
        self.addCleanup(server.close)

        def serve():
            while True:
                try:
                    c = server.accept()[0]
                except OSError:
                    return
                try:
                    with context.wrap_socket(c, server_side=True) as t:
                        t.sendall(b"* OK ready\r\n")
                        got.append(t.recv(1000))
                except OSError:
                    c.close()
        threading.Thread(target=serve, daemon=True).start()
        port = server.getsockname()[1]
        self.cfg["email_inbox"].update(imap_host="127.0.0.1", imap_port=port)
        put(self.dir, "config.json", self.cfg)
        naps = mock.Mock(side_effect=KeyboardInterrupt)
        with mock.patch.object(self.s.time, "sleep", naps), self.assertRaises(KeyboardInterrupt):
            self.s.inbox_worker()
        self.assertEqual([(p["title"], p["detail"]) for p in self.s.health_list()], [("The mail server couldn't be verified", "Its security certificate couldn't be verified.")])
        real = self.s.imap_connect
        with mock.patch.object(self.s, "imap_connect", lambda host, timeout: real(host, port, timeout)):
            self.assertIn("password wasn't sent", self.s.test_email_login("127.0.0.1", "a@example.com", "x")["error"])
        self.assertEqual(b"".join(got), b"")


class EmailText(MailCase):
    def test_html_only(self):
        self.assertEqual(self.take("Fwd: Sam's party", "\n", page="<html><head><title>January 1, 2020</title><style>p{color:#111}</style></head><body><!-- 1/1/2020 --><p>What: Sam&#39;s party &amp; sleepover</p>"
                                   "<p>When: January 9,\n  2027,&nbsp;6:00 PM &ndash; 9:00 PM</p><p>Where: 12 Oak St &lt;back door&gt;</p></body></html>"), "added")
        e = self.family()["events"][0]
        self.assertEqual((e["title"], e["start"][:16], e["end"][:16], e["location"]), ("Sam's party & sleepover", "2027-01-09T18:00", "2027-01-09T21:00", "12 Oak St <back door>"))
        self.assertIn("&", self.log()[0]["preview"])
        self.assertNotIn("&amp;", self.log()[0]["preview"])

    def test_a_plain_part_without_the_date(self):
        table = "<table><tr><td>January 9, 2027</td><td>7:15 PM</td></tr></table>"
        for n, plain in enumerate(("This message needs an HTML viewer.", " \n\t\n", "")):
            self.assertEqual(self.take("Fwd: Reservation", plain, page=table), "added", plain)
            self.assertEqual(self.family()["events"][n]["start"][:16], "2027-01-09T19:15")
        self.take("Fwd: Reservation", "Plain text: January 10 at 8 PM", page=table)  # the plain part is good enough
        self.assertEqual(self.family()["events"][3]["start"][:16], "2027-01-10T20:00")
        self.assertEqual(self.take("Hello", "Plain words", page="<p>Fancy words</p>"), "no-date")
        self.assertEqual(self.log()[0]["preview"], "Plain words")

    def test_made_up_html_and_text_take_no_time(self):
        s, began = self.s, time.time()
        for page in ("<" * 200_000, "<script" * 50_000, "<script>" * 50_000, "</" * 100_000, "<!--" * 50_000, "<a " * 80_000, "&" * 200_000, "<style></style" * 20_000, "&nbsp;" * 50_000, " \n" * 100_000):
            s.html_to_text(page)
        for text in (" " * 200_000, "1" + " " * 200_000, "1 " * 100_000, "jan " * 50_000, "\n \n" * 70_000, "12:" * 60_000, "- " * 100_000, "From:\n" * 30_000, "> " * 100_000, "when: " * 30_000, "monday " * 30_000,
                     "on " * 60_000, "1/" * 90_000, "due " * 50_000):
            s.parse_event_text("x", s.tidy_text(text), datetime(2026, 12, 28, 10).astimezone())
        self.assertLess(time.time() - began, 8)
        self.assertEqual(s.html_to_text("a < b and <b>c</b>"), "a < b and c")

    def test_the_claude_reader(self):
        asked = []

        def answer(req, timeout):
            asked.append(json.loads(req.data)["messages"][0]["content"])
            events = {"events": [{"title": "Party", "date": "2027-01-09", "end_date": None, "start_time": "21:00", "end_time": "01:00"}]}
            return contextlib.closing(mock.Mock(read=lambda: json.dumps({"content": [{"type": "text", "text": json.dumps(events)}]}).encode()))
        self.cfg = dict(self.cfg, timezone="America/Denver", email_inbox=dict(self.cfg["email_inbox"], use_claude=True, anthropic_api_key="k"))
        with mock.patch.object(self.s.urllib.request, "urlopen", answer):
            self.assertEqual(self.take("Party", "Saturday 9 to 1"), "added")
        self.assertIn("time zone is America/Denver.", asked[0])
        e = self.family()["events"][0]
        self.assertEqual((e["start"][:16], e["end"][:16]), ("2027-01-09T21:00", "2027-01-10T01:00"))


def vevent(uid, start, *more, title="Practice", zone=";TZID=America/Chicago", hours=1):
    begins = datetime.strptime(start, "%Y%m%dT%H%M%S")
    return "\r\n".join(("BEGIN:VEVENT", "UID:" + uid, "SUMMARY:" + title, "DTSTART%s:%s" % (zone, start),
                        "DTEND%s:%s" % (zone, (begins + timedelta(hours=hours)).strftime("%Y%m%dT%H%M%S"))) + more + ("END:VEVENT",)) + "\r\n"


def invite(*events, method="REQUEST"):
    return "BEGIN:VCALENDAR\r\nMETHOD:%s\r\n%sEND:VCALENDAR\r\n" % (method, "".join(events))


WEEKLY = "RRULE:FREQ=WEEKLY;COUNT=4"  # January 4, 11, 18 and 25
CT = ";TZID=America/Chicago:"


class Invites(MailCase):
    def send(self, *events, method="REQUEST", subject="Practice", **details):
        return self.take(subject, details.pop("body", "See the invite. January 30 at 3 PM"), ics=invite(*events, method=method), **details)

    def days(self):
        return [(d[5:], t) for d, t in self.shown()]

    def test_the_same_invite_again(self):
        self.assertEqual(self.send(vevent("p1", "20270106T180000", "SEQUENCE:0"), subject="[Sam] Practice"), "added")
        first = self.family()["events"][0]
        # changes made on the screen
        put(self.dir, "overrides.json", {"Our Family|%s|2027-01-06T18:00:00-06:00" % first["id"]: {"hidden": True, "title": "Practice"}, "Our Family|" + first["id"]: {"color": "#ff0000"},
                                         "Alex Work|p1|2027-01-06T18:00:00-06:00": {"color": "#00ff00"}})
        self.s.update_family_event(first["id"], person="Sam")
        for version, start, outcome, want in (("SEQUENCE:0", "20270106T180000", "updated", "01-06T18:00"), ("SEQUENCE:2", "20270107T190000", "updated", "01-07T19:00"),
                                              ("SEQUENCE:1", "20270108T090000", "nothing", "01-07T19:00"), ("", "20270109T200000", "updated", "01-09T20:00"), ("SEQUENCE:2", "20270110T200000", "updated", "01-10T20:00")):
            self.assertEqual(self.send(vevent("p1", start, *[version] if version else [])), outcome, version)
            self.assertEqual(self.days(), [(want, "Practice")])
        e = self.family()["events"][0]
        self.assertEqual((e["id"], e["person"], e["added"], e["sequence"]), (first["id"], "Sam", first["added"], 2))
        self.assertEqual(get(self.dir, "overrides.json"), {"Our Family|%s|2027-01-10T20:00:00-06:00" % e["id"]: {"hidden": True, "title": "Practice"}, "Our Family|" + e["id"]: {"color": "#ff0000"},
                                                           "Alex Work|p1|2027-01-06T18:00:00-06:00": {"color": "#00ff00"}})
        self.assertIn("older version", self.log()[2]["result"])
        self.assertEqual((self.log()[0]["result"], self.log()[0]["status"]), ("Updated 1 event: Practice", "done"))
        self.send(vevent("p1", "20270110T200000"), subject="[Alex] Practice")
        self.assertEqual(self.family()["events"][0]["person"], "Alex")  # a tag still says who it's for

    def test_google_puts_the_invite_in_twice(self):
        text = invite(vevent("g1", "20270106T180000"))
        self.assertEqual(self.take("Practice", ics=(text, text.replace("\r\n", "\n"))), "added")
        self.assertEqual(self.take("No number", ics=(text.replace("UID:g1\r\n", ""), text.replace("UID:g1\r\n", ""))), "added")
        self.assertEqual(len(self.family()["events"]), 2)

    def test_a_cancelled_event_is_removed(self):
        for method, status in (("CANCEL", "STATUS:CANCELLED"), ("CANCEL", "X-A:1"), ("REQUEST", "STATUS:CANCELLED")):
            self.send(vevent("p1", "20270106T180000"))
            self.assertEqual(self.send(vevent("p1", "20270106T180000", "SEQUENCE:1", status), method=method, subject="Canceled: Practice", body="Practice is off. Wednesday Jan 6, 2027 6pm"), "removed")
            self.assertEqual(self.family()["events"], [])
            self.assertEqual(self.log()[0]["result"], 'Removed 1 event: "Practice" (Jan 6)')
        self.assertEqual(self.send(vevent("other", "20270106T180000"), method="CANCEL"), "nothing")
        self.assertEqual(self.family()["events"], [])
        self.assertIn("isn't on the Family calendar", self.log()[0]["result"])
        self.assertEqual(self.log()[0]["status"], "done")

    def test_an_old_cancellation_is_ignored(self):
        self.send(vevent("p1", "20270106T180000", "SEQUENCE:3"))
        self.assertEqual(self.send(vevent("p1", "20270106T180000", "SEQUENCE:2"), method="CANCEL"), "nothing")
        self.assertEqual(self.days(), [("01-06T18:00", "Practice")])

    def test_only_events_from_email_can_be_changed(self):
        self.s.add_family_event("By hand", datetime(2027, 1, 6, 18).astimezone(), datetime(2027, 1, 6, 19).astimezone(), False)
        data = self.family()
        data["events"][0]["invite"] = "p1"
        put(self.dir, "family_calendar.json", data)
        self.send(vevent("p1", "20270106T180000"), method="CANCEL")
        self.send(vevent("p1", "20270107T180000"))
        self.assertEqual([t for _, t in self.days()], ["By hand", "Practice"])

    def test_skipped_and_moved_days(self):
        weekly = vevent("p2", "20270104T180000", WEEKLY, "EXDATE" + CT + "20270111T180000")
        moved = vevent("p2", "20270119T170000", "RECURRENCE-ID" + CT + "20270118T180000", title="Practice (moved)")
        want = [("01-04T18:00", "Practice"), ("01-19T17:00", "Practice (moved)"), ("01-25T18:00", "Practice")]
        for order in ((weekly, moved), (moved, weekly)):
            put(self.dir, "family_calendar.json", {})
            self.assertEqual(self.send(*order), "added")
            self.assertEqual(self.days(), want)
            self.assertEqual(self.send(*order), "updated")  # forwarded again
            self.assertEqual(self.days(), want)
        self.assertIn("EXDATE;TZID=America/Chicago:20270111T180000", self.s.family_ics())
        # one more day is called off, in the way Google and Outlook each write it
        self.assertEqual(self.send(vevent("p2", "20270125T180000", "RECURRENCE-ID:20270126T000000Z", "STATUS:CANCELLED"), method="CANCEL"), "removed")
        self.assertEqual(self.days(), want[:2])
        self.assertIn('"Practice" (Jan 25)', self.log()[0]["result"])
        # the moved day moves again, then it's called off too
        self.assertEqual(self.send(moved.replace("20270119T1", "20270120T1")), "updated")
        self.assertEqual(self.days(), [want[0], ("01-20T17:00", "Practice (moved)")])
        self.assertEqual(self.send(vevent("p2", "20270118T180000", "RECURRENCE-ID" + CT + "20270118T180000"), method="CANCEL"), "removed")
        self.assertEqual(self.days(), want[:1])
        self.assertEqual(self.send(weekly), "updated")  # the first invite again doesn't bring them back
        self.assertEqual(self.days(), want[:1])
        self.assertEqual(self.send(weekly, method="CANCEL"), "removed")
        self.assertEqual(self.family()["events"], [])

    def test_a_moved_day_before_the_whole_event(self):
        moved = vevent("p2", "20270119T170000", "RECURRENCE-ID" + CT + "20270118T180000", title="Moved")
        self.assertEqual(self.send(moved), "added")  # invited to just this one
        self.assertEqual(self.days(), [("01-19T17:00", "Moved")])
        self.send(vevent("p2", "20270104T180000", WEEKLY))
        self.assertEqual([d for d, _ in self.days()], ["01-04T18:00", "01-11T18:00", "01-19T17:00", "01-25T18:00"])

    def test_the_whole_event_gets_a_new_time(self):
        self.send(vevent("p2", "20270104T180000", WEEKLY), vevent("p2", "20270119T170000", "RECURRENCE-ID" + CT + "20270118T180000"))
        e = self.family()["events"][0]
        self.s.save_override({"key": "Our Family|%s|2027-01-11T18:00:00-06:00" % e["id"], "color": "#ff0000"})
        self.assertEqual(self.send(vevent("p2", "20270105T193000", WEEKLY, "SEQUENCE:1")), "updated")
        self.assertEqual([d for d, _ in self.days()], ["01-05T19:30", "01-12T19:30", "01-19T19:30", "01-26T19:30"])
        self.assertEqual(list(get(self.dir, "overrides.json")), ["Our Family|%s|2027-01-12T19:30:00-06:00" % e["id"]])

    def test_all_day_events(self):
        day = invite(vevent("a1", "20270104T000000", "RRULE:FREQ=WEEKLY;COUNT=3", "EXDATE;VALUE=DATE:20270111")).replace(";TZID=America/Chicago", ";VALUE=DATE").replace("T000000", "").replace("T010000", "")
        self.assertEqual(self.take("Trash day", ics=day), "added")
        self.assertEqual(self.shown(), [("2027-01-04", "Practice"), ("2027-01-18", "Practice")])
        self.assertIn("EXDATE;VALUE=DATE:20270111", self.s.family_ics())
        off = invite("BEGIN:VEVENT\r\nUID:a1\r\nRECURRENCE-ID;VALUE=DATE:20270118\r\nEND:VEVENT\r\n", method="CANCEL")
        self.assertEqual(self.take("Trash day", ics=off), "removed")
        self.assertEqual(self.shown(), [("2027-01-04", "Practice")])

    def test_a_day_skipped_without_its_time(self):
        self.send(vevent("p2", "20270104T180000", WEEKLY, "EXDATE;VALUE=DATE:20270111"))
        self.assertEqual([d for d, _ in self.days()], ["01-04T18:00", "01-18T18:00", "01-25T18:00"])

    def test_never_guesses_from_the_text_around_an_invite(self):
        for ics in (invite("BEGIN:VEVENT\r\nUID:x\r\nEND:VEVENT\r\n"), invite(vevent("x", "20270106T180000"), vevent("y", "00010101T000000", zone=";TZID=Asia/Tokyo")), "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n", "garbage"):
            self.assertEqual(self.take("Meeting January 30", "January 30 at 3 PM", ics=ics), "no-date")
            self.assertIn("invite couldn't be read", self.log()[0]["result"])
        self.assertEqual(self.send(vevent("p1", "20270106T180000"), method="REPLY", subject="Accepted: Practice"), "nothing")
        self.assertEqual((self.family()["events"], self.log()[0]["status"]), ([], "done"))

    def test_one_impossible_event_does_not_hide_the_family_calendar(self):
        self.send(vevent("p1", "20270106T180000"))
        data = self.family()
        for rrule in ({}, {"rrule": "FREQ=YEARLY"}):
            data["events"].append(dict(data["events"][0], id="bad%d" % len(rrule), start="0001-01-01T00:00:00+09:00", end="0001-01-01T01:00:00+09:00", **rrule))
        put(self.dir, "family_calendar.json", data)
        self.assertEqual(self.days(), [("01-06T18:00", "Practice")])

    def test_a_private_invite_that_was_emailed_shows_its_title(self):
        self.send(vevent("p1", "20270106T180000", "CLASS:PRIVATE", title="Gift shopping"))
        got = self.s.get_calendar_events(dict(self.cfg, calendars=SETUP["calendars"][:1]), date(2027, 1, 1), date(2027, 2, 1))[0]
        self.assertEqual([e["title"] for e in got], ["Gift shopping"])

    def test_readable_by_the_version_before(self):
        self.send(vevent("p2", "20270104T180000", WEEKLY, "EXDATE" + CT + "20270111T180000"), vevent("p2", "20270119T170000", "RECURRENCE-ID" + CT + "20270118T180000"))
        for e in self.family()["events"]:  # what 1.4.2 looks at
            self.assertEqual([type(e[k]) for k in ("id", "title", "start", "end", "person", "allDay")], [str] * 5 + [bool])
        exported = self.s.export_settings()
        self.assertEqual(self.s.check_export(exported)["family_calendar.json"], self.family())


class DateReader(base.Case):
    NOW = datetime(2026, 12, 28, 10)  # a Monday

    def read(self, subject, body=""):
        got = self.s.parse_event_text(subject, body, self.NOW.astimezone())
        if not got:
            return None
        e = got[0]
        if e["allDay"]:
            last = e["end"] - timedelta(days=1)
            return e["start"].isoformat() + ("" if last == e["start"] else " to " + last.isoformat())
        same_day = e["start"].date() == e["end"].date()
        return e["start"].strftime("%Y-%m-%d %H:%M") + e["end"].strftime("-%H:%M" if same_day else " to %Y-%m-%d %H:%M")

    def table(self, rows):
        wrong = [(text, want, got) for text, want in rows for got in [self.read(*(text if isinstance(text, tuple) else ("Note", text)))] if got != want]
        self.assertEqual(wrong, [])

    def test_known_misreads(self):
        self.table((
            ("Grades 3-5, January 14, 6-8 pm", "2027-01-14 18:00-20:00"),
            ("Ages 5-12. January 14, 6:00 PM - 8:00 PM", "2027-01-14 18:00-20:00"),
            (("Dinner with Omar 7 pm Friday",), "2027-01-01 19:00-20:00"),
            (("Up to 4 may attend",), None),
            ("Up to 4 may attend. The tour is Saturday January 23 at 11 AM.", "2027-01-23 11:00-12:00"),
            (("Kids eat 1/2 price",), None),
            ("Kids eat 1/2 price! Join us January 27 at 5pm.", "2027-01-27 17:00-18:00"),
            ("1/2 day of school, then the fair on 1/15", "2027-01-15"),
            ("Permission slips due January 6. Field trip January 15", "2027-01-15"),
            ("Permission slips are due by Wednesday, January 6. The field trip to the zoo is on January 15 from 8:30 AM to 2:00 PM.", "2027-01-15 08:30-14:00"),
            ("RSVP by January 5 for the party on January 9 at 4pm", "2027-01-09 16:00-17:00"),
            ("Jan 6 - Forms due\nJan 15 - Field trip", "2027-01-15"),
            ("Party January 9, money due January 5", "2027-01-09"),
            ("Library books are due January 6", "2027-01-06"),  # the only day there is
            (("Re: Dinner", "Friday at 7 works for us!\n\nOn Sun, Dec 27, 2026 at 8:02 PM Ana <ana@example.com> wrote:\n> Dinner Friday?"), "2027-01-01 19:00-20:00"),
            (("Re: Dinner", "Saturday at 6\n\nOn Sun, Dec 27, 2026 at 8:02 PM Ana with a long name\n<ana@example.com>\nwrote:\n> When?"), "2027-01-02 18:00-19:00"),
            ("New Year's Eve party December 31, 9 PM - 1 AM", "2026-12-31 21:00 to 2027-01-01 01:00"),
            ("January 16, 8 pm to midnight", "2027-01-16 20:00 to 2027-01-17 00:00"),
            ("Thursday, January 21, 6:00 PM \u2014 8:00 PM, Room 12", "2027-01-21 18:00-20:00"),
            ("Thursday, January 21, 6:00 PM \u2013 8:00 PM", "2027-01-21 18:00-20:00"),
            ("January 29 \u2014 February 2", "2027-01-29 to 2027-02-02"),
            ("Webinar: January 13, 2027, 1:00 PM ET", "2027-01-13 12:00-13:00"),
            ("Jan 13 at 9:00am PST", "2027-01-13 11:00-12:00"),
            ("Call January 13, 1-2:30 pm MT", "2027-01-13 14:00-15:30"),
            ("Call January 13, 11 PM Pacific Time", "2027-01-14 01:00-02:00"),
            ("Call July 14 at 3 PM CT", "2027-07-14 15:00-16:00"),
            ("Call July 14, 3 PM EST - 4 PM EST", "2027-07-14 14:00-15:00"),
            ("Dinner January 13, 7 PM Pacific Grill", "2027-01-13 19:00-20:00"),
            ("Winter camp 1/4-1/8, 9am-3pm", "2027-01-04 to 2027-01-08"),
            ("Away 12/30 - 1/3", "2026-12-30 to 2027-01-03"),
            ("Check-in 28/01/2027, check-out 31/01/2027", "2027-01-28"),
            ("Check-in 05/02/2027, check-out 28/02/2027", "2027-02-05"),
            ("Open 24/7", None),
            ("Dinner next Tuesday at 7pm?", "2027-01-05 19:00-20:00"),
            ("Dinner next Friday", "2027-01-08"),
            ("Dinner next Monday", "2027-01-04"),
            ("January 14 - 6:30 pm", "2027-01-14 18:30-19:30"),
        ))

    def test_still_right(self):
        forwarded = "---------- Forwarded message ---------\nFrom: %s\nDate: Mon, Dec 21, 2026 at 9:14 AM\nSubject: %s\nTo: Alex <alex@example.com>\n\n"
        self.table((
            (("Fwd: You're invited", "When: Saturday, January 9, 2027 at 2:00 PM - 4:00 PM\nWhere: 12 Oak St"), "2027-01-09 14:00-16:00"),
            ("The recital is on January 14 at 6:30pm in the gym.", "2027-01-14 18:30-19:30"),
            ("Your appointment is on 1/12/27 at 9:15 AM with Dr. Lee.", "2027-01-12 09:15-10:15"),
            ("Playdate 1/16 from 10-11:30am at the park", "2027-01-16 10:00-11:30"),
            ("Lunch with Grandma on Jan 10 at noon", "2027-01-10 12:00-13:00"),
            ("Birthday party Saturday January 16, noon to 3pm", "2027-01-16 12:00-15:00"),
            ("Your stay: January 29 - February 2, 2027", "2027-01-29 to 2027-02-02"),
            ("We're away December 30 - January 3", "2026-12-30 to 2027-01-03"),
            ("January 14-16", "2027-01-14 to 2027-01-16"),
            ((("Fwd: Your reservation"), forwarded % ("Tables <no-reply@example.com>", "Your reservation") + "Table for 4 on Friday, January 8, 2027 at 7:15 pm\nConfirmation #2345"), "2027-01-08 19:15-20:15"),
            ("The Grill\nFri, Jan 8\n7:15 PM\n4 guests\nCancel by 1/7 at 5pm", "2027-01-08 19:15-20:15"),
            ("Reminder: early dismissal at 12:45 on Friday, January 15.", "2027-01-15 12:45-13:45"),
            ("Jan 4 - School resumes\nJan 18 - No school\nJan 22 - Book fair", "2027-01-04"),
            ("Practice moves to Tuesday 1/5 at 5:30", "2027-01-05 17:30-18:30"),
            ("Can you get Sam tomorrow at 3:15?", "2026-12-29 15:15-16:15"),
            ("Game on Saturday at 10am, field 3", "2027-01-02 10:00-11:00"),
            ("Lunch this Thursday at 12:30", "2026-12-31 12:30-13:30"),
            ("Trash day is Monday", "2026-12-28"),
            ("Depart Fri, Jan 15 7:40 AM\nArrive Fri, Jan 15 8:55 AM", "2027-01-15 07:40-08:40"),
            ("Tryouts January 11 & 12 at 6pm", "2027-01-11 18:00-19:00"),
            ("Date: Thursday, 14 January 2027\nTime: 18:30 - 20:00", "2027-01-14 18:30-20:00"),
            (("Fwd: PTA meeting 1/19 6:30 pm", "See you there!"), "2027-01-19 18:30-19:30"),
            ("Dinner tonight at 6", "2026-12-28 18:00-19:00"),
            ("Workshop January 30, 9:00-5:00", "2027-01-30 09:00-17:00"),
            ("Show on 14 January 6-8 pm", "2027-01-14 18:00-20:00"),
            ("Party on the 5th of May", "2027-05-05"),
            ("Party 5 May at 3pm", "2027-05-05 15:00-16:00"),
            ("Party 5 may at 3pm", "2027-05-05 15:00-16:00"),
            ("Party may 5 at 3pm", "2027-05-05 15:00-16:00"),
            ("Class January 14, 11-1 pm", "2027-01-14 11:00-13:00"),
            ("Class January 14 @ 4", "2027-01-14 16:00-17:00"),
            ("What: Swim meet\nWhen: Jan. 23rd, 8 a.m.\nLocation: City pool", "2027-01-23 08:00-09:00"),
            ("Reunion June 5th, 2027", "2027-06-05"),
            ("Game 1/9", "2027-01-09"),
            ("Meeting 2027-01-20 at 14:00", "2027-01-20 14:00-15:00"),
            ("Sept. 3 at 7 p.m.", "2027-09-03 19:00-20:00"),
            ("Sleepover Friday 1/8/2027", "2027-01-08"),
            ("Thanks for the lovely gift!", None),
            ("Call me at 5", None),
            ("Doors open January 14 at 18:00", "2027-01-14 18:00-19:00"),
            ("Concert Mar 6 to Mar 8", "2027-03-06 to 2027-03-08"),
            ("November 20 dinner at 6:30 PM", "2026-11-20 18:30-19:30"),  # up to two months ago is still this year
        ))
        e = self.s.parse_event_text("Fwd: x", "What: Swim meet\nWhen: Jan. 23rd, 8 a.m.\nLocation: City pool", self.NOW.astimezone())[0]
        self.assertEqual((e["title"], e["location"]), ("Swim meet", "City pool"))

    def test_a_time_zone_needs_its_data(self):
        with mock.patch.object(self.s, "ZoneInfo", None):
            self.assertEqual(self.read("Note", "January 13, 1:00 PM ET"), "2027-01-13 13:00-14:00")


class Renames(MailCase):
    def setUp(self):
        super().setUp()
        put(self.dir, "config.json", dict(self.cfg, extra="kept", filters=SETUP["filters"] + [{"name": "School", "color": "", "emoji": "", "later": 1}],
                                          people=[dict(p, later=2) for p in SETUP["people"]], calendars=SETUP["calendars"] + [
                                              {"name": "Sam Work", "color": "#222222", "ics": "http://127.0.0.1:1/sam.ics", "person": "Sam", "later": 3}]))
        put(self.dir, "family_calendar.json", {"events": [dict(base.FAMILY["events"][0], id=i, person=p) for i, p in (("aaaaaa", "Alex"), ("bbbbbb", "Sam"), ("cccccc", "Everyone"), ("dddddd", "Pat"))],
                                               "inbox_log": [{"id": "ffffff", "status": "review", "person": "Sam", "subject": "x"}], "later": 4})
        put(self.dir, "overrides.json", {"Our Family|bbbbbb": {"color": "#ff0000"}, "Alex Work|u1|2026-07-06": {"hidden": True, "title": "T"}, "Alex Work|u1": {"filters": ["Trips", "School"]},
                                         "Sam Work|u1": {"emoji": "x"}, "card|note": {"color": "#00ff00"}, "Old|u1": {"filters": ["Gone"]}})
        put(self.dir, "board.json", dict(base.BOARD, countdown={"mode": "filter", "filter": "Trips", "label": ""}, later=5))
        self.s.give_ids(self.s.load_config())

    def page(self):
        """What the Settings page has loaded, and sends back."""
        return self.s.setup_view(self.s.load_config())

    def everything(self):
        return {f: get(self.dir, f) for f in ("config.json", "family_calendar.json", "overrides.json", "board.json")}

    def who(self):
        return [e["person"] for e in self.family()["events"]]

    def test_ids_are_given_once_after_a_backup(self):
        cfg = get(self.dir, "config.json")
        ids = [x["id"] for kind in ("people", "calendars", "filters") for x in cfg[kind]]
        self.assertEqual((len(set(ids)), cfg["extra"], get(self.dir, "config.backup.json")), (7, "kept", cfg))
        self.assertEqual([p.get("later") for p in cfg["people"]], [2, 2])
        backups = os.listdir(self.s.BACKUP_DIR)
        self.assertEqual(len(backups), 1)
        self.s.give_ids(self.s.load_config())
        self.assertEqual((os.listdir(self.s.BACKUP_DIR), get(self.dir, "config.json")), (backups, cfg))
        blank = get(base.REPO, "config.json")
        self.assertEqual(self.s.give_ids(json.loads(json.dumps(blank))), blank)  # the wizard isn't done yet
        put(self.dir, "config.json", SETUP)
        with mock.patch.object(self.s, "backup_now", side_effect=OSError(28, "No space left on device")):
            self.assertEqual(self.s.give_ids(self.s.load_config()), SETUP)  # never without the backup, and never stops the start

    def test_saving_without_changes_changes_nothing(self):
        before = self.everything()
        for _ in range(2):
            self.assertEqual(self.s.save_setup(self.page())[1], [])
            self.s.save_people(self.s.get_people(self.s.load_config()), ["chris@example.com"])
        after = self.everything()
        self.assertEqual({k: v for k, v in after["config.json"].items() if k in ("people", "calendars", "filters", "extra", "hue")},
                         {k: v for k, v in before["config.json"].items() if k in ("people", "calendars", "filters", "extra", "hue")})
        self.assertEqual([after[f] for f in list(after)[1:]], [before[f] for f in list(before)[1:]])

    def test_new_names_go_everywhere(self):
        page = self.page()
        page["people"][1]["name"] = page["calendars"][2]["person"] = "Samantha"
        page["calendars"][0]["name"], page["calendars"][1]["name"] = "Home", "Office"
        page["filters"][0]["name"] = "Travel"
        self.assertEqual(self.s.save_setup(page)[1], [])
        now = self.everything()
        self.assertEqual(self.who(), ["Alex", "Samantha", "Everyone", "Pat"])
        self.assertEqual(self.log()[0]["person"], "Samantha")
        self.assertEqual([c.get("person") for c in now["config.json"]["calendars"]], [None, "Alex", "Samantha"])
        self.assertEqual(now["overrides.json"], {"Home|bbbbbb": {"color": "#ff0000"}, "Office|u1|2026-07-06": {"hidden": True, "title": "T"}, "Office|u1": {"filters": ["Travel", "School"]},
                                                 "Sam Work|u1": {"emoji": "x"}, "card|note": {"color": "#00ff00"}, "Old|u1": {"filters": ["Gone"]}})
        self.assertEqual((now["board.json"]["countdown"]["filter"], now["board.json"]["later"], now["board.json"]["note"]["text"]), ("Travel", 5, "Milk"))
        self.assertEqual([x.get("later") for kind in ("people", "calendars", "filters") for x in now["config.json"][kind]], [2, 2, None, None, 3, None, 1])

    def test_two_that_trade_names(self):
        page = self.page()
        for kind, a, b in (("people", 0, 1), ("calendars", 1, 2), ("filters", 0, 1)):
            x, y = page[kind][a], page[kind][b]
            x["name"], y["name"] = y["name"], x["name"]
        page["calendars"][1]["person"], page["calendars"][2]["person"] = "Sam", "Alex"  # as the page sends it: still the same two people
        self.assertEqual(self.s.save_setup(page)[1], [])
        now = self.everything()
        self.assertEqual(self.who(), ["Sam", "Alex", "Everyone", "Pat"])
        self.assertEqual({k: v for k, v in now["overrides.json"].items() if k[:3] in ("Ale", "Sam")},
                         {"Sam Work|u1|2026-07-06": {"hidden": True, "title": "T"}, "Sam Work|u1": {"filters": ["School", "Trips"]}, "Alex Work|u1": {"emoji": "x"}})
        self.assertEqual(now["board.json"]["countdown"]["filter"], "School")
        # and the people editor in the Inbox, which doesn't send the calendars
        people = self.s.get_people(self.s.load_config())
        people[0]["name"], people[1]["name"] = people[1]["name"], people[0]["name"]
        saved = self.s.save_people(people, [])
        self.assertEqual((self.who(), [c.get("person") for c in saved["calendars"]]), (["Alex", "Sam", "Everyone", "Pat"], [None, "Alex", "Sam"]))

    def test_a_page_from_before_there_were_ids(self):
        page = self.page()
        ids = {kind: [x.pop("id") for x in page[kind]] for kind in ("people", "calendars", "filters")}
        page["calendars"][0]["name"], page["calendars"][1]["name"] = "Home", "Office"
        saved = self.s.save_setup(page)[0]
        self.assertEqual({kind: [x["id"] for x in saved[kind]] for kind in ids}, ids)
        self.assertIn("Office|u1", get(self.dir, "overrides.json"))
        self.assertIn("Home|bbbbbb", get(self.dir, "overrides.json"))

    def test_removing_and_adding(self):
        page = self.page()
        gone = page["people"].pop(1)
        page["people"].append({"id": "new1", "name": "Chris", "color": "#333333", "emails": []})
        page["calendars"][2]["person"] = "Chris"
        page["calendars"].append({"name": "Alex Work", "ics": "http://127.0.0.1:1/more.ics"})
        saved = self.s.save_setup(page)[0]
        self.assertEqual(self.who(), ["Alex", "Sam", "Everyone", "Pat"])  # past events keep the name
        self.assertNotIn(saved["people"][1]["id"], ("new1", gone["id"], None))
        self.assertEqual((saved["calendars"][2]["person"], len({c["id"] for c in saved["calendars"]})), ("Chris", 4))
        # two calendars with one name: the settings of either are never lost
        page = self.page()
        page["calendars"][3]["name"] = "Office"
        self.s.save_setup(page)
        self.assertTrue({"Alex Work|u1", "Office|u1"} <= set(get(self.dir, "overrides.json")))

    def test_all_or_nothing(self):
        before, page = self.everything(), self.page()
        page["people"][0]["name"], page["calendars"][1]["name"], page["filters"][0]["name"] = "Lex", "Office", "Travel"
        real = self.s.write_json
        for broken in ("overrides.json", "board.json", "config.json"):
            def write(path, *a, **k):
                if os.path.basename(path) == broken:
                    raise OSError(28, "No space left on device")
                return real(path, *a, **k)
            with mock.patch.object(self.s, "write_json", write):
                self.assertEqual(self.s.save_setup(json.loads(json.dumps(page))), (None, ["Couldn't save. This device's storage may be full."]))
            self.assertEqual(self.everything(), before, broken)
        self.assertEqual(self.s.save_setup(page)[1], [])
        self.assertEqual(self.who()[0], "Lex")


class Spanish(base.Case):
    def test_new_messages(self):
        with open(os.path.join(base.REPO, "js", "i18n.js"), encoding="utf-8") as f:
            words = f.read()
        for text in ("Time zone data is missing", "The calendar service sent an empty answer.", "The link opened a web page, not a calendar.", "Only part of the calendar arrived.",
                     "This calendar is too large.", "Its security certificate couldn't be verified.", "This device's storage is full.",
                     "The mail server couldn't be verified", "An email couldn't be saved", "Couldn't save. This device's storage may be full.", "Sender not confirmed", "Anyone not listed here is ignored.",
                     "Show private events as Busy") + tuple(self.s.HEALTH_HINTS.values()):
            self.assertTrue(json.dumps(text, ensure_ascii=False) + ":" in words, text)


if __name__ == "__main__":
    unittest.main()
