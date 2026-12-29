"""Tests for calendars, emails, the date reader, renames and saving. Standard library only, no internet needed.
Run from the repo folder:  python3 -m unittest discover tests"""
import gzip
import http.server
import json
import os
import random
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

    def refresh(self):
        """Waits for the refresh that runs in the background."""
        with self.s._ics_lock:
            old = self.s._ics_cache.get(self.link)
            if old:
                self.s._ics_cache[self.link] = (time.time() - 200,) + old[1:]
        before = len(self.asked)
        self.show()
        for _ in range(500):
            if len(self.asked) > before and not self.s._ics_refreshing:
                break
            time.sleep(0.01)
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
        self.refresh()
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
        for _ in range(500):
            if len(self.asked) > before and not self.s._ics_refreshing:
                break
            time.sleep(0.01)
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


class Spanish(base.Case):
    def test_new_messages(self):
        with open(os.path.join(base.REPO, "js", "i18n.js"), encoding="utf-8") as f:
            words = f.read()
        for text in ("Time zone data is missing", "The calendar service sent an empty answer.", "The link opened a web page, not a calendar.", "Only part of the calendar arrived.",
                     "This calendar is too large.", "Its security certificate couldn't be verified.") + tuple(self.s.HEALTH_HINTS.values()):
            self.assertTrue(json.dumps(text, ensure_ascii=False) + ":" in words, text)


if __name__ == "__main__":
    unittest.main()
