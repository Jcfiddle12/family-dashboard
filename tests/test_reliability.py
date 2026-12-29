"""Tests for calendars, emails, the date reader, renames and saving. Standard library only, no internet needed.
Run from the repo folder:  python3 -m unittest discover tests"""
import json
import os
import sys
import threading
import time
import unittest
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


if __name__ == "__main__":
    unittest.main()
