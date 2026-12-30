"""
Family Dashboard server

Serves the dashboard and its settings page, and everything they show or change under /api/:
  calendars (iCal feeds and the Family calendar), planes overhead, weather, lights, the email inbox,
  settings, and updates and backups. Everything it keeps is a file next to this one.

Standard library only. Run:  python server.py
Then open http://localhost:8765 (it opens automatically by default).
"""

import contextlib
import copy
import functools
import gzip
import hashlib
import hmac
import http.client
import io
import json
import math
import os
import re
import secrets
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone, tzinfo
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

try:
    from zoneinfo import ZoneInfo
except ImportError:  # very old Python
    ZoneInfo = None

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
CONFIG_COPY = os.path.join(HERE, "config.backup.json")  # always the same as config.json, in case that one is lost
APP_VERSION = "1.4.3"
BUILD_CHANNEL = "dev"  # "dev" or "live"; make_release.py sets it for the branch it builds
USER_AGENT = "FamilyDashboard/%s (personal home display)" % APP_VERSION


_config_lock = threading.RLock()  # held from reading config.json until the change to it is saved


def load_config():
    return read_data(CONFIG_PATH)


def changes_config(fn):
    """For everything that loads the settings, changes them and saves them: one at a time, or one change
    undoes the other. When data files are locked too, this lock comes first."""
    @functools.wraps(fn)
    def locked(*args, **kwargs):
        with _config_lock:
            return fn(*args, **kwargs)
    return locked


HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}\Z")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def read_json(path, default=None):
    """Reads a data file. A missing or damaged file gives the default instead."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_file(path, text):
    """Writes through a temporary file, so a power cut never leaves half a file. Each write has a
    temporary file of its own, so two at the same moment don't end up mixed together."""
    tmp = "%s.%s.tmp" % (path, uuid.uuid4().hex[:8])
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())  # on the disk before it takes the old file's place
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def write_json(path, data, indent=1):
    write_file(path, json.dumps(data, indent=indent) + "\n")


def tidy_temp_files():
    """A power cut in the middle of a write leaves its temporary file behind."""
    for folder in (HERE, CACHE_DIR):
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            if re.search(r"\.[0-9a-f]{8}\.tmp$", name):
                try:
                    os.remove(os.path.join(folder, name))
                except OSError:
                    pass


# What the family typed in. A damaged file is never treated as an empty one: the next save would
# write over everything. It is set aside and the newest good backup takes its place.
DATA_LABELS = {"config.json": "Settings", "family_calendar.json": "Family calendar",
               "overrides.json": "Colors and hidden events", "board.json": "Widgets"}
_recover_lock = threading.Lock()


def _read_dict(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("not a data file")
    return data


def read_data(path):
    """Reads one of the DATA_LABELS files. A missing one is empty. If the disk can't be read right
    now this raises, so nothing gets saved over a file that may be fine."""
    try:
        return _read_dict(path)
    except FileNotFoundError:
        return recover_data(path) if path == CONFIG_PATH else {}
    except ValueError:
        return recover_data(path)


def good_copy(name, wanted=lambda data: True):
    """The newest backup of a data file that still reads: (data, when it was saved) or (None, None)."""
    import zipfile
    copies = [os.path.join(BACKUP_DIR, b["name"]) for b in list_backups()]
    if name == "config.json":
        copies.append(CONFIG_COPY)
    for p in sorted((c for c in copies if os.path.exists(c)), key=os.path.getmtime, reverse=True):
        try:
            if p == CONFIG_COPY:
                data = _read_dict(p)
            else:
                with zipfile.ZipFile(p) as z:
                    data = json.loads(z.read(name).decode("utf-8"))
            if isinstance(data, dict) and wanted(data):
                return data, datetime.fromtimestamp(os.path.getmtime(p))
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            continue
    return None, None


def recover_data(path):
    name = os.path.basename(path)
    with _recover_lock:
        missing = not os.path.exists(path)
        try:
            return _read_dict(path)  # another request already put it right
        except (FileNotFoundError, ValueError):
            pass
        if not missing:
            aside = "%s.damaged-%s.json" % (path[:-5], datetime.now().strftime("%Y%m%d-%H%M%S"))
            shutil.copyfile(path, aside)
        data, saved = good_copy(name)
        write_json(path, data or {}, indent=2)
        label = DATA_LABELS[name]
        if data is not None:
            health_set("data:" + name, label + " restored from a backup", "Backup from " + saved.strftime("%Y-%m-%d %H:%M"), "data")
            _log("%s couldn't be read, so the backup from %s was put back" % (name, saved.strftime("%Y-%m-%d %H:%M")))
        elif not missing:
            health_set("data:" + name, label + " file was damaged", "", "data-lost")
            _log("%s couldn't be read and there was no backup to use" % name)
        return data or {}


def check_settings_file():
    """Unzipping a new version over the app folder puts a blank config.json over the family's own.
    At startup, blank settings are replaced with the family's last good ones."""
    cfg = load_config()
    if cfg.get("setup_complete"):
        if not os.path.exists(CONFIG_COPY) or read_json(CONFIG_COPY) != cfg:
            write_json(CONFIG_COPY, cfg, indent=2)
        return cfg
    data, saved = good_copy("config.json", lambda c: c.get("setup_complete"))
    if data is None:
        return cfg
    write_json(CONFIG_PATH, data, indent=2)
    health_set("data:config.json", "Settings restored from a backup", "Backup from " + saved.strftime("%Y-%m-%d %H:%M"), "data")
    _log("Settings were blank, so the ones from %s were put back" % saved.strftime("%Y-%m-%d %H:%M"))
    return data


MAX_DOWNLOAD = 30_000_000  # bytes; a calendar or an update is far smaller


def http_get(url, timeout=10, data=None, fresh=False):
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if fresh:
        # ask for the newest copy, not one kept somewhere in between
        headers["Cache-Control"] = "no-cache"
        headers["Pragma"] = "no-cache"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        size, parts = getattr(r, "length", None), []
        if size is not None and size <= MAX_DOWNLOAD:
            return r.read()  # raises if it stops halfway
        left = MAX_DOWNLOAD if size is None else 0  # some services don't say how much is coming
        while left > 0:
            part = r.read(min(left, 65536))
            if not part:
                return b"".join(parts)
            parts.append(part)
            left -= len(part)
    raise ValueError("The answer was too big, so it wasn't used.")


# ---------------------------------------------------------------------------
# Calendar (ICS) parsing with recurring event support
# ---------------------------------------------------------------------------

class LocalZone(tzinfo):
    """This device's own time zone, with its daylight saving changes. datetime.astimezone() only
    remembers one moment's offset, which moves repeating events by an hour when the clocks change."""

    def _at(self, stamp):
        try:
            return time.localtime(stamp)
        except (OSError, OverflowError, ValueError):  # before 1970 on Windows
            return None

    def _local(self, dt):
        try:
            return self._at(dt.replace(tzinfo=None).timestamp())
        except (OSError, OverflowError, ValueError):
            return None

    def utcoffset(self, dt):
        lt = self._local(dt) if dt is not None else None
        return timedelta(seconds=lt.tm_gmtoff if lt else -time.timezone)

    def dst(self, dt):
        lt = self._local(dt) if dt is not None else None
        return timedelta(hours=1) if lt and lt.tm_isdst > 0 else timedelta(0)

    def tzname(self, dt):
        lt = self._local(dt) if dt is not None else None
        return lt.tm_zone if lt else time.tzname[0]

    def fromutc(self, dt):
        lt = self._at((dt.replace(tzinfo=None) - datetime(1970, 1, 1)).total_seconds())
        offset = timedelta(seconds=lt.tm_gmtoff if lt else -time.timezone)
        out = dt + offset
        return out if out.utcoffset() == offset else out.replace(fold=1)


LOCAL = LocalZone()

# Outlook names time zones the Windows way. From Unicode CLDR, windowsZones.xml.
WINDOWS_ZONES = {
    "AUS Central Standard Time": "Australia/Darwin", "AUS Eastern Standard Time": "Australia/Sydney", "Afghanistan Standard Time": "Asia/Kabul",
    "Alaskan Standard Time": "America/Anchorage", "Alberta Standard Time": "America/Edmonton", "Aleutian Standard Time": "America/Adak",
    "Altai Standard Time": "Asia/Barnaul", "Arab Standard Time": "Asia/Riyadh", "Arabian Standard Time": "Asia/Dubai",
    "Arabic Standard Time": "Asia/Baghdad", "Argentina Standard Time": "America/Argentina/Buenos_Aires",
    "Astrakhan Standard Time": "Europe/Astrakhan", "Atlantic Standard Time": "America/Halifax", "Aus Central W. Standard Time": "Australia/Eucla",
    "Azerbaijan Standard Time": "Asia/Baku", "Azores Standard Time": "Atlantic/Azores", "Bahia Standard Time": "America/Bahia",
    "Bangladesh Standard Time": "Asia/Dhaka", "Belarus Standard Time": "Europe/Minsk", "Bougainville Standard Time": "Pacific/Bougainville",
    "British Columbia Standard Time": "America/Vancouver", "Canada Central Standard Time": "America/Regina",
    "Cape Verde Standard Time": "Atlantic/Cape_Verde", "Caucasus Standard Time": "Asia/Yerevan", "Cen. Australia Standard Time": "Australia/Adelaide",
    "Central America Standard Time": "America/Guatemala", "Central Asia Standard Time": "Asia/Bishkek",
    "Central Brazilian Standard Time": "America/Cuiaba", "Central Europe Standard Time": "Europe/Budapest",
    "Central European Standard Time": "Europe/Warsaw", "Central Pacific Standard Time": "Pacific/Guadalcanal",
    "Central Standard Time": "America/Chicago", "Central Standard Time (Mexico)": "America/Mexico_City",
    "Chatham Islands Standard Time": "Pacific/Chatham", "China Standard Time": "Asia/Shanghai", "Cuba Standard Time": "America/Havana",
    "Dateline Standard Time": "Etc/GMT+12", "E. Africa Standard Time": "Africa/Nairobi", "E. Australia Standard Time": "Australia/Brisbane",
    "E. Europe Standard Time": "Europe/Chisinau", "E. South America Standard Time": "America/Sao_Paulo",
    "Easter Island Standard Time": "Pacific/Easter", "Eastern Standard Time": "America/New_York", "Eastern Standard Time (Mexico)": "America/Cancun",
    "Egypt Standard Time": "Africa/Cairo", "Ekaterinburg Standard Time": "Asia/Yekaterinburg", "FLE Standard Time": "Europe/Helsinki",
    "Fiji Standard Time": "Pacific/Fiji", "GMT Standard Time": "Europe/London", "GTB Standard Time": "Europe/Bucharest",
    "Georgian Standard Time": "Asia/Tbilisi", "Greenland Standard Time": "America/Nuuk", "Greenwich Standard Time": "Atlantic/Reykjavik",
    "Haiti Standard Time": "America/Port-au-Prince", "Hawaiian Standard Time": "Pacific/Honolulu", "India Standard Time": "Asia/Kolkata",
    "Iran Standard Time": "Asia/Tehran", "Israel Standard Time": "Asia/Jerusalem", "Jordan Standard Time": "Asia/Amman",
    "Kaliningrad Standard Time": "Europe/Kaliningrad", "Korea Standard Time": "Asia/Seoul", "Libya Standard Time": "Africa/Tripoli",
    "Line Islands Standard Time": "Pacific/Kiritimati", "Lord Howe Standard Time": "Australia/Lord_Howe", "Magadan Standard Time": "Asia/Magadan",
    "Magallanes Standard Time": "America/Punta_Arenas", "Manitoba Standard Time": "America/Winnipeg", "Marquesas Standard Time": "Pacific/Marquesas",
    "Mauritius Standard Time": "Indian/Mauritius", "Middle East Standard Time": "Asia/Beirut", "Montevideo Standard Time": "America/Montevideo",
    "Morocco Standard Time": "Africa/Casablanca", "Mountain Standard Time": "America/Denver", "Mountain Standard Time (Mexico)": "America/Mazatlan",
    "Myanmar Standard Time": "Asia/Yangon", "N. Central Asia Standard Time": "Asia/Novosibirsk", "Namibia Standard Time": "Africa/Windhoek",
    "Nepal Standard Time": "Asia/Kathmandu", "New Zealand Standard Time": "Pacific/Auckland", "Newfoundland Standard Time": "America/St_Johns",
    "Norfolk Standard Time": "Pacific/Norfolk", "North Asia East Standard Time": "Asia/Irkutsk", "North Asia Standard Time": "Asia/Krasnoyarsk",
    "North Korea Standard Time": "Asia/Pyongyang", "Omsk Standard Time": "Asia/Omsk", "Pacific SA Standard Time": "America/Santiago",
    "Pacific Standard Time": "America/Los_Angeles", "Pacific Standard Time (Mexico)": "America/Tijuana", "Pakistan Standard Time": "Asia/Karachi",
    "Paraguay Standard Time": "America/Asuncion", "Qyzylorda Standard Time": "Asia/Qyzylorda", "Romance Standard Time": "Europe/Paris",
    "Russia Time Zone 10": "Asia/Srednekolymsk", "Russia Time Zone 11": "Asia/Kamchatka", "Russia Time Zone 3": "Europe/Samara",
    "Russian Standard Time": "Europe/Moscow", "SA Eastern Standard Time": "America/Cayenne", "SA Pacific Standard Time": "America/Bogota",
    "SA Western Standard Time": "America/La_Paz", "SE Asia Standard Time": "Asia/Bangkok", "Saint Pierre Standard Time": "America/Miquelon",
    "Sakhalin Standard Time": "Asia/Sakhalin", "Samoa Standard Time": "Pacific/Apia", "Sao Tome Standard Time": "Africa/Sao_Tome",
    "Saratov Standard Time": "Europe/Saratov", "Singapore Standard Time": "Asia/Singapore", "South Africa Standard Time": "Africa/Johannesburg",
    "South Sudan Standard Time": "Africa/Juba", "Sri Lanka Standard Time": "Asia/Colombo", "Sudan Standard Time": "Africa/Khartoum",
    "Syria Standard Time": "Asia/Damascus", "Taipei Standard Time": "Asia/Taipei", "Tasmania Standard Time": "Australia/Hobart",
    "Tocantins Standard Time": "America/Araguaina", "Tokyo Standard Time": "Asia/Tokyo", "Tomsk Standard Time": "Asia/Tomsk",
    "Tonga Standard Time": "Pacific/Tongatapu", "Transbaikal Standard Time": "Asia/Chita", "Turkey Standard Time": "Europe/Istanbul",
    "Turks And Caicos Standard Time": "America/Grand_Turk", "US Eastern Standard Time": "America/Indiana/Indianapolis",
    "US Mountain Standard Time": "America/Phoenix", "UTC+12": "Etc/GMT-12", "UTC+13": "Etc/GMT-13", "UTC-02": "Etc/GMT+2", "UTC-08": "Etc/GMT+8",
    "UTC-09": "Etc/GMT+9", "UTC-11": "Etc/GMT+11", "Ulaanbaatar Standard Time": "Asia/Ulaanbaatar", "Venezuela Standard Time": "America/Caracas",
    "Vladivostok Standard Time": "Asia/Vladivostok", "Volgograd Standard Time": "Europe/Volgograd", "W. Australia Standard Time": "Australia/Perth",
    "W. Central Africa Standard Time": "Africa/Lagos", "W. Europe Standard Time": "Europe/Berlin", "W. Mongolia Standard Time": "Asia/Hovd",
    "West Asia Standard Time": "Asia/Tashkent", "West Bank Standard Time": "Asia/Hebron", "West Pacific Standard Time": "Pacific/Port_Moresby",
    "Yakutsk Standard Time": "Asia/Yakutsk", "Yukon Standard Time": "America/Whitehorse",
}


def _get_tz(name):
    name = (name or "").strip().strip('"')
    if name.upper() in ("UTC", "ETC/UTC", "GMT", "Z"):
        return timezone.utc
    if not name or ZoneInfo is None:
        return None
    # some calendar programs put a path in front, like /example.org/20260101/America/Chicago
    tail = re.search(r"([A-Za-z_]+(?:/[A-Za-z_\-]+){1,2})$", name) if name.startswith("/") else None
    for zone in (WINDOWS_ZONES.get(name), name, tail and "/".join(tail.group(1).split("/")[-2:])):
        try:
            if zone:
                return ZoneInfo(zone)
        except Exception:
            continue
    return None


def parse_ics_datetime(value, params):
    """Returns (value, is_all_day). value is a date, or an aware datetime."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").date(), True
    utc = value.endswith("Z")
    dt = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if utc:
        return dt.replace(tzinfo=timezone.utc), False
    tz = _get_tz(params.get("TZID"))
    if tz is not None:
        return dt.replace(tzinfo=tz), False
    # Unknown time zone: treat as this device's local time
    return dt.replace(tzinfo=LOCAL), False


def parse_duration(value):
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value.strip())
    if not m:
        return None
    sign = -1 if m.group(1) == "-" else 1
    w, d, h, mi, s = (int(x) if x else 0 for x in m.groups()[1:])
    return sign * timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


def unfold_lines(text):
    # not splitlines(), which also ends a line at rare characters that can be inside a title
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n[ \t]", "", text).split("\n")  # a line that starts with a space goes on from the one before


def split_prop(line):
    """'DTSTART;TZID=America/Chicago:20260101T090000' -> ('DTSTART', {'TZID': ...}, '2026...')"""
    i, quoted = line.find(":"), False
    if '"' in line[:i]:
        for i, ch in enumerate(line):
            if ch == '"':
                quoted = not quoted
            elif ch == ":" and not quoted:
                break
        else:
            i = -1
    if i < 0:
        return None, {}, ""
    head, value = line[:i], line[i + 1:]
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.upper()] = v
    return parts[0].upper(), params, value


def unescape(text):
    return (text.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",")
            .replace("\\;", ";").replace("\\\\", "\\"))


def parse_ics(text):
    events = []
    current = None
    depth = 0
    for line in unfold_lines(text):
        if line == "BEGIN:VEVENT":
            current = {"exdates": [], "rdates": []}
            depth = 0
            continue
        if current is None:
            continue
        if line.startswith("BEGIN:"):
            depth += 1  # skip nested blocks such as VALARM
            continue
        if line.startswith("END:") and depth:
            depth -= 1
            continue
        if line == "END:VEVENT":
            events.append(current)
            current = None
            continue
        if depth:
            continue
        name, params, value = split_prop(line)
        if name in ("DTSTART", "DTEND", "RECURRENCE-ID"):
            try:
                current[name] = parse_ics_datetime(value, params)
            except ValueError:
                pass
        elif name in ("EXDATE", "RDATE"):  # days a repeating event skips, and extra ones
            for v in value.split(","):
                try:
                    current[name.lower() + "s"].append(parse_ics_datetime(v.split("/")[0], params)[0])
                except ValueError:
                    pass
        elif name in ("SUMMARY", "LOCATION", "DESCRIPTION", "UID", "RRULE", "STATUS", "DURATION", "SEQUENCE", "CLASS"):
            current[name] = unescape(value) if name in ("SUMMARY", "LOCATION", "DESCRIPTION") else value
    return events


WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def _weekdays_between(first, last, byday):
    """byday like ['2MO', '-1FR', 'TU'] -> set of dates from first through last (a month or a year)."""
    out = set()
    for item in byday:
        m = re.fullmatch(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", item)
        if not m:
            continue
        n = int(m.group(1) or 0)
        day = first + timedelta(days=(WEEKDAYS.index(m.group(2)) - first.weekday()) % 7)
        matches = [day + timedelta(weeks=i) for i in range((last - day).days // 7 + 1)]
        if n == 0:
            out.update(matches)
        elif abs(n) <= len(matches):
            out.add(matches[n - 1] if n > 0 else matches[n])
    return out


def _month_end(y, m):
    return date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def expand_rrule(start, rule, window_end, window_start=None):
    """Yields occurrence starts (same type as start) from start through window_end. With window_start,
    a date, most of the ones before it are left out without working them out one by one."""
    parts = {k.strip().upper(): v.strip().upper() for k, v in (p.split("=", 1) for p in rule.split(";") if "=" in p)}

    def numbers(name):
        return [int(x) for x in parts[name].split(",")] if parts.get(name) else []

    freq = parts.get("FREQ", "")
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        yield start
        return
    interval = max(1, int(parts.get("INTERVAL", "1")))
    count = int(parts["COUNT"]) if "COUNT" in parts else None
    until = None
    if "UNTIL" in parts:
        try:
            until, _ = parse_ics_datetime(parts["UNTIL"], {})
        except ValueError:
            until = None
    byday = parts["BYDAY"].split(",") if parts.get("BYDAY") else []
    bymonthday, bymonth = numbers("BYMONTHDAY"), numbers("BYMONTH")
    byyearday, bysetpos = numbers("BYYEARDAY"), numbers("BYSETPOS")
    weekdays = {WEEKDAYS.index(d) for d in (re.sub(r"[+-]?\d+", "", b) for b in byday) if d in WEEKDAYS}
    week_start = WEEKDAYS.index(parts["WKST"]) if parts.get("WKST") in WEEKDAYS else 0

    is_date = not isinstance(start, datetime)
    start_date = start if is_date else start.date()

    def make(d):
        if is_date:
            return d
        return datetime.combine(d, start.timetz().replace(tzinfo=None)).replace(tzinfo=start.tzinfo)

    def past_until(occ):
        if until is None:
            return False
        if is_date:
            u = until if not isinstance(until, datetime) else until.date()
            return occ > u
        u = until if isinstance(until, datetime) else datetime.combine(until, datetime.max.time()).replace(tzinfo=start.tzinfo)
        return occ > u

    def on_month_day(d):
        return d.day in bymonthday or d.day - _month_end(d.year, d.month).day - 1 in bymonthday

    def in_month(y, m):
        last = _month_end(y, m)
        picked = None
        if bymonthday:
            days = {d if d > 0 else last.day + d + 1 for d in bymonthday}
            picked = {date(y, m, d) for d in days if 1 <= d <= last.day}
        if byday:
            by_weekday = _weekdays_between(date(y, m, 1), last, byday)
            picked = by_weekday if picked is None else picked & by_weekday
        if picked is None:
            picked = {date(y, m, start_date.day)} if start_date.day <= last.day else set()
        return picked

    def period(k):
        """The k-th day, week, month or year of the rule: (its first day, the dates in it)."""
        if freq == "DAILY":
            d = start_date + timedelta(days=k * interval)
            ok = ((not bymonth or d.month in bymonth) and (not byday or d.weekday() in weekdays)
                  and (not bymonthday or on_month_day(d)))
            return d, {d} if ok else set()
        if freq == "WEEKLY":
            week = start_date - timedelta(days=(start_date.weekday() - week_start) % 7) + timedelta(weeks=k * interval)
            days = {week + timedelta(days=(w - week_start) % 7) for w in (weekdays or {start_date.weekday()})}
            return week, {d for d in days if not bymonth or d.month in bymonth}
        if freq == "MONTHLY":
            total = start_date.month - 1 + k * interval
            y, m = start_date.year + total // 12, total % 12 + 1
            return date(y, m, 1), in_month(y, m) if not bymonth or m in bymonth else set()
        y = start_date.year + k * interval
        first, last = date(y, 1, 1), date(y, 12, 31)
        if byyearday:
            days = {first + timedelta(days=n - 1) if n > 0 else last + timedelta(days=n + 1) for n in byyearday if n}
            return first, {d for d in days if d.year == y and (not bymonth or d.month in bymonth)}
        if byday and not bymonth:
            return first, {d for d in _weekdays_between(first, last, byday) if not bymonthday or on_month_day(d)}
        months = bymonth or (range(1, 13) if bymonthday else [start_date.month])
        return first, set().union(*(in_month(y, m) for m in months))

    produced, k = 0, 0
    if window_start is not None and window_start > start_date and count is None:  # a count has to be counted from the start
        months = (window_start.year - start_date.year) * 12 + window_start.month - start_date.month
        steps = {"DAILY": (window_start - start_date).days, "WEEKLY": (window_start - start_date).days // 7,
                 "MONTHLY": months, "YEARLY": window_start.year - start_date.year}[freq]
        k = max(0, steps // interval - 1)
    window_end_date = window_end if not isinstance(window_end, datetime) else window_end.date()
    while True:
        first, dates = period(k)
        if first > window_end_date + timedelta(days=1):
            return
        k += 1
        dates = sorted(dates)
        if bysetpos:
            dates = sorted({dates[n - 1] if n > 0 else dates[n] for n in bysetpos if n and abs(n) <= len(dates)})
        for d in dates:
            if d < start_date:
                continue
            occ = make(d)
            if past_until(occ):
                return
            produced += 1
            if count is not None and produced > count:
                return
            yield occ


def _key(v):
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return v.strftime("%Y%m%d")


_bad_events = set()
MAX_RULE = 500  # characters


def _can_repeat(start, rule):
    """Is this a repeat somebody could mean? A made-up one can take a minute and a half to work out. Contacts
    apps write birthdays without a year as the year 1604, and those are quick because nothing is counted."""
    rule = rule.upper()
    return len(rule) <= MAX_RULE and (start.year >= 1900 or ("FREQ=YEARLY" in rule and "COUNT" not in rule))


def _bad_event(cal_name, ev, why):
    seen = (cal_name, ev.get("UID"))
    if seen not in _bad_events:
        _bad_events.add(seen)
        _log("Calendar %s: %s" % (cal_name, why))


def _private_uids(raw_events):
    """The events a calendar marks private, by UID: one changed day of a repeating event doesn't always say so itself."""
    return {ev.get("UID") or _no_uid(ev) for ev in raw_events if ev.get("CLASS", "").strip().upper() in ("PRIVATE", "CONFIDENTIAL")}


def _no_uid(ev):
    """Stands in for the UID of a private event without one. The page would use the title, and that has to stay out."""
    return "private-" + hashlib.sha1(ev.get("SUMMARY", "").encode("utf-8", "replace")).hexdigest()[:12]


def events_in_range(raw_events, range_start, range_end, cal_name, color, busy=None):
    """range_start/range_end are dates. Returns list of dicts for the page. With busy, that word is all
    it gets of an event marked private."""
    out = []
    private = _private_uids(raw_events)
    overrides = {(ev["UID"], _key(ev["RECURRENCE-ID"][0])) for ev in raw_events if "RECURRENCE-ID" in ev and "UID" in ev}
    win_start = datetime.combine(range_start, datetime.min.time()).astimezone()
    win_end = datetime.combine(range_end, datetime.min.time()).astimezone()

    def add(ev):
        start, all_day = ev["DTSTART"]
        length = None
        if "DTEND" in ev and isinstance(ev["DTEND"][0], datetime) == isinstance(start, datetime):
            length = ev["DTEND"][0] - start
        elif "DURATION" in ev:
            length = parse_duration(ev["DURATION"])
        if length is None:
            length = timedelta(days=1) if all_day else timedelta(0)
        if all_day:
            length = max(length, timedelta(days=1))  # some programs end a one-day event on the day it starts

        repeats = "RRULE" in ev or bool(ev["rdates"])
        occurrences = [start]
        if repeats and "RECURRENCE-ID" not in ev:
            if "RRULE" in ev and _can_repeat(start, ev["RRULE"]):
                try:
                    since = range_start - max(length, timedelta(0)) - timedelta(days=2)
                except OverflowError:
                    since = None
                occurrences = expand_rrule(start, ev["RRULE"], range_end, since)
            elif "RRULE" in ev:
                _bad_event(cal_name, ev, "an event's repeats were left out, because they can't be right")
            if ev["rdates"]:
                occurrences = {_key(x): x for x in list(occurrences) + [x for x in ev["rdates"] if isinstance(x, datetime) != all_day]}.values()
        skip = {_key(x) for x in ev["exdates"]}
        skip_days = set() if all_day else {x for x in ev["exdates"] if not isinstance(x, datetime)}
        for occ in occurrences:
            end = occ + length
            if all_day:
                if end <= range_start or occ >= range_end:
                    continue
            elif (end < win_start or occ >= win_end) and not (not length and win_start <= occ < win_end):
                continue
            k = _key(occ)
            if k in skip or (repeats and (ev.get("UID"), k) in overrides) or (skip_days and occ.date() in skip_days):
                continue
            if not all_day:
                occ, end = occ.astimezone(), end.astimezone()
            one = {
                "calendar": cal_name, "color": color, "title": ev.get("SUMMARY", "(No title)"), "allDay": bool(all_day),
                "start": occ.isoformat(), "end": end.isoformat(),
                "location": ev.get("LOCATION", ""), "description": ev.get("DESCRIPTION", ""), "uid": ev.get("UID", ""),
                "recurring": repeats,
            }
            if private and (ev.get("UID") or _no_uid(ev)) in private:
                one["uid"] = ev.get("UID") or _no_uid(ev)
                if busy:
                    one.update(title=busy, location="", description="", private=True)
            out.append(one)

    for ev in raw_events:
        if ev.get("STATUS", "").upper() == "CANCELLED" or "DTSTART" not in ev:
            continue
        try:
            add(ev)
        except Exception as e:  # one event nobody can read shouldn't hide the rest of the calendar
            _bad_event(cal_name, ev, "skipped an event that can't be read (%s)" % e)
    return out


_ics_cache = {}  # link: (when it was last fetched, its events, what went wrong since, how to ask for changes only)
_ics_lock = threading.Lock()


CACHE_DIR = os.path.join(HERE, "cache")
MAX_FEED = 50_000_000  # bytes, after unpacking
_ics_refreshing = set()


def _cache_path(src):
    return os.path.join(CACHE_DIR, hashlib.sha1(src.encode("utf-8")).hexdigest()[:20] + ".ics")


def clean_link(link):
    """Phones like to write Https:// or WEBCAL://. Only the start of a link can safely change to small letters."""
    return re.sub(r"^\s*[A-Za-z]+://", lambda m: m.group().strip().lower(), str(link or "").strip())


def _download_ics(src, known=None):
    """Returns (text, what to send next time), or None when the calendar hasn't changed since known."""
    src = clean_link(src)
    if not re.match(r"(https?|webcal)://", src):
        with open(src if os.path.isabs(src) else os.path.join(HERE, src), "r", encoding="utf-8") as f:
            return f.read(), {}
    # ask calendar services and any caches in between for the newest copy
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Encoding": "gzip", "Cache-Control": "no-cache", "Pragma": "no-cache"}
    for name, value in (("If-None-Match", "etag"), ("If-Modified-Since", "modified")):
        if (known or {}).get(value):
            headers[name] = known[value]
    try:
        with urllib.request.urlopen(urllib.request.Request(src.replace("webcal://", "https://", 1), headers=headers), timeout=20) as r:
            data, answer = r.read(MAX_FEED + 1), r.headers
    except urllib.error.HTTPError as e:
        if e.code == 304 and known:
            return None
        raise
    if (answer.get("Content-Encoding") or "").strip().lower() == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as z:
            data = z.read(MAX_FEED + 1)
    if len(data) > MAX_FEED:
        raise ValueError("This calendar is too large.")
    return data.decode("utf-8", "replace"), {"etag": answer.get("ETag"), "modified": answer.get("Last-Modified")}


def _check_ics(text):
    """An error page or half a calendar must not replace a good copy. An empty calendar is fine."""
    if not text.strip():
        raise ValueError("The calendar service sent an empty answer.")
    if "BEGIN:VCALENDAR" not in text:
        raise ValueError("The link opened a web page, not a calendar.")
    if "END:VCALENDAR" not in text:
        raise ValueError("Only part of the calendar arrived.")


def _ics_hash(text):
    """The same for two copies with the same events. Google writes the time of the download on every event."""
    return hashlib.sha1(re.sub(r"(?m)^DTSTAMP[^\r\n]*[\r\n]*", "", text).encode("utf-8", "replace")).hexdigest()


def _refresh_ics(src, force=False):
    """Download one calendar, keep it in memory and save a copy on disk. Raises, and keeps what was there,
    when it can't. With force the whole calendar is downloaded even if the service says nothing changed."""
    old, path = _cached_ics(src), _cache_path(src)
    got = _download_ics(src, old[3] if old and not force else None)
    if got:
        text, state = got
        _check_ics(text)
        state["hash"] = _ics_hash(text)
        if not old or old[3].get("hash") != state["hash"]:
            entry = (time.time(), parse_ics(text), None, state)
            with _ics_lock:
                _ics_cache[src] = entry
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                write_file(path, text)
            except OSError:
                pass
            return entry
    else:
        state = old[3]
    entry = (time.time(), old[1], None, state)  # nothing new in it
    with _ics_lock:
        _ics_cache[src] = entry
    try:
        os.utime(path)
    except OSError:
        pass
    return entry


def _refresh_failed(src, e):
    """Keeps showing the copy there is, and remembers why it couldn't be refreshed."""
    with _ics_lock:
        old = _ics_cache.get(src)
        if old:
            _ics_cache[src] = (old[0], old[1], str(e) or type(e).__name__, old[3])


def _refresh_in_background(src):
    with _ics_lock:
        if src in _ics_refreshing:
            return
        _ics_refreshing.add(src)

    def run():
        try:
            _refresh_ics(src)
        except Exception as e:
            _refresh_failed(src, e)
        finally:
            with _ics_lock:
                _ics_refreshing.discard(src)
    threading.Thread(target=run, daemon=True).start()


def _cached_ics(src):
    """Memory first, then the copy saved on disk (so a restart shows events right away)."""
    with _ics_lock:
        hit = _ics_cache.get(src)
    if hit:
        return hit
    p = _cache_path(src)
    try:
        with open(p, "r", encoding="utf-8", newline="") as f:
            text = f.read()
        _check_ics(text)
        entry = (os.path.getmtime(p), parse_ics(text), None, {"hash": _ics_hash(text)})
    except Exception:  # there is none, or it can't be used
        return None
    with _ics_lock:
        return _ics_cache.setdefault(src, entry)


def busy_word(cfg):
    """What a private event is called on the screen, or None when Settings shows them as they are."""
    if cfg.get("private_busy", True) is False:
        return None
    return "Ocupado" if cfg.get("language") == "es" else "Busy"


def get_calendar_events(cfg, range_start, range_end, force=False):
    # Calendars are re-downloaded every 3 minutes (sooner with the Refresh button). The screen is
    # answered from the saved copy straight away and fresh copies arrive in the background.
    try:
        minutes = float(cfg.get("calendar_refresh_minutes", 3))
    except (TypeError, ValueError):
        minutes = 3
    refresh = max(1, min(3, minutes)) * 60
    results, errors, stale, busy = [], [], [], busy_word(cfg)
    links = []
    for cal in cfg.get("calendars", []):
        if cal.get("source") != "dashboard" and (cal.get("ics") or "").strip():
            links.append(cal["ics"].strip())
    # anything with no copy at all (or a Refresh tap) is downloaded now, all calendars at once
    need_now = [src for src in links if force or not _cached_ics(src)]
    failed = {}
    if need_now:
        def grab(src):
            try:
                _refresh_ics(src, force)
            except Exception as e:
                failed[src] = without_secrets(str(e) or type(e).__name__, cfg)
                _refresh_failed(src, e)
        with ThreadPoolExecutor(max_workers=min(6, len(need_now))) as ex:
            list(ex.map(grab, need_now))
    problems = set()
    for cal in cfg.get("calendars", []):
        name, color = cal.get("name", "Calendar"), cal.get("color", "#4f8cff")
        if cal.get("source") == "dashboard":
            try:
                results += family_events_in_range(range_start, range_end, name, color)
            except Exception as e:
                errors.append(f"{name}: {e}")
            continue
        src = (cal.get("ics") or "").strip()
        if not src:
            continue
        cached = _cached_ics(src)
        if not cached:
            errors.append(f"{name}: {failed.get(src, 'not loaded yet')}")
            if src in failed:
                problems.add("calendar:" + name)
                health_set("calendar:" + name, 'Calendar "%s" can\'t load' % name, failed[src])
            continue
        age = time.time() - cached[0]
        if (age > refresh or age < 0) and not force:  # below zero: the clock was ahead when it was saved
            _refresh_in_background(src)
        if failed.get(src) or cached[2] or age > max(refresh * 4, 900):
            stale.append({"name": name, "saved": datetime.fromtimestamp(min(cached[0], time.time())).astimezone().isoformat(timespec="minutes")})
        if failed.get(src) or cached[2]:
            problems.add("calendar:" + name)
            health_set("calendar:" + name, 'Calendar "%s" can\'t refresh' % name, failed.get(src) or without_secrets(cached[2], cfg))
        try:
            found = events_in_range(cached[1], range_start, range_end, name, color, busy)
            if cal.get("person"):
                for f in found:
                    f["person"] = cal["person"]
            results += found
        except Exception as e:
            errors.append(f"{name}: {e}")
    health_clear_prefix("calendar:", keep=problems)
    results.sort(key=lambda e: (e["start"][:10], not e["allDay"], e["start"]))
    return results, errors, stale


# ---------------------------------------------------------------------------
# Flights
# ---------------------------------------------------------------------------

AIRLINES = {
    "AAL": "American", "ENY": "Envoy", "PDT": "Piedmont", "JIA": "PSA", "SWA": "Southwest",
    "UAL": "United", "DAL": "Delta", "SKW": "SkyWest", "RPA": "Republic", "EDV": "Endeavor",
    "ASA": "Alaska", "QXE": "Horizon", "JBU": "JetBlue", "FFT": "Frontier", "NKS": "Spirit",
    "AAY": "Allegiant", "SCX": "Sun Country", "FDX": "FedEx", "UPS": "UPS", "GTI": "Atlas Air",
    "ABX": "ABX Air", "VOI": "Volaris", "AMX": "Aeromexico", "VIV": "Viva Aerobus", "ACA": "Air Canada",
    "WJA": "WestJet", "BAW": "British Airways", "DLH": "Lufthansa", "AFR": "Air France", "KLM": "KLM",
    "QFA": "Qantas", "QTR": "Qatar", "UAE": "Emirates", "JAL": "Japan Airlines", "KAL": "Korean Air",
    "IBE": "Iberia", "AVA": "Avianca", "CMP": "Copa", "LAN": "LATAM", "GJS": "GoJet", "ASH": "Mesa",
    "CPZ": "Compass", "MXY": "Breeze", "AAH": "Aloha", "EJA": "NetJets", "LXJ": "Flexjet",
}

TYPES = {
    "A319": "A319", "A320": "A320", "A321": "A321", "A20N": "A320neo", "A21N": "A321neo",
    "A332": "A330-200", "A333": "A330-300", "A339": "A330-900", "A359": "A350-900", "A35K": "A350-1000",
    "A388": "A380", "BCS1": "A220-100", "BCS3": "A220-300",
    "B712": "717", "B737": "737-700", "B738": "737-800", "B739": "737-900", "B38M": "737 MAX 8",
    "B39M": "737 MAX 9", "B3XM": "737 MAX 10", "B752": "757-200", "B753": "757-300", "B763": "767-300",
    "B764": "767-400", "B772": "777-200", "B77W": "777-300ER", "B77L": "777-200LR", "B788": "787-8",
    "B789": "787-9", "B78X": "787-10", "B744": "747-400", "B748": "747-8",
    "CRJ2": "CRJ-200", "CRJ7": "CRJ-700", "CRJ9": "CRJ-900", "E170": "E170", "E75L": "E175",
    "E75S": "E175", "E190": "E190", "E145": "ERJ-145", "E135": "ERJ-135", "MD11": "MD-11",
    "C172": "Cessna 172", "C182": "Cessna 182", "C208": "Caravan", "PC12": "Pilatus PC-12",
    "SR22": "Cirrus SR22", "BE20": "King Air", "C56X": "Citation Excel", "CL35": "Challenger 350",
    "GLF4": "Gulfstream IV", "GLF5": "Gulfstream V", "GLF6": "Gulfstream G650", "EC35": "EC135",
    "AS50": "AStar", "R44": "Robinson R44", "B06": "JetRanger",
}

_route_cache = {}
_flight_cache = {"time": 0, "data": None}
_flight_lock = threading.Lock()


def haversine_miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bearing_name(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(x, y)) + 360) % 360
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg + 22.5) // 45) % 8]


def lookup_route(callsign):
    """Uses adsbdb.com (free) to find airline and origin/destination for a callsign."""
    if not callsign:
        return None
    hit = _route_cache.get(callsign)
    if hit and time.time() - hit[0] < 6 * 3600:
        return hit[1]
    info = None
    try:
        data = json.loads(http_get(f"https://api.adsbdb.com/v0/callsign/{urllib.parse.quote(callsign)}", timeout=5))
        fr = (data.get("response") or {}).get("flightroute") if isinstance(data.get("response"), dict) else None
        if fr:
            o, d = fr.get("origin") or {}, fr.get("destination") or {}
            info = {
                "airline": (fr.get("airline") or {}).get("name"),
                "from": o.get("iata_code") or o.get("icao_code"),
                "to": d.get("iata_code") or d.get("icao_code"),
                "from_city": o.get("municipality"),
                "to_city": d.get("municipality"),
                "from_name": o.get("name"),
                "to_name": d.get("name"),
                "from_lat": o.get("latitude"), "from_lon": o.get("longitude"),
                "to_lat": d.get("latitude"), "to_lon": d.get("longitude"),
            }
    except Exception:
        info = None
    _route_cache[callsign] = (time.time(), info)
    return info


_aircraft_cache = {}


def lookup_aircraft(hex_id):
    hex_id = (hex_id or "").lower()
    if not re.fullmatch(r"[0-9a-f]{6}", hex_id):
        return {}
    hit = _aircraft_cache.get(hex_id)
    if hit and time.time() - hit[0] < 24 * 3600:
        return hit[1]
    info = {}
    try:
        data = json.loads(http_get(f"https://api.adsbdb.com/v0/aircraft/{hex_id}", timeout=6))
        ac = (data.get("response") or {}).get("aircraft") if isinstance(data.get("response"), dict) else None
        if ac:
            info = {k: ac.get(k) for k in ("type", "icao_type", "manufacturer", "registration",
                                            "registered_owner", "registered_owner_country_name",
                                            "url_photo", "url_photo_thumbnail")}
    except Exception:
        info = {}
    _aircraft_cache[hex_id] = (time.time(), info)
    return info


# Free services with the same data format. Tried in this order until one answers.
FLIGHT_SOURCES = [
    ("airplanes.live", "https://api.airplanes.live/v2/point/{lat}/{lon}/{radius_nm}"),
    ("adsb.lol", "https://api.adsb.lol/v2/point/{lat}/{lon}/{radius_nm}"),
    ("adsb.fi", "https://opendata.adsb.fi/api/v2/lat/{lat}/lon/{lon}/dist/{radius_nm}"),
]
OLD_DEFAULT_URL = "https://api.airplanes.live/v2/point/{lat}/{lon}/{radius_nm}"
_flight_state = {"good": None, "last_error": None}


LOG_LINES = []  # the last lines of the log, for Settings and bug reports

# ---------------------------------------------------------------------------
# Health check: what isn't working right now, for the light on the toolbar
# ---------------------------------------------------------------------------
_health = {}
_health_lock = threading.Lock()
HEALTH_HINTS = {
    "calendar": "Check that its link still works in Settings, Calendars. The last saved copy keeps showing meanwhile.",
    "email": "Check the dashboard's email address and app password in Settings, Email.",
    "email-net": "Usually the internet. It tries again every few minutes.",
    "email-cert": "Often the date or time on this device is wrong, or the Wi-Fi has a sign-in page. No password is sent and no email is read until it's right.",
    "email-save": "This device's storage may be full. The email stays unread and is tried again every few minutes.",
    "hue": "Check that the Hue Bridge is plugged in and on the same Wi-Fi. A fixed address for it in your router helps.",
    "hue-auth": "Connect it again in Settings, Lights.",
    "battery": "Replace its battery soon.",
    "flights": "The free flight feeds are down or busy. It tries again by itself.",
    "updates": "Usually the internet. It tries again by itself.",
    "zones": "Events from other time zones can show at the wrong hour. Run the installer again on this device, then restart it.",
    "data": "The file was damaged or replaced. Changes made after that backup may be missing. Older backups are in Settings, Updates and backups.",
    "data-lost": "There was no backup to use, so it starts empty. The damaged file is kept next to it on the device.",
    "rollback": "The new version didn't start properly. It won't install overnight again, but the next version will.",
}


def plain_error(e):
    """Turns a technical error into a few plain words for the health list."""
    t = str(e or "")
    if "CERTIFICATE_VERIFY" in t:
        return "Its security certificate couldn't be verified."
    m = re.search(r"HTTP Error (\d{3})|\b(40[134]|5\d\d)\b", t)
    code = m and (m.group(1) or m.group(2))
    if code == "404":
        return "The link wasn't found (404)."
    if code in ("401", "403") and "agent proxy" not in t:
        return "Access was refused (%s)." % code
    if code and code.startswith("5"):
        return "The service is having trouble (%s)." % code
    low = t.lower()
    if "no space left" in low:
        return "This device's storage is full."
    if "timed out" in low or "timeout" in low:
        return "It took too long to answer."
    if "name or service not known" in low or "getaddrinfo" in low or "nodename" in low or "temporary failure in name resolution" in low:
        return "No internet, or the address is wrong."
    if "refused" in low:
        return "Nothing answered at that address."
    if "authenticationfailed" in low or "invalid credentials" in low or "login" in low:
        return "The email or app password was not accepted."
    if "urlopen error" in low or "tunnel" in low or "network is unreachable" in low:
        return "Couldn't connect."
    return re.sub(r"[<>]", "", t)[:120]


def health_set(key, title=None, detail="", hint_key=None):
    """Records a problem (or, with no title, clears it). The time it started is kept while it lasts."""
    with _health_lock:
        if not title:
            _health.pop(key, None)
            return
        old = _health.get(key)
        _health[key] = {"key": key, "title": title, "detail": re.sub(r"(https?|webcal)://\S+", "[link]", plain_error(detail)) if detail else "",
                        "hint": HEALTH_HINTS.get(hint_key or key.split(":")[0], ""),
                        "since": old["since"] if old else datetime.now().astimezone().isoformat(timespec="seconds")}


def health_clear_prefix(prefix, keep=()):
    with _health_lock:
        for k in [k for k in _health if k.startswith(prefix) and k not in keep]:
            _health.pop(k, None)


def health_list():
    with _health_lock:
        # news about something already put right shows for two days
        old = (datetime.now() - timedelta(days=2)).astimezone().isoformat(timespec="seconds")
        for k in [k for k, p in _health.items() if k.startswith(("data:", "rollback")) and p["since"] < old]:
            _health.pop(k)
        return sorted(_health.values(), key=lambda p: p["since"])


LOW_BATTERY = 15  # percent


def check_bridge():
    """Does the Hue Bridge answer, and do its sensors and switches have enough battery left?"""
    user, low = _hue_cfg().get("username"), {}
    if user:
        if isinstance(_hue_call("GET", "/api/%s/config" % user), list):
            health_set("hue", "The Hue Bridge doesn't recognize this dashboard", "", "hue-auth")
            return
        raw = _hue_call("GET", "/api/%s/sensors" % user)
        for x in _hue_sensors(raw):
            if x["battery"] is not None and x["battery"] <= LOW_BATTERY:
                # some devices are listed twice, like a dial with buttons; they share the start of uniqueid
                device = str(raw[x["id"]].get("uniqueid") or x["id"]).split("-")[0]
                low["battery:" + device] = "%s battery is low (%d%%)" % (x["name"], x["battery"])
    for key, title in low.items():
        health_set(key, title)
    health_clear_prefix("battery:", low)
    health_set("hue")


def check_zones():
    """Without the list of the world's time zones, an event in another zone shows at that zone's hour."""
    try:
        ZoneInfo("America/New_York")
        health_set("zones")
    except Exception:  # also when ZoneInfo itself is missing
        health_set("zones", "Time zone data is missing")


def health_worker():
    """Checks the Hue Bridge every two minutes, even when the Lights card isn't showing."""
    check_zones()
    while True:
        try:
            check_bridge()
        except Exception as e:
            health_set("hue", "Can't reach the Hue Bridge", e)
        time.sleep(120)


def _log(msg):
    """Never raises: a log that can't be written, like on a full disk, must not stop what the dashboard was doing."""
    line = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    LOG_LINES.append(line)
    del LOG_LINES[:-200]
    try:
        print(line, flush=True)
    except Exception:
        pass


def without_secrets(text, cfg):
    """Takes out saved passwords and keys, and everything in a link but the site's name (calendar links are private)."""
    inbox, text = cfg.get("email_inbox") or {}, str(text)
    password = str(inbox.get("app_password") or "")
    private = [password, password.replace(" ", ""), inbox.get("anthropic_api_key"), (cfg.get("hue") or {}).get("username"), cfg.get("feed_key")]
    for c in cfg.get("calendars", []):
        private += [part for part in re.split(r"[/?&=]", re.sub(r"^\w+://[^/]*", "", str(c.get("ics") or ""))) if len(part) >= 16]
    for s in sorted({str(s).strip() for s in private if s}, key=len, reverse=True):
        if len(s) >= 6:
            text = text.replace(s, "[hidden]")
    return re.sub(r"(?i)\b((?:https?|webcals?)://)(?:[^/\s@]*@)?([^/\s?#]+)\S*", r"\1\2", text)


def fetch_aircraft(cfg, lat, lon, radius_nm):
    """Returns (aircraft list, source name). Raises if every source fails."""
    fc = cfg.get("flights", {})
    if fc.get("source") == "local":
        url = fc.get("local_url", "http://localhost:8080/data/aircraft.json")
        raw = json.loads(http_get(url, timeout=10))
        return raw.get("ac") or raw.get("aircraft") or [], "your receiver"
    sources = list(FLIGHT_SOURCES)
    custom = (fc.get("online_url") or "").strip()
    if custom and custom != OLD_DEFAULT_URL:
        sources.insert(0, ("custom", custom))
    good = _flight_state["good"]
    if good:
        sources.sort(key=lambda s: s[0] != good)
    problems = []
    for name, template in sources:
        # rounded to about half a mile, so the feeds don't learn the exact address
        url = template.format(lat=round(lat, 2), lon=round(lon, 2), radius_nm=radius_nm)
        try:
            raw = json.loads(http_get(url, timeout=8))
            if not isinstance(raw, dict) or not ("ac" in raw or "aircraft" in raw):
                raise ValueError("unexpected reply")
            if _flight_state["good"] != name:
                _log(f"Flights: using {name}")
            _flight_state["good"], _flight_state["last_error"] = name, None
            return raw.get("ac") or raw.get("aircraft") or [], name
        except urllib.error.HTTPError as e:
            problems.append(f"{name}: HTTP {e.code}")
        except Exception as e:
            problems.append(f"{name}: {e}")
    err = "; ".join(problems)
    if err != _flight_state["last_error"]:
        _log(f"Flights: every source failed ({err})")
        _flight_state["last_error"] = err
    _flight_state["good"] = None
    raise RuntimeError(err)


def get_flights(cfg):
    fc = cfg.get("flights", {})
    refresh = max(5, fc.get("refresh_seconds", 15)) - 2
    with _flight_lock:
        if _flight_cache["data"] and time.time() - _flight_cache["time"] < refresh:
            return _flight_cache["data"]

    loc = cfg["location"]
    lat, lon = float(loc["lat"]), float(loc["lon"])
    radius = float(fc.get("radius_miles", 10))
    # asks for a mile more, because the feeds get a rounded position; the exact distance is worked out below
    aircraft, source = fetch_aircraft(cfg, lat, lon, math.ceil((radius + 1) / 1.15078))

    rows = []
    for a in aircraft:
        alat, alon = a.get("lat"), a.get("lon")
        alt = a.get("alt_baro", a.get("alt_geom"))
        if alat is None or alon is None or alt in (None, "ground") or a.get("seen_pos", 0) > 60:
            continue
        dist = haversine_miles(lat, lon, alat, alon)
        if dist > radius:
            continue
        rate = a.get("baro_rate", a.get("geom_rate")) or 0
        rows.append({
            "hex": a.get("hex"),
            "callsign": (a.get("flight") or "").strip() or (a.get("r") or "").strip() or (a.get("hex") or "").upper(),
            "reg": (a.get("r") or "").strip(),
            "type_code": (a.get("t") or "").strip(),
            "alt": int(alt) if isinstance(alt, (int, float)) else None,
            "trend": "up" if rate > 300 else "down" if rate < -300 else "level",
            "speed": round(a["gs"]) if isinstance(a.get("gs"), (int, float)) else None,
            "dist": round(dist, 1),
            "dir": bearing_name(lat, lon, alat, alon),
            "lat": alat, "lon": alon,
            "track": round(a["track"]) if isinstance(a.get("track"), (int, float)) else None,
            "rate": int(rate) if isinstance(rate, (int, float)) else 0,
            "squawk": a.get("squawk"),
        })
    rows.sort(key=lambda r: r["dist"])
    total = len(rows)
    rows = rows[: max(10, int(fc.get("max_shown", 10)))]

    def enrich(r):
        cs = r["callsign"]
        route = lookup_route(cs) if re.fullmatch(r"[A-Z]{3}\d{1,4}[A-Z]{0,2}", cs) else None
        if not r["type_code"]:
            craft = lookup_aircraft(r["hex"])  # local receivers don't report the type
            r["type_code"] = craft.get("icao_type") or craft.get("type") or ""
        r["type"] = TYPES.get(r["type_code"], r["type_code"])
        r["airline"] = (route or {}).get("airline") or AIRLINES.get(cs[:3], "") or ("Private" if r["reg"] and cs == r["reg"] else "")
        r["from"] = (route or {}).get("from")
        r["to"] = (route or {}).get("to")
        for k in ("from_city", "to_city", "from_name", "to_name", "from_lat", "from_lon", "to_lat", "to_lon"):
            r[k] = (route or {}).get(k)
        return r

    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(enrich, rows))

    data = {"source": source, "updated": datetime.now().astimezone().isoformat(), "total": total, "flights": rows,
            "home": {"lat": lat, "lon": lon}}
    with _flight_lock:
        _flight_cache.update(time=time.time(), data=data)
    return data


# ---------------------------------------------------------------------------
# Family calendar (stored by the dashboard) and forwarded-email parsing
# ---------------------------------------------------------------------------

import email
import email.message
import email.policy
import html
import imaplib
import ssl
from email.utils import parseaddr

FAMILY_PATH = os.path.join(HERE, "family_calendar.json")
DROP_DIR = os.path.join(HERE, "inbox_drop")
_family_lock = threading.Lock()


class NotSaved(OSError):
    """The Family calendar can't be read or saved right now, so nothing was changed. An email is tried again later."""


def _load_family():
    data = read_data(FAMILY_PATH)
    data.setdefault("events", [])
    data.setdefault("inbox_log", [])
    return data


def _save_family(data):
    for e in data["inbox_log"]:
        e.pop("raw", None)  # older versions kept the whole email here, and nothing read it
    write_json(FAMILY_PATH, data, indent=2)


def change_family(change):
    """Lets change(data) change the Family calendar and saves it in one go: all of it, or nothing."""
    with _family_lock:
        try:
            data = _load_family()
            out = change(data)
            _save_family(data)
        except OSError as e:
            raise NotSaved(str(e))
        return out


def _iso(v):
    return v.isoformat() if isinstance(v, (date, datetime)) else v


def _from_iso(s):
    """'2026-12-18' -> date; '2026-12-18T18:30:00-06:00' -> aware datetime"""
    if len(s) == 10:
        return date.fromisoformat(s)
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.astimezone()


def _zone_name(tz):
    """The name to save for an event's time zone. None means this device's own zone."""
    return "UTC" if tz is timezone.utc else getattr(tz, "key", None)


def make_family_event(title, start, end, all_day, location="", description="", source=None, rrule=None, person="Everyone", zone=None, exdates=None):
    ev = {
        "id": uuid.uuid4().hex[:12],
        "person": person or "Everyone",
        "title": (title or "Untitled").strip()[:200],
        "allDay": bool(all_day),
        "start": _iso(start), "end": _iso(end),
        "location": (location or "").strip()[:300],
        "description": (description or "").strip()[:4000],
        "source": source or {"type": "manual"},
        "added": datetime.now().astimezone().isoformat(),
    }
    if rrule:
        ev["rrule"] = rrule
        if zone:
            ev["zone"] = zone
    if exdates:
        ev["exdates"] = [_iso(x) for x in exdates]  # the days a repeating event skips
    return ev


def add_family_event(*args, **details):
    ev = make_family_event(*args, **details)
    change_family(lambda data: data["events"].append(ev))
    return ev


def update_family_event(event_id, **changes):
    with _family_lock:
        data = _load_family()
        for e in data["events"]:
            if e["id"] == event_id:
                e.update({k: v for k, v in changes.items() if v is not None})
                _save_family(data)
                return e
    return None


def delete_family_event(event_id):
    with _family_lock:
        data = _load_family()
        before = len(data["events"])
        data["events"] = [e for e in data["events"] if e["id"] != event_id]
        _save_family(data)
        return len(data["events"]) < before


NEEDS_LOOK = ("review", "no-date", "unverified")
LOG_KEEP = {"unverified": 10, "look": 30, "other": 40}  # so that made-up emails can't push the real ones out


def _add_to_log(data, sender, subject, result, added_ids=None, person=None, status="info", reason=None, preview=""):
    """status: review (added, but who it's for was guessed), no-date, unverified (it may not be from who it
    says), done, info. Emails from senders who aren't allowed are logged as info only and never kept."""
    entry = {
        "id": uuid.uuid4().hex[:8], "time": datetime.now().astimezone().isoformat(),
        "from": sender, "subject": subject, "result": result, "added": added_ids or [],
        "person": person, "status": status, "reason": reason,
        "preview": re.sub(r"\s+", " ", (preview or "")[:4000]).strip()[:400],
    }
    keep, seen = [], {}
    for e in [entry] + data["inbox_log"]:
        kind = e.get("status")
        kind = kind if kind in LOG_KEEP else "look" if kind in NEEDS_LOOK else "other"
        seen[kind] = seen.get(kind, 0) + 1
        if seen[kind] <= LOG_KEEP[kind]:
            keep.append(e)
    data["inbox_log"] = keep
    return entry


def log_inbox(sender, subject, result, **details):
    return change_family(lambda data: _add_to_log(data, sender, subject, result, **details))


def get_inbox_item(item_id):
    with _family_lock:
        return next((e for e in _load_family()["inbox_log"] if e["id"] == item_id), None)


def close_inbox_item(item_id, note=None, person=None):
    with _family_lock:
        data = _load_family()
        for e in data["inbox_log"]:
            if e["id"] == item_id:
                e["status"] = "done"
                if note:
                    e["result"] = note
                if person:
                    e["person"] = person
                _save_family(data)
                return e
    return None


def public_inbox(log):
    """What the screen gets: no stored email text, only a short preview."""
    return [{k: v for k, v in e.items() if k != "raw"} for e in log]


def _family_raw(e):
    """A stored event in the form a calendar link gives. Raises if its dates can't be read."""
    s, en = _from_iso(e["start"]), _from_iso(e["end"])
    r = {"UID": e["id"], "SUMMARY": e["title"], "LOCATION": e.get("location", ""),
         "DESCRIPTION": e.get("description", ""), "exdates": [_from_iso(x) for x in e.get("exdates") or []], "rdates": [],
         "DTSTART": (s, e["allDay"]), "DTEND": (en, e["allDay"])}
    if e.get("rrule"):
        r["RRULE"] = e["rrule"]
        if not e["allDay"]:  # saved with one moment's offset; repeats need the zone it belongs to
            tz = _get_tz(e.get("zone")) or LOCAL
            r["DTSTART"], r["DTEND"] = (s.astimezone(tz), False), (en.astimezone(tz), False)
    return r


def family_events_in_range(range_start, range_end, name, color):
    with _family_lock:
        stored = _load_family()["events"]
    by_id = {e["id"]: e for e in stored}
    raw = []
    for e in stored:
        try:
            raw.append(_family_raw(e))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    out = events_in_range(raw, range_start, range_end, name, color)
    for o in out:
        src = by_id.get(o["uid"], {})
        o["id"] = o["uid"]
        o["person"] = src.get("person") or "Everyone"
        o["editable"] = True
        o["source"] = src.get("source", {})
        o["added"] = src.get("added")
    return out


def _ics_timezone(name, tz, first_year, last_year):
    """A VTIMEZONE block: each clock change from first_year through last_year."""
    def offset(t):
        return t.astimezone(tz).utcoffset()

    def block(kind, at, old, new):
        def hhmm(d):
            minutes = int(d.total_seconds() // 60)
            return "%s%02d%02d" % ("-" if minutes < 0 else "+", abs(minutes) // 60, abs(minutes) % 60)
        return ["BEGIN:" + kind, "DTSTART:" + at.strftime("%Y%m%dT%H%M%S"), "TZOFFSETFROM:" + hhmm(old),
                "TZOFFSETTO:" + hhmm(new), "END:" + kind]

    day, end = datetime(first_year, 1, 1, tzinfo=timezone.utc), datetime(last_year + 1, 1, 1, tzinfo=timezone.utc)
    now = offset(day)
    out = ["BEGIN:VTIMEZONE", "TZID:" + name] + block("STANDARD", datetime(first_year, 1, 1), now, now)
    while day < end:
        after = day + timedelta(days=1)
        if offset(after) != now:
            lo, hi = day, after
            while hi - lo > timedelta(minutes=1):
                mid = lo + timedelta(minutes=(hi - lo) // timedelta(minutes=2))
                lo, hi = (mid, hi) if offset(mid) == now else (lo, mid)
            kind = "DAYLIGHT" if hi.astimezone(tz).dst() else "STANDARD"
            out += block(kind, (hi + now).replace(tzinfo=None), now, offset(hi))
            now = offset(hi)
        day = after
    return out + ["END:VTIMEZONE"]


def family_ics():
    with _family_lock:
        stored = _load_family()["events"]
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Family Dashboard//EN", "X-WR-CALNAME:Family"]

    def esc_ics(t):
        return (t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    # Repeating events name their time zone, so they stay at the same time when the clocks change
    zones = {}

    def zone_of(e):
        if e["allDay"] or not e.get("rrule"):
            return None
        tz = _get_tz(e.get("zone") or os.environ.get("TZ") or load_config().get("timezone"))
        if tz is not None and _zone_name(tz) != "UTC":
            zones.setdefault(_zone_name(tz), (tz, []))[1].append(_from_iso(e["start"]).year)
            return tz
        return None

    def fmt(v, all_day, tz):
        d = _from_iso(v) if isinstance(v, str) else v
        if all_day:
            return ";VALUE=DATE:" + d.strftime("%Y%m%d")
        if tz:
            return ";TZID=%s:%s" % (_zone_name(tz), d.astimezone(tz).strftime("%Y%m%dT%H%M%S"))
        return ":" + d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    events = []
    for e in stored:
        try:
            tz = zone_of(e)
            first, skipped = _family_raw(e)["DTSTART"][0], _family_raw(e)["exdates"]
            if not e["allDay"]:  # a day on its own means the occurrence on that day
                skipped = [x if isinstance(x, datetime) else datetime.combine(x, first.timetz()) for x in skipped]
            events.append((e, fmt(e["start"], e["allDay"], tz), fmt(e["end"], e["allDay"], tz), [fmt(x, e["allDay"], tz) for x in skipped]))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    for name, (tz, years) in sorted(zones.items()):
        lines += _ics_timezone(name, tz, max(min(years), 1970), datetime.now().year + 5)
    for e, start, end, skipped in events:
        lines += ["BEGIN:VEVENT", f"UID:{e['id']}@family-dashboard", f"DTSTAMP:{now}",
                  "DTSTART" + start, "DTEND" + end,
                  "SUMMARY:" + esc_ics(e["title"])]
        if e.get("location"):
            lines.append("LOCATION:" + esc_ics(e["location"]))
        if e.get("description"):
            lines.append("DESCRIPTION:" + esc_ics(e["description"]))
        if e.get("rrule"):
            lines.append("RRULE:" + e["rrule"])
            lines += ["EXDATE" + x for x in skipped]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---- reading dates and times out of plain email text ----

MONTH_NUM = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
WEEKDAY_RE = r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thur?s?|fri|sat|sun)"
WEEKDAY_NUM = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
REPLY_RE = re.compile(r"^(?:On|El)\b.{6,300}\b(?:wrote|escribi\u00f3)\s*:$", re.I)  # "On Sun, Dec 27, 2026 at 8:02 PM Ana wrote:"
HEADER_RE = re.compile(r"^\s*\*?(from|sent|to|cc|bcc|date|subject|reply-to)\*?\s*:", re.I)


def clean_subject(s):
    s = (s or "").strip()
    while True:
        n = re.sub(r"^\s*(fwd?|fw|re)\s*:\s*", "", s, flags=re.I)
        if n == s:
            return s.strip() or "Untitled"
        s = n


def strip_forward_headers(body):
    """Removes forwarded-message header blocks (From/Sent/To/Subject lines).
    Returns (text, forwarded_subject)."""
    lines = [l.lstrip("> ").rstrip() for l in (body or "").replace("\r\n", "\n").split("\n")]
    out, fwd_subject, i = [], None, 0
    while i < len(lines):
        l = lines[i]
        if re.match(r"^-{2,}\s*(forwarded message|original message)\s*-{2,}$", l.strip(), re.I) or \
                re.match(r"^begin forwarded message:?$", l.strip(), re.I):
            i += 1
            continue
        wrote = next((n for n in (1, 2, 3) if l[:3] in ("On ", "El ") and REPLY_RE.match(" ".join(x.strip() for x in lines[i:i + n]))), 0)
        if wrote:  # when the last email was sent, not when something happens; it can be split over lines
            i += wrote
            continue
        if HEADER_RE.match(l):
            j = i
            block = []
            while j < len(lines) and (HEADER_RE.match(lines[j]) or (block and lines[j].startswith((" ", "\t")) and lines[j].strip())):
                block.append(lines[j])
                j += 1
            keys = {HEADER_RE.match(b).group(1).lower() for b in block if HEADER_RE.match(b)}
            if len(block) >= 2 and "from" in keys and keys & {"sent", "date", "to", "subject"}:
                for b in block:
                    m = re.match(r"^\s*\*?subject\*?\s*:\s*(.+)$", b, re.I)
                    if m:
                        fwd_subject = m.group(1).strip()
            else:
                out += lines[i:j]
            i = j
            continue
        out.append(l)
        i += 1
    return "\n".join(out), fwd_subject


def _infer_year(m, d, now, year=None):
    if year:
        y = int(year)
        if y < 100:
            y += 2000
        return date(y, m, d)
    cand = date(now.year, m, d)
    if cand < now.date() - timedelta(days=60):
        cand = date(now.year + 1, m, d)
    return cand


DASH = "[-\u2010-\u2015\u2212]"
TO = r"\s*(?:" + DASH + r"|to|through|thru|until|till)\s*"
YEAR = r"(?:,?\s+((?:19|20)\d\d)\b)?"
NOT_TIME = r"(?!\d|:\d|\s*[ap]\.?m\b)"  # the number before "pm" is not a day
MONTH_DAY_RE = re.compile(r"\b" + MONTH_RE + r"\.?\s+(\d{1,2})" + NOT_TIME + r"(?:st|nd|rd|th)?(?:" + TO + "(?:" + MONTH_RE + r"\.?\s+)?(\d{1,2})" + NOT_TIME + r"(?:st|nd|rd|th)?\b)?" + YEAR, re.I)
TIME_NEXT_RE = re.compile(TO + r"\d{1,2}(?::\d\d)?\s*[ap]\.?m\b", re.I)
DAY_BEFORE_RE = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?$", re.I)
DAY_MONTH_RE = re.compile(r"\b(\d{1,2})(st|nd|rd|th)?\s+(of\s+)?" + MONTH_RE + r"\b" + YEAR, re.I)
SLASH = r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])"
SLASH_RE = re.compile(SLASH + "(?:" + TO + SLASH + ")?")
FRACTION_RE = re.compile(r"[\s-]*(?:price|off|cups?|hours?|hrs?|days?|miles?|mi|sizes?|dozen|inch(?:es)?|lbs?|pounds?|tsp|tbsp|teaspoons?|tablespoons?|gallons?|way|time|teaspoon|of)\b", re.I)
NEAR_DAY_RE = re.compile(r"\b(?:(today|tonight|tomorrow)|(?:(this|next)\s+)?" + WEEKDAY_RE + r")\b", re.I)


def find_dates(text, now):
    """Returns list of (start_index, end_index, first_date, last_date) in text order."""
    found = []

    def add(m, first, last=None):
        found.append((m.start(), m.end(), first, last if last and 0 < (last - first).days <= 31 else first))

    def number(m, group):
        return int(m.group(group)) if m.group(group) else None

    # Month D(-D)(, YYYY)
    for m in MONTH_DAY_RE.finditer(text):
        if TIME_NEXT_RE.match(text, m.end(2)) and DAY_BEFORE_RE.search(text[max(0, m.start() - 9):m.start()]):
            continue  # "14 January 6-8 pm"
        try:
            mon, mon2 = (MONTH_NUM[m.group(g)[:3].lower()] if m.group(g) else None for g in (1, 3))
            over = bool(mon2) and mon2 < mon  # December 30 to January 3: a year given is the last day's
            first = _infer_year(mon, int(m.group(2)), now, number(m, 5) and number(m, 5) - over)
            add(m, first, date(first.year + over, mon2 or mon, int(m.group(4))) if m.group(4) else None)
        except ValueError:
            pass
    taken = {i for f in found for i in range(f[0], f[1])}
    # D Month (YYYY)
    for m in DAY_MONTH_RE.finditer(text):
        month, after = m.group(4), text[m.end():m.end() + 12]
        if m.start(4) in taken:  # "Room 3, Jan 14" has only one day in it
            continue
        if month == "may" and not (m.group(2) or m.group(3) or m.group(5)) and not re.match(r"\s*(?:$|[\n.,;:)!?]|at\b|from\b|@)", after):
            continue  # "up to 4 may attend"
        try:
            add(m, _infer_year(MONTH_NUM[month[:3].lower()], int(m.group(1)), now, m.group(5)))
        except ValueError:
            pass
    # ISO YYYY-MM-DD
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        try:
            add(m, date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass
    # M/D(/YY), also as a range. Day first only when one of them can't be anything else, like 28/01/2027
    slashes = list(SLASH_RE.finditer(text))
    day_first = any(number(m, g) > 12 and number(m, g + 1) <= 12 and m.group(g + 2) for m in slashes for g in (1, 4) if m.group(g))
    for m in slashes:
        def day(g):
            a, b = number(m, g), number(m, g + 1)
            if day_first and m.group(g + 2):
                a, b = b, a
            return _infer_year(a, b, now, m.group(g + 2))
        if not m.group(3) and not m.group(6) and FRACTION_RE.match(text, m.end()):
            continue  # "kids eat 1/2 price"
        try:
            first = day(1)
            last = day(4) if m.group(4) else None
            if last and last < first and not m.group(6):  # 12/30-1/3
                last = date(last.year + 1, last.month, last.day)
            add(m, first, last)
        except ValueError:
            pass
    if not found:
        today = now.date()
        for m in NEAR_DAY_RE.finditer(text):
            if m.group(1):
                add(m, today + timedelta(days=m.group(1).lower() == "tomorrow"))
                continue
            weekday = WEEKDAY_NUM[m.group(3)[:3].lower()]
            if (m.group(2) or "").lower() == "next":  # the one in next week, counting weeks from Monday
                add(m, today + timedelta(days=7 - today.weekday() + weekday))
            else:
                add(m, today + timedelta(days=(weekday - today.weekday()) % 7))
    found.sort(key=lambda f: f[0])
    return found


US_ZONES = {"E": "America/New_York", "C": "America/Chicago", "M": "America/Denver", "P": "America/Los_Angeles"}
ZONE_ONE = r"(?:\s?\(?((?-i:[ECMP][SD]?T\b|(?:Eastern|Central|Mountain|Pacific)(?: Standard| Daylight)? [Tt]ime\b))\)?)?"  # capitals only: "et" and "pt" are also words
TIME_ONE = r"(\d{1,2})(?::(\d{2}))?\s?(a\.?m\b\.?|p\.?m\b\.?)?" + ZONE_ONE
TIME_RANGE_RE = re.compile(r"(?<![\d/:])" + TIME_ONE + TO + TIME_ONE + r"(?![\d/:])", re.I)


def _to_minutes(h, m, ap, default_pm=None):
    h, m = int(h), int(m or 0)
    if h > 23 or m > 59:
        return None
    if ap:
        pm = ap.lower().startswith("p")
        if h == 12:
            h = 0
        if pm:
            h += 12
    elif h <= 12 and default_pm is not None:
        if default_pm and h < 12:
            h += 12
    return h * 60 + m


def find_time(text):
    """Returns (start_minutes, end_minutes or None, time zone or None) or None. An end after midnight is
    more than a day's worth of minutes."""
    t = re.sub(r"\s+", " ", text)
    t = re.sub(r"\bnoon\b", "12:00 pm", t, flags=re.I)
    t = re.sub(r"\bmidnight\b", "12:00 am", t, flags=re.I)

    def zone(*found):
        return next((US_ZONES[z[0].upper()] for z in found if z), None)

    for m in TIME_RANGE_RE.finditer(t):
        h1, m1, ap1, z1, h2, m2, ap2, z2 = m.groups()
        if not (ap1 or ap2 or m1 or m2):
            continue  # "grades 3-5" is not a time
        clock24 = not ap1 and not ap2 and int(h1) > 12
        if not ap1 and ap2:
            # "6-8 pm" -> both pm, "11-1 pm" -> 11 am to 1 pm
            ap1 = ap2
            if int(h1) > int(h2) and int(h1) != 12:
                ap1 = "am" if ap2.lower().startswith("p") else "pm"
        s = _to_minutes(h1, m1, ap1, default_pm=None if ap1 else int(h1) <= 7)
        e = _to_minutes(h2, m2, ap2, default_pm=None if ap2 or clock24 else int(h2) <= 8)
        if s is not None and e is not None:
            if e < s and e + 1440 - s <= 720:  # 9 PM to 1 AM
                e += 1440
            return s, e if e > s else None, zone(z2, z1)
    m = re.search(r"(?<![\d/:])(\d{1,2})(?::(\d{2}))?\s?(a\.?m\b\.?|p\.?m\b\.?)" + ZONE_ONE, t, re.I)
    if m:
        s = _to_minutes(m.group(1), m.group(2), m.group(3))
        if s is not None:
            return s, None, zone(m.group(4))
    m = re.search(r"(?<![\d/:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])" + ZONE_ONE, t, re.I)
    if m:
        h = int(m.group(1))
        return _to_minutes(h, m.group(2), None, default_pm=(1 <= h <= 7)), None, zone(m.group(3))
    m = re.search(r"(?:\bat|@)\s?(\d{1,2})\b(?!\s?(?:/|\d|%|st|nd|rd|th))" + ZONE_ONE, t, re.I)
    if m and 1 <= int(m.group(1)) <= 12:
        h = int(m.group(1))
        return _to_minutes(h, 0, None, default_pm=(h <= 7)), None, zone(m.group(2))
    return None


# where a sentence ends, but not at the dot of "6 p.m. on Jan. 22"
SENTENCE_END_RE = re.compile(r"\n|(?<![ap]\.m)(?<!\bdr)(?<!\bst)(?<!\bmr)(?<!\bms)(?<!mrs)(?<!sept)" + "".join("(?<!\\b%s)" % m for m in MONTH_NUM) + r"[.!?](?=\s)", re.I)
DUE_RE = re.compile(r"\b(?:due(?! to\b)|deadline|rsvp|r\.s\.v\.p|no later than|expires?)\b|\b(?:by|before)\W*(?:" + WEEKDAY_RE + r"\W*)?$", re.I)


def pick_date(source, now):
    """The day an event is on, out of all the days in a text: (first day, last day, the time or None, is it only
    a deadline), or None. The first one, unless that is when something is due and another one isn't."""
    dates = find_dates(source, now)
    if not dates:
        return None
    ends = [m.end() for m in SENTENCE_END_RE.finditer(source)]
    choices = []
    for n, (i, j, first, last) in enumerate(dates[:50]):
        before, after = dates[n - 1][1] if n else 0, dates[n + 1][0] if n + 1 < len(dates) else len(source)
        begins, stops = max([e for e in ends if e <= i] or [0]), min([e for e in ends if e > j] or [len(source)])
        said = source[max(before, begins, i - 80):i]
        then = source[j:min(after, stops, j + 40)]
        if after < stops:  # "party January 9, money due January 5": that belongs to the next one
            then = re.sub(r"\b(?:due|deadline|rsvp)\W*(?:is|by|on|for)?\W*$", "", then, flags=re.I)
        due = bool(DUE_RE.search(said) or re.search(r"\b(?:due(?! to\b)|deadline)\b", then, re.I))
        choices.append((due, i, j, first, last, before, after, begins, stops))
    due, i, j, first, last, before, after, begins, stops = min(choices, key=lambda c: c[0])
    text = list(source)  # without the dates, so that "January 14 - 6:30 pm" isn't a time from 14 to 6:30
    for a, b, _, _ in dates:
        text[a:b] = "|" * (b - a)
    text = "".join(text)
    # the time in the same sentence, or else right after it, right before it, or anywhere close
    for a, b in ((max(begins, before, i - 200), min(stops, after, j + 200)), (j, min(after, j + 140)), (max(before, i - 60), i), (max(0, i - 60), j + 140)):
        tm = find_time(text[a:b])
        if tm:
            break
    return first, last, tm, due


def parse_event_text(subject, body, now=None):
    """Heuristic parser. Returns a list of event dicts (0 or 1)."""
    now = now or datetime.now().astimezone()
    text, fwd_subject = strip_forward_headers(tidy_text(body or ""))
    title = clean_subject(fwd_subject or subject)

    labels = {}
    for line in text.split("\n"):
        m = re.match(r"^\s*\*?\s*(when|date|dates|time|times|start|starts|starting|event date|date & time|date and time|where|location|venue|address|place|what|event|event name|title)\s*\*?\s*[:\-]\s*(.+)$", line, re.I)
        if m:
            key = m.group(1).lower()
            group = ("where" if key in ("where", "location", "venue", "address", "place") else
                     "what" if key in ("what", "event", "event name", "title") else "when")
            labels.setdefault(group, []).append(m.group(2).strip())
    when_text = " ".join(labels.get("when", []))[:2000]
    if labels.get("what"):
        title = labels["what"][0]

    picked = [pick_date(source, now) for source in (when_text, title + " " + (subject or ""), text) if source]
    picked = [p for p in picked if p]
    if not picked:
        return []
    d1, d2, tm, _ = min(picked, key=lambda p: p[3])  # the first one that isn't only a deadline
    tm = (find_time(when_text) if when_text else None) or tm
    location = labels["where"][0] if labels.get("where") else ""
    if not location:
        lm = re.search(r"\b(?:location|venue|address)\s*:\s*(.+)", text, re.I)
        location = lm.group(1).strip() if lm else ""
    desc = re.sub(r"\n{3,}", "\n\n", text).strip()[:1500]
    if tm is None or d2 != d1:
        return [{"title": title, "allDay": True, "start": d1, "end": d2 + timedelta(days=1),
                 "location": location, "description": desc}]
    s_min, e_min, zone = tm
    zone = _get_tz(zone)

    def at(minutes):
        t = datetime.combine(d1, datetime.min.time()) + timedelta(minutes=minutes)
        return (t.replace(tzinfo=zone) if zone else t).astimezone()
    start = at(s_min)
    return [{"title": title, "allDay": False, "start": start, "end": at(e_min) if e_min is not None else start + timedelta(hours=1),
             "location": location, "description": desc}]


def parse_with_claude(subject, body, cfg_inbox, now, zone=None):
    """Optional: asks Claude to read the email. Needs an Anthropic API key in config."""
    key = cfg_inbox.get("anthropic_api_key", "").strip()
    if not key:
        return None
    prompt = (
        "Read this forwarded email and pull out any calendar events in it. "
        f"Today is {now.strftime('%A, %B %d, %Y')} and the local time zone is {zone or now.tzname()}. "
        "Reply with JSON only, in this shape: "
        '{"events":[{"title":"short title","date":"YYYY-MM-DD","end_date":"YYYY-MM-DD or null",'
        '"start_time":"HH:MM 24h or null","end_time":"HH:MM 24h or null","location":"or empty","notes":"one line or empty"}]}. '
        'Use {"events":[]} if there is no event.\n\n'
        f"Subject: {subject}\n\n{body[:12000]}"
    )
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": cfg_inbox.get("claude_model", "claude-haiku-5-5"), "max_tokens": 800,
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        reply = json.loads(r.read())
    text = "".join(b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0)) if m else {"events": []}
    out = []
    for e in data.get("events", []):
        try:
            d1 = date.fromisoformat(e["date"])
            d2 = date.fromisoformat(e["end_date"]) if e.get("end_date") else d1
            if e.get("start_time"):
                hh, mm = map(int, e["start_time"].split(":"))
                start = datetime.combine(d1, datetime.min.time().replace(hour=hh, minute=mm)).astimezone()
                if e.get("end_time"):
                    eh, em = map(int, e["end_time"].split(":"))
                    end = datetime.combine(d2, datetime.min.time().replace(hour=eh, minute=em)).astimezone()
                    if end <= start:  # 9 PM to 1 AM
                        end = datetime.combine(d1 + timedelta(days=1), datetime.min.time().replace(hour=eh, minute=em)).astimezone()
                else:
                    end = start + timedelta(hours=1)
                out.append({"title": e.get("title") or clean_subject(subject), "allDay": False, "start": start,
                            "end": end, "location": e.get("location", ""), "description": e.get("notes", "")})
            else:
                out.append({"title": e.get("title") or clean_subject(subject), "allDay": True, "start": d1,
                            "end": d2 + timedelta(days=1), "location": e.get("location", ""),
                            "description": e.get("notes", "")})
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    return out


# ---- emailed invites ----
# An event from an invite keeps the invite's own ID ("invite"), its version ("sequence") and, when it is one
# changed day of a repeating event, the day it stands in for ("invite_day").
MAX_INVITES = 200  # events from one email; a team's season can come as one file


def invite_details(ev):
    """What make_family_event needs, from one event in a calendar file."""
    start, all_day = ev["DTSTART"]
    if "DTEND" in ev and isinstance(ev["DTEND"][0], datetime) == isinstance(start, datetime):
        end = ev["DTEND"][0]
    elif "DURATION" in ev and parse_duration(ev["DURATION"]):
        end = start + parse_duration(ev["DURATION"])
    else:
        end = start + (timedelta(days=1) if all_day else timedelta(hours=1))
    return {"title": ev.get("SUMMARY", "Untitled"), "all_day": all_day,
            "start": start if all_day else start.astimezone(), "end": end if all_day else end.astimezone(),
            "location": ev.get("LOCATION", ""), "description": ev.get("DESCRIPTION", ""), "exdates": ev["exdates"][:400],
            "rrule": ev["RRULE"] if "RRULE" in ev and _can_repeat(start, ev["RRULE"]) else None, "zone": None if all_day else _zone_name(start.tzinfo)}


def _same_day_key(v):
    """One way to write a day or a moment, whatever its time zone."""
    return v.astimezone(timezone.utc).isoformat() if isinstance(v, datetime) else v.isoformat()


def _happens(e, when):
    """Is when, a date or a moment, one of the stored event's days?"""
    try:
        raw = _family_raw(e)
        first = raw["DTSTART"][0]
        if isinstance(first, datetime) != isinstance(when, datetime):
            return False
        day = when.astimezone(first.tzinfo).date() if isinstance(when, datetime) else when
        repeats = "RRULE" in raw and _can_repeat(first, raw["RRULE"])
        days = expand_rrule(first, raw["RRULE"], day, day - timedelta(days=2)) if repeats else [first]
        return _key(when) in [_key(x) for x in days] and _key(when) not in [_key(x) for x in raw["exdates"]]
    except (KeyError, ValueError, TypeError, OverflowError):
        return False


def _invite_method(text):
    m = re.search(r"(?mi)^METHOD:\s*([A-Z]+)", text)
    return m.group(1).upper() if m else ""


ANSWERS = ("REPLY", "REFRESH", "COUNTER", "DECLINECOUNTER")


def invite_parts(texts):
    """The events in an email's calendar parts, as [(cancelled, day it changes or None, event)], whole events
    first. Google sends each invite twice in one email. An answer to an invite ("Sam accepted") gives none."""
    found = {}
    for text in dict.fromkeys(t.replace("\r\n", "\n").strip() for t in texts):
        method = _invite_method(text)
        if method in ANSWERS:
            continue
        for ev in parse_ics(text)[:MAX_INVITES]:
            day = ev["RECURRENCE-ID"][0] if "RECURRENCE-ID" in ev else None
            cancelled = method == "CANCEL" or ev.get("STATUS", "").strip().upper() == "CANCELLED"
            found[(ev.get("UID") or len(found), day and _same_day_key(day))] = (cancelled, day, ev)
    return sorted(found.values(), key=lambda f: f[1] is not None)


def apply_invites(data, parts, person, tagged, source):
    """Adds, changes or removes Family events the way an emailed invite says. A change or a cancellation finds
    its event by the invite's ID; only events that came from an email are ever touched.
    Returns what happened: {"added": [ids], "updated": [titles], "removed": [titles], "moved": [(id, old start, new start)], "old": bool, "unread": bool}"""
    done = {"added": [], "updated": [], "removed": [], "moved": [], "old": False, "unread": False}
    whole = set()  # the invites this email has all of

    def kept(uid):
        return [e for e in data["events"] if uid and e.get("invite") == uid and (e.get("source") or {}).get("type") == "email"]

    def pick(uid, day):
        return next((e for e in kept(uid) if e.get("invite_day") == day), None)

    def older(version, e):
        return e is not None and version is not None and version < e.get("sequence", 0)

    def label(e):
        when = _from_iso(e["start"])
        when = when.astimezone() if isinstance(when, datetime) else when
        return '"%s" (%s %d)' % (e["title"], when.strftime("%b"), when.day)

    def remove(e, day=None):
        done["removed"].append(label(dict(e, start=_iso(day)) if day else e))
        if not day:
            data["events"].remove(e)

    def skip_day(e, day):
        if _same_day_key(day) not in [_same_day_key(_from_iso(x)) for x in e.get("exdates", [])]:
            e.setdefault("exdates", []).append(_iso(day))

    def put(e, ev, uid, version, day):
        """Writes the event's details into the stored event e, or into a new one."""
        new = make_family_event(source=source, person=person, **invite_details(ev))
        if uid:
            new.update(invite=uid, sequence=version or 0)
        if day:
            new["invite_day"] = _same_day_key(day)
            for k in ("rrule", "zone", "exdates"):
                new.pop(k, None)
        if e is None:
            data["events"].append(new)
            done["added"].append(new["id"])
            return new
        if version is None or version <= e.get("sequence", 0):  # the same version again: days cancelled since then stay cancelled
            for x in e.get("exdates", []):
                skip_day(new, _from_iso(x))
        new.update(id=e["id"], added=e.get("added", new["added"]), sequence=max(version or 0, e.get("sequence", 0)))
        if not tagged:
            new["person"] = e.get("person") or person
        if new["start"] != e["start"]:
            done["moved"].append((e["id"], e["start"], new["start"]))
        for k in ("rrule", "zone", "exdates"):
            e.pop(k, None)
        e.update(new)
        done["updated"].append(e["title"])
        return e

    for cancelled, day, ev in parts:
        uid, version = ev.get("UID"), ev.get("SEQUENCE", "").strip()
        version = int(version) if re.fullmatch(r"\d{1,9}", version) else None
        series = pick(uid, None)
        if not cancelled and "DTSTART" not in ev:
            done["unread"] = True
        elif day is None:
            if older(version, series):
                done["old"] = True
            elif cancelled:
                for e in kept(uid):
                    remove(e)
            else:
                newer = series is not None and version is not None and version > series.get("sequence", 0)
                here = [_same_day_key(d) for _, d, other in parts if d and other.get("UID") == uid]
                whole.add(uid)
                series = put(series, ev, uid, version, None)
                for e in [e for e in kept(uid) if e.get("invite_day")]:  # days that were changed earlier
                    if newer and e["invite_day"] not in here and not _happens(series, _from_iso(e["invite_day"])):
                        remove(e)  # the event as a whole was moved since then, and isn't on that day any more
                    else:
                        skip_day(series, _from_iso(e["invite_day"]))
        else:
            one = pick(uid, _same_day_key(day))
            if older(version, one) or (uid not in whole and older(version, series)):
                done["old"] = True
            elif cancelled:
                if one:
                    remove(one)
                elif series and _happens(series, day):
                    remove(series, day)
                if series:
                    skip_day(series, day)
            else:
                if series:
                    skip_day(series, day)
                put(one, ev, uid, version, day)
    return done


EVERYONE_WORDS = ("everyone", "both", "family", "all", "us")


def get_people(cfg):
    return [{"id": p.get("id"), "name": p.get("name", "").strip(), "color": p.get("color", "#4f8cff"),
             "emails": [e.strip().lower() for e in p.get("emails", []) if e.strip()]}
            for p in cfg.get("people", []) if p.get("name", "").strip()]


def allowed_senders(cfg):
    inbox = cfg.get("email_inbox", {})
    allowed = {a.strip().lower() for a in inbox.get("allowed_senders", []) if a.strip()}
    for p in get_people(cfg):
        allowed.update(p["emails"])
    return allowed


def resolve_person(cfg, sender, subject, body):
    """Who an emailed event is for. A tag like [Sam], @Sam or #Sam in the subject
    or in the first lines you type above the forwarded email wins. Otherwise it's whoever
    the sender is. Unknown -> Everyone. Returns (person, subject_without_tag)."""
    people = get_people(cfg)
    names = [p["name"] for p in people]
    alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    words = "|".join(EVERYONE_WORDS)
    tag = re.compile(r"(?:\[\s*(" + (alts + "|" if alts else "") + words + r")\s*\]|[@#](" + (alts + "|" if alts else "") + words + r")\b)", re.I)

    def canon(word):
        for n in names:
            if n.lower() == word.lower():
                return n
        return "Everyone"

    m = tag.search(subject or "")
    if m:
        clean = (subject[:m.start()] + subject[m.end():]).strip()
        clean = re.sub(r"\s{2,}", " ", re.sub(r"^\s*[-:]\s*|\s*[-:]\s*$", "", clean))
        return canon(m.group(1) or m.group(2)), clean, "tag"
    first_lines = []
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if re.match(r"^-{2,}\s*(forwarded|original) message", line.strip(), re.I) or HEADER_RE.match(line):
            break
        if line.strip():
            first_lines.append(line)
        if len(first_lines) >= 3:
            break
    m = tag.search(" ".join(first_lines))
    if m:
        return canon(m.group(1) or m.group(2)), subject, "tag"
    for p in people:
        if sender in p["emails"]:
            return p["name"], subject, "sender"
    return "Everyone", subject, "default"


NEW_LINE_TAGS = ("br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "ul", "ol", "hr", "blockquote", "section", "article")
TAG_RE = re.compile(r"</?([a-zA-Z][a-zA-Z0-9]*)")
SKIP_END_RE = {name: re.compile("</%s" % name, re.I) for name in ("script", "style", "title")}
READ_LIMIT = 100_000  # characters of an email that are looked through for a date


def html_to_text(page):
    """What an HTML email says. Goes through it once: searching from every "<" again took 20 seconds on a made-up one."""
    out, at = [], 0
    while True:
        tag = page.find("<", at)
        out.append(re.sub(r"\s+", " ", page[at:] if tag < 0 else page[at:tag]))
        if tag < 0:
            break
        name = TAG_RE.match(page, tag)
        if page.startswith("<!--", tag):
            end, after = page.find("-->", tag + 4), 3
        elif name or page.startswith(("<!", "<?"), tag):
            end, after = page.find(">", tag), 1
        else:  # a plain "less than"
            out.append("<")
            at = tag + 1
            continue
        if end < 0:
            break
        at = end + after
        name = name.group(1).lower() if name else ""
        if name in SKIP_END_RE and page[tag + 1] != "/":
            close = SKIP_END_RE[name].search(page, at)
            if not close:
                break
            at = close.start()
        out.append("\n" if name in NEW_LINE_TAGS else " " if name in ("td", "th") else "")
    return tidy_text(html.unescape("".join(out)))


def tidy_text(text):
    text = re.sub("[\u200b\u200c\u200d\u2060\ufeff\u00ad]", "", text.replace("\r\n", "\n").replace("\r", "\n"))  # characters that don't show
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r"\n ?(?:\n ?){2,}", "\n\n", text)[:READ_LIMIT]


def _email_text(msg, now=None):
    """Returns (what the email says, its calendar parts). The HTML version is used when there is no plain
    one, or when only the HTML one has a date."""
    plain, page, ics_parts = "", "", []
    for part in msg.walk():
        ctype = part.get_content_type()
        calendar = ctype == "text/calendar" or (part.get_filename() or "").lower().endswith(".ics")
        if part.is_multipart() or not (calendar or ctype in ("text/plain", "text/html")):
            continue
        try:
            payload = part.get_content()
        except Exception:
            payload = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8", "replace")
        if calendar:
            ics_parts.append(payload)
        elif ctype == "text/plain" and not plain.strip():
            plain = tidy_text(payload)
        elif ctype == "text/html" and not page.strip():
            page = html_to_text(payload)
    now = now or datetime.now().astimezone()
    if page.strip() and (not plain.strip() or (not find_dates(plain, now) and find_dates(page, now))):
        plain = page
    return plain, ics_parts


# ---- who an email is really from ----

def _header(msg, name, limit=2000):
    """One header as text, from the first one with that name. Reading a made-up one can take seconds or fail,
    so a very long one counts as missing."""
    raw = next((str(v) for n, v in msg.raw_items() if n.lower() == name.lower()), "")
    if len(raw) > limit:
        return ""
    try:
        return re.sub(r"\s+", " ", str(msg.get(name) or "")).strip()
    except Exception:
        return ""


def _sender_and_subject(msg):
    text = _header(msg, "From")
    try:  # the address itself, never one written into the name next to it
        known = msg["From"].addresses if text else ()
        sender = known[0].addr_spec if len(known) == 1 else ""
    except Exception:
        sender = parseaddr(text)[1]
    return sender.lower()[:320], _header(msg, "Subject")[:500]


def _related(a, b):
    """The same domain, or one is part of the other, like mail.example.com and example.com."""
    a, b = a.lower().strip(".<>\"' "), b.lower().strip(".<>\"' ")
    small, big = sorted((a, b), key=len)
    parts = small.split(".")
    if len(parts) < 2 or (len(parts) == 2 and len(parts[1]) == 2 and parts[0] in ("co", "com", "org", "net", "edu", "gov", "gob", "ac", "or", "ne")):
        return a == b  # co.uk is not one family's domain
    return a == b or big.endswith("." + small)


def _auth_results(text, quotes_in_notes):
    """[(method, result, details)] from an Authentication-Results header, without its quoted texts and its
    (notes): the sender can choose words in those. None if they don't add up."""
    out, depth, quoted, skip = [], 0, False, False
    for ch in text:
        if skip:
            skip = False
        elif ch == "\\" and (quoted or depth):
            skip = True
        elif ch == '"' and (not depth or quotes_in_notes):
            quoted = not quoted
        elif quoted:
            pass
        elif ch == "(":
            depth += 1
            out.append(" ")
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif not depth:
            out.append(ch)
    if depth or quoted:
        return None
    found = []
    for piece in "".join(out).lower().split(";"):
        m = re.match(r" *(dmarc|dkim|spf) *= *([a-z]+)", piece)
        if m:
            found.append((m.group(1), m.group(2), dict(re.findall(r"\b([a-z]+\.[a-z]+) *= *([^ ]+)", piece[m.end():]))))
    return found


def confirmed_sender(msg, sender):
    """Anyone can write any address in From. The family's mail service checks it and says what it found in a
    header at the very top; the ones below can come from the sender. Returns "pass", "fail", "none" when it
    had nothing to go by, or "missing" without such a header, like in an email from the dashboard's own address."""
    headers = [re.sub(r"\s+", " ", str(v)) for n, v in msg.raw_items() if n.lower() == "authentication-results"][:1]
    if not headers:
        return "missing"
    if len(headers[0]) > 10_000 or len([n for n, _ in msg.raw_items() if n.lower() == "from"]) != 1:
        return "fail"
    domain, said = sender.rsplit("@", 1)[-1], []
    for quotes_in_notes in (True, False):  # services differ in this, so both ways of reading it have to agree
        results = _auth_results(headers[0], quotes_in_notes)
        if results is None:
            return "fail"
        dmarc = [(r, d) for m, r, d in results if m == "dmarc" and r in ("pass", "fail", "reject", "quarantine")]
        if dmarc:
            good = all(r == "pass" and _related(d.get("header.from", domain), domain) for r, d in dmarc)
        elif results:
            good = any(r == "pass" and any(_related(d[k].rsplit("@", 1)[-1], domain) for k in keys if k in d)
                       for m, r, d in results for keys in [{"dkim": ("header.i", "header.d"), "spf": ("smtp.mailfrom",)}.get(m, ())])
            if all(m == "dmarc" for m, _, _ in results):  # "none": it has nothing to go by
                good = None
        else:
            good = None
        said.append({True: "pass", False: "fail", None: "none"}[good])
    return said[0] if said[0] == said[1] else "fail"


import smtplib
from email.utils import make_msgid

MAX_NOTICES = 10  # a day, to everyone together
AUTOMATED_SENDER_RE = re.compile(r"(no-?reply|do-?not-?reply|mailer-daemon|postmaster|bounce|notifications?@|newsletter|marketing|info@)", re.I)


def _looks_automated(msg, sender):
    if AUTOMATED_SENDER_RE.search(sender or ""):
        return True
    if any(n.lower() in ("list-unsubscribe", "list-id") for n, _ in msg.raw_items()):
        return True
    return (_header(msg, "Auto-Submitted") or "no").lower() != "no" or _header(msg, "Precedence").lower() in ("bulk", "list", "junk")


def send_not_added_notice(cfg, msg, sender):
    """Replies to a sender who isn't on the allowed list, if Settings says so. Never says anything from their
    email back, and only answers a confirmed sender: the others may have nothing to do with it.
    Returns a short note for the log."""
    inbox = cfg.get("email_inbox", {})
    if not inbox.get("bounce_unknown_senders", False):
        return "no notice sent (turned off)"
    me = (inbox.get("username") or "").strip().lower()
    password = (inbox.get("app_password") or "").replace(" ", "")
    if not me or not password or not sender or sender == me:
        return "no notice sent"
    if _looks_automated(msg, sender):
        return "no notice sent (automated email)"
    if confirmed_sender(msg, sender) != "pass":
        return "no notice sent (sender not confirmed)"
    now = datetime.now().astimezone()
    with _family_lock:
        sent = _load_family().get("notices_sent") or {}

    def recent(told, days=1):
        try:
            return now - datetime.fromisoformat(told) < timedelta(days=days)
        except (TypeError, ValueError):
            return False
    if recent(sent.get(sender)):
        return "no notice sent (already told them today)"
    if len([t for t in sent.values() if recent(t)]) >= MAX_NOTICES:
        return "no notice sent (enough for today)"

    def remember(data):
        kept = {k: v for k, v in (data.get("notices_sent") or {}).items() if recent(v, 7)}  # forget old ones so the file stays small
        data["notices_sent"] = dict(kept, **{sender: now.isoformat()})
    change_family(remember)  # before sending: if this can't be saved, nobody gets a notice at every check
    reply = email.message.EmailMessage()
    reply["From"] = me
    reply["To"] = sender
    reply["Subject"] = "Your email was not added"
    reply["Auto-Submitted"] = "auto-replied"
    reply["Message-ID"] = make_msgid()
    if re.fullmatch(r"<[\w.+=@$-]{3,200}>", _header(msg, "Message-ID"), re.A):
        reply["In-Reply-To"] = reply["References"] = _header(msg, "Message-ID")
    reply.set_content(
        "Hi,\n\n"
        "This address only adds events to a family calendar for people on its list, "
        "so your email was not added.\n\n"
        "If you should be on the list, ask the family to add your email address.\n\n"
        "This is an automatic reply. You'll get it at most once a day.\n")
    try:
        with smtplib.SMTP_SSL(inbox.get("smtp_host", "smtp.gmail.com"), int(inbox.get("smtp_port", 465)), timeout=20,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(me, password)
            smtp.send_message(reply)
    except Exception as e:
        return f"could not send a notice ({e})"
    return "sent them a not-added notice"


# ---- from an email to an event ----

def _email_id(msg):
    return _header(msg, "Message-ID", 1000)[:300]


def seen_email(msg, mark=""):
    """Was this very email handled already? It comes again when the connection drops before it's marked as read."""
    with _family_lock:
        return bool(_email_id(msg)) and mark + _email_id(msg) in (_load_family().get("seen_emails") or [])


def _remember_email(data, email_id):
    if email_id:
        data["seen_emails"] = ([email_id] + [x for x in data.get("seen_emails") or [] if x != email_id])[:300]


def may_be_forged(msg, sender, inbox):
    """Gmail checks everything that comes from outside, so there only the dashboard's own emails go without a result.
    Some other services never say what they found; a family that uses one keeps getting its emails read."""
    result = confirmed_sender(msg, sender)
    if result != "missing":
        return result != "pass"
    gmail = re.search(r"(^|\.)(gmail|googlemail)\.com$", str(inbox.get("imap_host") or "imap.gmail.com").strip().lower())
    return bool(gmail) and sender != str(inbox.get("username") or "").strip().lower()


def screen_email(msg, cfg, notify=True):
    """Decides from the headers alone if an email may be read. Returns None if so, or else what was done with it."""
    sender, subject = _sender_and_subject(msg)
    if sender not in allowed_senders(cfg):
        note = send_not_added_notice(cfg, msg, sender) if notify else "no notice sent"
        log_inbox(sender, subject, f"Ignored: sender is not on the allowed list; {note}")
        return "ignored"
    if seen_email(msg):
        return "repeat"
    if may_be_forged(msg, sender, cfg.get("email_inbox") or {}):
        if seen_email(msg, "unverified "):
            return "repeat"
        person, subject, reason = resolve_person(cfg, sender, subject, "")

        def note_it(data):
            _add_to_log(data, sender, subject, "Not added: it claims to be from this address, but the mail service couldn't confirm it",
                        person=person, status="unverified", reason=reason)
            _remember_email(data, "unverified " + _email_id(msg))
        change_family(note_it)
        return "unverified"
    return None


def process_email_message(msg, cfg, check_sender=True, notify=True):
    """msg: email.message.EmailMessage. Adds events to the family calendar. Returns what happened in a word."""
    done = screen_email(msg, cfg, notify) if check_sender else None
    return done or add_from_email(msg, cfg)


def add_from_email(msg, cfg):
    """Reads an email that passed screen_email, and saves all it changes in one go. Raises only NotSaved."""
    inbox, now = cfg.get("email_inbox", {}), datetime.now().astimezone()
    sender, subject = _sender_and_subject(msg)
    person, reason, body, ics_parts, invites, found, method = "Everyone", None, "", [], [], [], ""
    nothing = "No date found, nothing added"
    try:
        body, ics_parts = _email_text(msg, now)
        person, subject, reason = resolve_person(cfg, sender, subject, body)
        if ics_parts:
            invites, method = invite_parts(ics_parts), "calendar invite"
        else:
            if inbox.get("use_claude") and inbox.get("anthropic_api_key"):
                try:
                    found, method = parse_with_claude(subject, body, inbox, now, cfg.get("timezone")) or [], "Claude"
                except Exception as e:
                    _log("Claude couldn't read an email, so the built-in reader did (%s)" % e)
            if not found:
                found, method = parse_event_text(subject, body, now), "built-in reader"
    except Exception as e:  # an email nobody can read must not stop the ones after it
        _log("Couldn't read an email: %s" % e)
        nothing = "This email couldn't be read, nothing added"
    source, moved = {"type": "email", "from": sender, "subject": subject, "method": method}, []

    def count(n):
        return "%d event%s" % (n, "" if n == 1 else "s")

    def save(data):
        _remember_email(data, _email_id(msg))
        added, notes, outcome, missing = [], [], "added", nothing
        if ics_parts:
            done = apply_invites(data, invites, person, reason == "tag", source)
            added = done["added"]
            if done["updated"]:
                notes.append("Updated " + count(len(done["updated"])) + ": " + ", ".join(done["updated"][:5]))
            if done["removed"]:
                notes.append("Removed " + count(len(done["removed"])) + ": " + ", ".join(done["removed"][:5]))
            moved.extend(done["moved"])
            outcome = "added" if added else "updated" if done["updated"] else "removed" if done["removed"] else "nothing"
            if outcome == "nothing":
                if done["old"]:
                    notes.append("An older version of an invite, nothing was changed")
                elif invites and not done["unread"]:
                    notes.append("A cancelled event that isn't on the Family calendar, nothing was changed")
                elif any(_invite_method(t) in ANSWERS for t in ics_parts):
                    notes.append("An answer to an invite, nothing to add")
                else:  # not guessed from the text around it
                    missing = "The invite couldn't be read, nothing added"
        else:
            for ev in found[:10]:
                one = make_family_event(ev["title"], ev["start"], ev["end"], ev["allDay"], ev.get("location", ""), ev.get("description", ""), person=person, source=source)
                data["events"].append(one)
                added.append(one["id"])
        if added:
            notes.insert(0, "Added %s for %s (%s)" % (count(len(added)), person, method))
        elif not notes:
            _add_to_log(data, sender, subject, missing, person=person, status="no-date", reason=reason, preview=body)
            return "no-date"
        _add_to_log(data, sender, subject, "; ".join(notes), added, person, status="review" if added and reason != "tag" else "done", reason=reason, preview=body)
        return outcome
    try:
        outcome = change_family(save)
    except NotSaved:
        raise
    except Exception as e:  # an invite with a day in the year 1, for example. Nothing of it was saved
        _log("Couldn't use an emailed invite: %s" % e)
        ics_parts, nothing, moved = [], "The invite couldn't be read, nothing added", []
        outcome = change_family(save)
    for event_id, old, new in moved:
        try:
            move_overrides(event_id, old, new)
        except OSError as e:
            _log("Couldn't move an event's color to its new day: %s" % e)
    return outcome


# ---- people and allowed senders, edited from the dashboard ----

def clean_people(people_in):
    people, names = [], set()
    for p in people_in or []:
        name = str(p.get("name") or "").strip()[:30]
        if not name or name.lower() in names or name.lower() == "everyone":
            continue
        names.add(name.lower())
        color = p.get("color") if HEX_RE.match(str(p.get("color", ""))) else "#4f8cff"
        emails = []
        for e in p.get("emails") or []:
            e = str(e).strip().lower()
            if EMAIL_RE.match(e) and e not in emails:
                emails.append(e)
        people.append({"id": p.get("id"), "name": name, "color": color, "emails": emails[:10]})
    return people


# ---- permanent ids, so that a new name isn't taken for a new person, calendar or filter ----

NAMED = {  # what Settings can change in each; anything else in there is kept as it is
    "people": ("id", "name", "color", "emails"), "calendars": ("id", "name", "color", "ics", "source", "quiet", "person"),
    "filters": ("id", "name", "color", "emoji")}


def _new_id():
    return uuid.uuid4().hex[:8]


def settle_ids(kind, items, old):
    """Finds the old entry each new one stands for: by id, or for a page from before there were ids by link or
    name (only the Family calendar has a source). Gives new ones an id. Returns the new names, {old name: new name}."""
    left, renamed = [o for o in old or [] if isinstance(o, dict)], {}

    def take(item, key):
        found = next((n for n, o in enumerate(left) if item.get(key) and o.get(key) == item[key]), None)
        if found is None:
            return False
        o = left.pop(found)
        item["id"] = o.get("id") or _new_id()
        for k, v in o.items():
            if k not in NAMED[kind]:
                item.setdefault(k, v)
        if o.get("name") and o["name"] != item["name"]:
            renamed[o["name"]] = item["name"]
        return True
    todo = list(items)
    for key in ("id", "ics", "source", "name"):
        todo = [i for i in todo if not take(i, key)]
    for item in todo:
        item["id"] = _new_id()
    return renamed


def give_ids(cfg):
    """Once, at the first start of 1.4.3: ids for everyone and everything set up before, after a backup."""
    def missing(c):
        return [x for kind in NAMED for x in c.get(kind) or [] if isinstance(x, dict) and not x.get("id")]
    if not cfg.get("setup_complete") or not missing(cfg):
        return cfg
    try:
        backup_now("before-update")
        with _config_lock:
            new = load_config()
            for x in missing(new):
                x["id"] = _new_id()
            write_config(new)
        return new
    except Exception as e:  # everything still works by name; the next start tries again
        _log("Couldn't give people and calendars their ids: %s" % e)
        return cfg


@contextlib.contextmanager
def carried_names(old_calendars, people=None, calendars=None, filters=None):
    """What the family saved under a person's, a calendar's or a filter's old name goes along to the new one:
    whose event it is, colors, hidden events, filter tags and the countdown. All at once, so two can trade
    names. Save the settings inside it: if that fails, everything is put back."""
    with _family_lock, _ov_lock, _board_lock:
        files = []  # (path, before, after, indent)
        if people:
            before = _load_family()
            after = copy.deepcopy(before)
            for e in after["events"] + after["inbox_log"]:
                if e.get("person") in people:
                    e["person"] = people[e["person"]]
            files.append((FAMILY_PATH, before, after, 2))
        if calendars or filters:
            before = load_overrides()
            names = [c.get("name", "Calendar") for c in old_calendars or []]
            after = _rekeyed(before, lambda key: _renamed_key(key, names, calendars or {}))
            for key in before:
                if names.count(_calendar_of(key, names)) > 1:  # another calendar still has the old name, and it could be that one's
                    after.setdefault(key, before[key])
            for key, entry in after.items():
                if filters and entry.get("filters"):
                    after[key] = dict(entry, filters=list(dict.fromkeys(filters.get(n, n) for n in entry["filters"])))
            files.append((OVERRIDES_PATH, before, after, 1))
        if filters:
            before = read_data(BOARD_PATH)
            after = copy.deepcopy(before)
            if (after.get("countdown") or {}).get("filter") in filters:
                after["countdown"]["filter"] = filters[after["countdown"]["filter"]]
            files.append((BOARD_PATH, before, after, 1))
        written = []
        try:
            for path, before, after, indent in files:
                if after != before:
                    write_json(path, after, indent)
                    written.append((path, before, indent))
            yield
        except BaseException:
            for path, before, indent in written:
                try:
                    write_json(path, before, indent)
                except OSError as e:
                    _log("Couldn't put %s back: %s" % (os.path.basename(path), e))
            raise


def _calendar_of(key, names):
    """Which calendar an on-screen change belongs to. Keys are calendar|event or calendar|event|start, and card|widget for cards."""
    if key.startswith("card|") and key[5:] in WIDGETS:
        return None
    return next((n for n in sorted(names, key=len, reverse=True) if key.startswith(n + "|")), None)


def _renamed_key(key, names, renamed):
    name = _calendar_of(key, names)
    return renamed[name] + key[len(name):] if name in renamed else key


@changes_config
def save_people(people_in, senders_in):
    cfg = load_config()
    people = clean_people(people_in)
    taken = {e for p in people for e in p["emails"]}
    senders = []
    for e in senders_in or []:
        e = str(e).strip().lower()
        if EMAIL_RE.match(e) and e not in taken and e not in senders:
            senders.append(e)
    renamed = settle_ids("people", people, cfg.get("people"))
    for c in cfg.get("calendars") or []:
        if c.get("person") in renamed:
            c["person"] = renamed[c["person"]]
    cfg["people"] = people
    cfg.setdefault("email_inbox", {})["allowed_senders"] = senders
    with carried_names(cfg.get("calendars"), people=renamed):
        write_config(cfg)
    return cfg


def inbox_action(item_id, action, body):
    item = get_inbox_item(item_id)
    if not item:
        return {"error": "That email isn't in the inbox anymore."}, 404
    cfg = load_config()
    names = [p["name"] for p in get_people(cfg)] + ["Everyone"]
    if action == "assign":
        who = body.get("person")
        if who not in names:
            return {"error": "Pick someone from the list."}, 400
        for ev_id in item.get("added", []):
            update_family_event(ev_id, person=who)
        close_inbox_item(item_id, note=f"Filed for {who}", person=who)
        return {"ok": True}, 200
    if action == "dismiss":
        close_inbox_item(item_id, note=body.get("note") or "Dismissed")
        return {"ok": True}, 200
    return {"error": "Unknown action."}, 400


def imap_connect(host, port=993, timeout=30):
    """Always with a time limit: a mail server that stopped answering used to stop email checks for good.
    The server's certificate is checked, so the password only goes to the real one."""
    context = ssl.create_default_context()
    try:
        return imaplib.IMAP4_SSL(host or "imap.gmail.com", int(port or 993), ssl_context=context, timeout=timeout)
    except TypeError:  # Python 3.8 and older
        return imaplib.IMAP4_SSL(host or "imap.gmail.com", int(port or 993), ssl_context=context)


def _imap_get(conn, num, what):
    _, answer = conn.fetch(num, "(BODY.PEEK[%s])" % what)
    raw = next((p[1] for p in answer or [] if isinstance(p, tuple)), None)
    return email.message_from_bytes(raw, policy=email.policy.default) if raw else None


def check_imap(cfg):
    inbox = cfg.get("email_inbox", {})
    if not inbox.get("enabled") or not inbox.get("username") or not inbox.get("app_password"):
        return
    conn, unsaved = imap_connect(inbox.get("imap_host"), inbox.get("imap_port")), None
    try:
        conn.login(inbox["username"], inbox["app_password"].replace(" ", ""))
        conn.select(inbox.get("folder", "INBOX"))
        typ, data = conn.search(None, "UNSEEN")
        for num in (data[0].split() if data and data[0] else [])[:20]:
            msg = _imap_get(conn, num, "HEADER")  # only the headers, until it's clear who sent it
            try:
                if msg is not None and screen_email(msg, cfg) is None:
                    msg = _imap_get(conn, num, "")
                    if msg is not None:
                        add_from_email(msg, cfg)
                if msg is None:
                    continue  # the server didn't send it this time
            except NotSaved as e:  # it stays unread, and is tried again at the next check
                unsaved = e
                continue
            except (imaplib.IMAP4.error, OSError):
                raise  # the connection is gone; the rest waits for the next check
            except Exception as e:
                _log("Couldn't handle an email: %s" % e)
            conn.store(num, "+FLAGS", "\\Seen")
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    if unsaved:
        raise unsaved


def check_drop_folder(cfg):
    """Any .eml or .txt file saved into the inbox_drop folder is read once, then moved to inbox_drop/done
    (or inbox_drop/failed if it can't be read)."""
    os.makedirs(DROP_DIR, exist_ok=True)
    for name in sorted(os.listdir(DROP_DIR)):
        path = os.path.join(DROP_DIR, name)
        if not os.path.isfile(path) or not name.lower().endswith((".eml", ".txt")):
            continue
        try:
            with open(path, "rb") as f:
                raw = f.read()
            if name.lower().endswith(".txt"):
                text = raw.decode("utf-8", "replace")
                first, _, rest = text.partition("\n")
                msg = email.message.EmailMessage()
                msg["Subject"] = re.sub(r"^subject:\s*", "", first.strip(), flags=re.I)
                msg["From"] = "drop-folder@local"
                msg.set_content(rest)
            else:
                msg = email.message_from_bytes(raw, policy=email.policy.default)
            process_email_message(msg, cfg, check_sender=False)
            folder = "done"
        except NotSaved:
            raise  # the file stays where it is, for the next try
        except Exception as e:
            _log("Couldn't read %s from inbox_drop: %s" % (name, e))
            folder = "failed"
        os.makedirs(os.path.join(DROP_DIR, folder), exist_ok=True)
        os.replace(path, os.path.join(DROP_DIR, folder, f"{int(time.time())}-{name}"))


def inbox_worker():
    last_imap = 0
    while True:
        try:
            cfg = load_config()
            try:
                check_drop_folder(cfg)
            except NotSaved:
                raise
            except OSError as e:  # the folder itself is the problem; email still gets checked
                _log("inbox_drop problem: %s" % e)
            every = max(1, float(cfg.get("email_inbox", {}).get("check_every_minutes", 2))) * 60
            if time.time() - last_imap >= every:
                last_imap = time.time()
                check_imap(cfg)
                health_set("email")
        except NotSaved as e:
            health_set("email", "An email couldn't be saved", e, "email-save")
            _log("An email couldn't be saved: %s" % e)
        except ssl.SSLCertVerificationError as e:
            health_set("email", "The mail server couldn't be verified", e, "email-cert")
            _log("The mail server couldn't be verified: %s" % e)
        except imaplib.IMAP4.error as e:
            health_set("email", "Email sign-in failed", e)
            _log("Email sign-in problem: %s" % e)
        except Exception as e:
            health_set("email", "Email forwarding can't connect", e, "email-net")
            _log("Email check problem: %s" % e)
        time.sleep(20)


# ---------------------------------------------------------------------------
# Web server
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Per-entry display changes made on the tablet (color, emoji, hidden)
# ---------------------------------------------------------------------------

BOARD_PATH = os.path.join(HERE, "board.json")
_board_lock = threading.Lock()
WIDGETS = ("clock", "weather", "flights", "upnext", "countdown", "note", "meals", "hue", "world")
DEFAULT_BOARD = {
    "layout": ["clock", "weather", "flights"],
    "note": {"text": "", "updated": ""},
    "meals": {},
    "meal_recent": [],
    "countdown": {"mode": "date", "label": "", "date": "", "emoji": "", "filter": ""},
    "world": [{"zone": "America/Los_Angeles", "label": "Los Angeles"}, {"zone": "America/New_York", "label": "New York"}, {"zone": "Europe/London", "label": "London"}],
}


def load_board():
    b = copy.deepcopy(DEFAULT_BOARD)
    b.update({k: v for k, v in read_data(BOARD_PATH).items() if k in DEFAULT_BOARD})
    b["layout"] = [w for w in b.get("layout", []) if w in WIDGETS]
    return b


def save_board(body):
    """Saves the side widgets and what they show: layout, family note, meals, countdown, world clocks."""
    with _board_lock:
        b = load_board()
        if "layout" in body:
            lay = [w for w in (body.get("layout") or []) if w in WIDGETS]
            seen = []
            for w in lay:
                if w not in seen:
                    seen.append(w)
            if 1 <= len(seen) <= 4:
                b["layout"] = seen
        if "note" in body:
            b["note"] = {"text": str((body.get("note") or {}).get("text") or "")[:2000],
                         "updated": datetime.now().astimezone().isoformat(timespec="minutes")}
        if "meal" in body:
            m = body.get("meal") or {}
            day = str(m.get("date") or "")[:10]
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                text = str(m.get("text") or "").strip()[:80]
                meals = dict(b.get("meals") or {})
                if text:
                    meals[day] = {"text": text, "emoji": str(m.get("emoji") or "").strip()[:8]}
                    recent = [r for r in (b.get("meal_recent") or []) if r.get("text", "").lower() != text.lower()]
                    b["meal_recent"] = ([{"text": text, "emoji": meals[day]["emoji"]}] + recent)[:16]
                else:
                    meals.pop(day, None)
                cutoff = (date.today() - timedelta(days=45)).isoformat()
                b["meals"] = {k: v for k, v in meals.items() if k >= cutoff}
        if "countdown" in body:
            c = body.get("countdown") or {}
            cd_date = str(c.get("date") or "")[:25]
            b["countdown"] = {"mode": "filter" if c.get("mode") == "filter" else "date",
                              "label": str(c.get("label") or "").strip()[:60], "date": cd_date,
                              "emoji": str(c.get("emoji") or "").strip()[:8], "filter": str(c.get("filter") or "").strip()[:30]}
        if "world" in body:
            zones = []
            for z in (body.get("world") or [])[:4]:
                zone = str((z or {}).get("zone") or "")
                if re.fullmatch(r"[A-Za-z_]+(/[A-Za-z_+\-]+){0,2}", zone):
                    zones.append({"zone": zone, "label": str(z.get("label") or zone.split("/")[-1].replace("_", " "))[:30]})
            b["world"] = zones
        _write_board(b)
        return b


def _write_board(b):
    write_json(BOARD_PATH, b)



# ---------------------------------------------------------------------------
# Philips Hue. Talks to the Hue Bridge on the home network (local API, no
# cloud account). Pairing needs the round button on the bridge pressed first.
# ---------------------------------------------------------------------------
class HueError(Exception):
    pass


def _hue_cfg():
    return dict(load_config().get("hue") or {})


def _hue_call(method, path, body=None, ip=None, timeout=6):
    h = _hue_cfg()
    ip = ip or h.get("bridge_ip")
    if not ip:
        raise HueError("No Hue Bridge yet.")
    url = "http://%s%s" % (ip, path)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HueError("Can't reach the Hue Bridge at %s. Is the tablet on the same Wi-Fi? (%s)" % (ip, getattr(e, "reason", e)))


def hue_discover():
    try:
        found = json.loads(http_get("https://discovery.meethue.com/", timeout=8).decode("utf-8"))
        return [f.get("internalipaddress") for f in found if f.get("internalipaddress")]
    except Exception:
        return []


def hue_pair(ip=None):
    ip = str(ip or "").strip()
    if ip and not re.fullmatch(r"[0-9a-zA-Z.\-:]{3,60}", ip):
        return {"ok": False, "error": "That bridge address doesn't look right."}
    ips = [ip] if ip else hue_discover()
    if not ips:
        return {"ok": False, "error": "Couldn't find a Hue Bridge automatically. Type its address (Hue app, Settings, Bridges, tap the bridge, IP address)."}
    last = ""
    for addr in ips:
        try:
            r = _hue_call("POST", "/api", {"devicetype": "family_dashboard#tablet"}, ip=addr)
        except HueError as e:
            last = str(e)
            continue
        r = r[0] if isinstance(r, list) and r else {}
        if "success" in r:
            with _config_lock:
                cfg = load_config()
                cfg["hue"] = {"bridge_ip": addr, "username": r["success"]["username"], "rooms": []}
                write_config(cfg)
            return {"ok": True, "bridge_ip": addr}
        err = r.get("error") or {}
        if err.get("type") == 101:
            return {"ok": False, "need_button": True, "bridge_ip": addr, "error": "Press the round button on top of the Hue Bridge, then tap Connect again within 30 seconds."}
        last = err.get("description") or "The bridge said no."
    return {"ok": False, "error": last}


@changes_config
def hue_forget():
    cfg = load_config()
    cfg.pop("hue", None)
    write_config(cfg)
    return {"ok": True}


def hue_set_rooms(rooms):
    with _config_lock:
        cfg = load_config()
        h = dict(cfg.get("hue") or {})
        h["rooms"] = [str(r)[:8] for r in (rooms or []) if re.fullmatch(r"\d{1,6}", str(r))][:12]
        cfg["hue"] = h
        write_config(cfg)
    return hue_status()


def _hue_hex_from_state(st):
    """Turn a Hue light state into the color it's showing, as #rrggbb (full brightness)."""
    try:
        mode = st.get("colormode")
        if mode == "xy" and st.get("xy"):
            x, y = float(st["xy"][0]), float(st["xy"][1])
            if y <= 0:
                return "#ffffff"
            Y = 1.0
            X, Z = (Y / y) * x, (Y / y) * (1 - x - y)
            r = X * 1.656492 - Y * 0.354851 - Z * 0.255038
            g = -X * 0.707196 + Y * 1.655397 + Z * 0.036152
            b = X * 0.051713 - Y * 0.121364 + Z * 1.011530
            rgb = [r, g, b]
            m = max(rgb)
            if m > 1:
                rgb = [c / m for c in rgb]
            rgb = [12.92 * c if c <= 0.0031308 else 1.055 * (max(c, 0) ** (1 / 2.4)) - 0.055 for c in rgb]
            m = max(rgb) or 1
            return "#%02x%02x%02x" % tuple(int(max(0, min(1, c / m)) * 255) for c in rgb)
        if mode == "hs" and st.get("hue") is not None:
            import colorsys
            r, g, b = colorsys.hsv_to_rgb((st.get("hue") or 0) / 65535.0, (st.get("sat") or 0) / 254.0, 1.0)
            return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
        if st.get("ct"):
            return _ct_hex(int(st["ct"]))
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    return "#ffd59a"  # a warm white for plain dimmable bulbs


def _ct_hex(ct):
    """Color temperature (mireds) to an approximate #rrggbb."""
    import math
    k = max(1000, min(40000, 1000000.0 / max(1, ct))) / 100.0
    r = 255 if k <= 66 else 329.698727446 * ((k - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(k) - 161.1195681661 if k <= 66 else 288.1221695283 * ((k - 60) ** -0.0755148492)
    b = 255 if k >= 66 else (0 if k <= 19 else 138.5177312231 * math.log(k - 10) - 305.0447927307)
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, c))) for c in (r, g, b))


def _hex_to_xy(hexcolor):
    """#rrggbb to the Hue color space (x, y)."""
    h = hexcolor.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    rgb = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in rgb]
    r, g, b = rgb
    X = r * 0.664511 + g * 0.154324 + b * 0.162028
    Y = r * 0.283881 + g * 0.668433 + b * 0.047685
    Z = r * 0.000088 + g * 0.072310 + b * 0.986039
    total = X + Y + Z
    if total == 0:
        return [0.3227, 0.329]
    return [round(X / total, 4), round(Y / total, 4)]


def _mix_hex(colors):
    if not colors:
        return None
    acc = [0, 0, 0]
    for c in colors:
        for i in range(3):
            acc[i] += int(c[1 + i * 2:3 + i * 2], 16)
    return "#%02x%02x%02x" % tuple(int(v / len(colors)) for v in acc)


def _light_kind(l):
    t = (l.get("type") or "").lower()
    ctrl = ((l.get("capabilities") or {}).get("control") or {})
    color = "color" in t and "temperature" not in t or bool(ctrl.get("colorgamut"))
    ct = "ct" in ctrl or "temperature" in t or "extended color" in t
    rng = ctrl.get("ct") or {}
    return color, ct, int(rng.get("min") or 153), int(rng.get("max") or 500)


def hue_status():
    h = _hue_cfg()
    if not h.get("username"):
        return {"paired": False}
    u = h["username"]
    groups = _hue_call("GET", "/api/%s/groups" % u)
    if isinstance(groups, list):  # error list, usually an unauthorized user
        raise HueError("The Hue Bridge no longer recognizes this dashboard. Connect it again.")
    lights_raw = {}
    try:
        lr = _hue_call("GET", "/api/%s/lights" % u) or {}
        if isinstance(lr, dict):
            lights_raw = lr
    except HueError:
        pass
    scenes = {}
    try:
        sc = _hue_call("GET", "/api/%s/scenes" % u) or {}
        for sid, v in (sc.items() if isinstance(sc, dict) else []):
            if v.get("type") == "GroupScene" and v.get("group"):
                scenes.setdefault(v["group"], []).append({"id": sid, "name": v.get("name", "")})
    except HueError:
        pass
    lights = {}
    for lid, l in lights_raw.items():
        st = l.get("state") or {}
        color, ct, ctmin, ctmax = _light_kind(l)
        lights[lid] = {"id": lid, "name": l.get("name", "Light"), "on": bool(st.get("on")) and st.get("reachable", True) is not False,
                       "reachable": st.get("reachable", True) is not False, "bri": int(st.get("bri") or 0),
                       "ct": st.get("ct"), "color": _hue_hex_from_state(st), "can_color": color, "can_ct": ct,
                       "ctmin": ctmin, "ctmax": ctmax}
    rooms = []
    for gid, g in sorted(groups.items(), key=lambda kv: (kv[1].get("type") != "Room", kv[1].get("name", ""))):
        if g.get("type") not in ("Room", "Zone"):
            continue
        st, act = g.get("state") or {}, g.get("action") or {}
        ids = [i for i in (g.get("lights") or []) if i in lights]
        on_colors = [lights[i]["color"] for i in ids if lights[i]["on"]]
        rooms.append({"id": gid, "name": g.get("name", "Room"), "type": g.get("type"), "class": g.get("class", ""),
                      "on": bool(st.get("any_on")), "all_on": bool(st.get("all_on")), "bri": int(act.get("bri") or 0),
                      "lights": ids, "color": _mix_hex(on_colors) or _hue_hex_from_state(act),
                      "can_color": any(lights[i]["can_color"] for i in ids), "can_ct": any(lights[i]["can_ct"] for i in ids),
                      "scenes": sorted(scenes.get(gid, []), key=lambda x: x["name"])})
    chosen = h.get("rooms") or []
    sensors = []
    try:
        sensors = _hue_sensors(_hue_call("GET", "/api/%s/sensors" % u) or {})
    except HueError:
        pass
    return {"paired": True, "bridge_ip": h.get("bridge_ip"), "chosen": chosen, "rooms": rooms,
            "bulbs": list(lights.values()), "sensors": sensors}


MOTION_TYPES = ("ZLLPresence",)
SWITCH_TYPES = ("ZLLSwitch", "ZGPSwitch", "ZLLRelativeRotary")


def _hue_time(v):
    """The bridge reports times in UTC without a zone; 'none' means never."""
    return v + "Z" if isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", v) else None


def _hue_sensors(raw):
    """Motion sensors (with the temperature and light level from the same device) and switches.
    The bridge lists one motion sensor as three separate sensors; they share the start of uniqueid."""
    if not isinstance(raw, dict):
        return []
    by_device = {}
    for sid, x in raw.items():
        dev = str(x.get("uniqueid") or "").split("-")[0]
        if dev:
            by_device.setdefault(dev, {})[x.get("type")] = x
    out = []
    for sid, x in raw.items():
        t, cf, st = x.get("type"), x.get("config") or {}, x.get("state") or {}
        if t not in MOTION_TYPES + SWITCH_TYPES:
            continue
        item = {"id": sid, "name": x.get("name", "Sensor"), "kind": "motion" if t in MOTION_TYPES else "switch",
                "on": cf.get("on", True) is not False, "reachable": cf.get("reachable", True) is not False,
                "battery": cf.get("battery") if isinstance(cf.get("battery"), int) else None,
                "last": _hue_time(st.get("lastupdated"))}
        if item["kind"] == "motion":
            item["motion"] = bool(st.get("presence"))
            mates = by_device.get(str(x.get("uniqueid") or "").split("-")[0], {})
            tmp = (mates.get("ZLLTemperature") or {}).get("state") or {}
            if isinstance(tmp.get("temperature"), (int, float)):
                item["temp_f"] = round(tmp["temperature"] / 100 * 9 / 5 + 32)
            lvl = (mates.get("ZLLLightLevel") or {}).get("state") or {}
            if isinstance(lvl.get("lightlevel"), (int, float)):
                item["lux"] = round(10 ** ((lvl["lightlevel"] - 1) / 10000))
                item["dark"] = bool(lvl.get("dark"))
        out.append(item)
    return sorted(out, key=lambda i: (i["kind"] != "motion", i["name"].lower()))


def hue_set_sensor(sid, body):
    """Turns a motion sensor on or off, like the switch in the Hue app. While it's off, its
    motion automations don't run. Only motion sensors can be switched."""
    h = _hue_cfg()
    if not h.get("username"):
        raise HueError("No Hue Bridge yet.")
    x = _hue_call("GET", "/api/%s/sensors/%s" % (h["username"], sid))
    if not isinstance(x, dict) or x.get("type") not in MOTION_TYPES:
        raise HueError("Only motion sensors can be turned on or off.")
    return _hue_put("/api/%s/sensors/%s/config" % (h["username"], sid), {"on": bool(body.get("on"))})


def _hue_action(body):
    action = {}
    if "on" in body:
        action["on"] = bool(body["on"])
    if "bri" in body:
        try:
            action["bri"] = max(1, min(254, int(body["bri"])))
            action["on"] = True
        except (TypeError, ValueError):
            pass
    if "ct" in body:
        try:
            action["ct"] = max(153, min(500, int(body["ct"])))
            action["on"] = True
        except (TypeError, ValueError):
            pass
    if body.get("color") and HEX_RE.match(str(body["color"])):
        action["xy"] = _hex_to_xy(body["color"])
        action["on"] = True
    if body.get("scene") and re.fullmatch(r"[0-9A-Za-z\-]{1,40}", str(body["scene"])):
        action = {"scene": str(body["scene"])}
    return action


def _hue_put(path, action):
    if not action:
        return {"ok": False}
    r = _hue_call("PUT", path, action)
    errs = [x["error"].get("description") for x in (r or []) if isinstance(x, dict) and "error" in x]
    return {"ok": not errs, "error": "; ".join(e for e in errs if e)}


def hue_set_group(gid, body):
    h = _hue_cfg()
    if not h.get("username"):
        raise HueError("No Hue Bridge yet.")
    return _hue_put("/api/%s/groups/%s/action" % (h["username"], gid), _hue_action(body))


def hue_set_light(lid, body):
    h = _hue_cfg()
    if not h.get("username"):
        raise HueError("No Hue Bridge yet.")
    a = _hue_action(body)
    a.pop("scene", None)
    return _hue_put("/api/%s/lights/%s/state" % (h["username"], lid), a)


_all_off = {"lights": {}}  # the lights that were on just before All off, and how each one was


def _lights_on(username):
    """Every light that is on: {id: what to send the bridge to bring it back exactly}."""
    raw = _hue_call("GET", "/api/%s/lights" % username)
    lights = {}
    for lid, l in (raw.items() if isinstance(raw, dict) else ()):
        st = l.get("state") or {}
        if not st.get("on") or st.get("reachable", True) is False:
            continue
        color = {"xy": ("xy",), "ct": ("ct",), "hs": ("hue", "sat")}.get(st.get("colormode"), ())
        lights[lid] = dict({k: st[k] for k in ("bri",) + color if st.get(k) is not None}, on=True)
    return lights


def hue_all(on):
    """Every light on the bridge at once. Turning them back on brings each to its last brightness and color."""
    h = _hue_cfg()
    if not h.get("username"):
        raise HueError("No Hue Bridge yet.")
    try:
        before = {} if on else _lights_on(h["username"])
    except HueError:
        before = {}  # no Undo then, but the lights still go off
    r = _hue_put("/api/%s/groups/0/action" % h["username"], {"on": bool(on)})
    _all_off["lights"] = before
    return dict(r, undo=bool(before))


def hue_undo_off():
    """Puts back only the lights that All off switched off, each at its brightness and color."""
    h = _hue_cfg()
    if not h.get("username"):
        raise HueError("No Hue Bridge yet.")
    lights, _all_off["lights"] = _all_off["lights"], {}
    errors = []
    for i, (lid, state) in enumerate(lights.items()):
        if i:
            time.sleep(0.1)  # the bridge drops commands that come faster than about ten a second
        r = _hue_put("/api/%s/lights/%s/state" % (h["username"], lid), state)
        errors += [r["error"]] if r["error"] else []
    return {"ok": not errors, "error": "; ".join(errors)}


# ---------------------------------------------------------------------------
# Weather alerts from the US National Weather Service (free, no key)
# ---------------------------------------------------------------------------
_alerts_cache = {"t": 0, "key": "", "data": None}


def weather_alerts(cfg):
    if cfg.get("weather_alerts", True) is False:
        return {"alerts": [], "enabled": False}
    loc = cfg.get("location") or {}
    if loc.get("lat") is None:
        return {"alerts": []}
    key = "%.3f,%.3f" % (float(loc["lat"]), float(loc["lon"]))
    if _alerts_cache["data"] is not None and _alerts_cache["key"] == key and time.time() - _alerts_cache["t"] < 300:
        return _alerts_cache["data"]
    try:
        req = urllib.request.Request("https://api.weather.gov/alerts/active?point=" + key,
                                     headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            feats = json.loads(r.read().decode("utf-8")).get("features") or []
    except Exception as e:
        return {"alerts": [], "error": "Weather alerts unavailable (%s)" % getattr(e, "reason", e)}
    order = {"Extreme": 0, "Severe": 1, "Moderate": 2, "Minor": 3}
    out = []
    for f in feats:
        p = f.get("properties") or {}
        if p.get("status") not in (None, "Actual") or p.get("messageType") == "Cancel":
            continue
        out.append({"id": p.get("id") or f.get("id"), "event": p.get("event", "Weather alert"), "headline": p.get("headline", ""),
                    "severity": p.get("severity", "Unknown"), "urgency": p.get("urgency", ""),
                    "description": (p.get("description") or "")[:4000], "instruction": (p.get("instruction") or "")[:2000],
                    "ends": p.get("ends") or p.get("expires") or "", "area": p.get("areaDesc", "")[:300], "sender": p.get("senderName", "")})
    out.sort(key=lambda a: order.get(a["severity"], 9))
    data = {"alerts": out}
    _alerts_cache.update(t=time.time(), key=key, data=data)
    return data


# ---------------------------------------------------------------------------
# Backups, updates and restarting
# ---------------------------------------------------------------------------
BACKUP_DIR = os.path.join(HERE, "backups")
DATA_FILES = ("config.json", "family_calendar.json", "overrides.json", "board.json", "inbox_log.json")
CODE_FILES = ("server.py", "index.html", "setup.html", "README.txt", "install-android.sh", "install-pi.sh", "Start Dashboard.bat")
CODE_PATH_RE = re.compile(r"(js/[a-z0-9\-]+\.js|css/[a-z0-9\-]+\.css)")


# Each build carries files.json, the list of its own files, so an update can bring files the version before
# never heard of. What the dashboard keeps on the device is never on it, and never written from a build.
FILE_LIST = "files.json"
LISTED_RE = re.compile(r"[A-Za-z0-9_]([A-Za-z0-9_ .\-]*[A-Za-z0-9_])?(/[A-Za-z0-9_]([A-Za-z0-9_ .\-]*[A-Za-z0-9_])?)*")
KEPT_FILES = DATA_FILES + ("config.backup.json", "whatsnew.json", "update_state.json", "bug_reports.json")
KEPT_FOLDERS = ("backups", "cache", "inbox_drop")


def _is_kept(rel):
    rel = rel.lower()  # some devices don't tell upper and lower case apart
    return rel in KEPT_FILES or rel.split("/")[0] in KEPT_FOLDERS or ".damaged-" in rel


def _listed(text):
    """The files named in a files.json. Raises ValueError if one is outside the app folder."""
    names = json.loads(text)
    if not isinstance(names, list) or not all(isinstance(n, str) and LISTED_RE.fullmatch(n) for n in names):
        raise ValueError("The update's file list isn't right, so it wasn't installed.")
    return [n for n in names if not _is_kept(n)]


MAX_FILES, MAX_UNPACKED = 2000, 60_000_000  # a build has about 30 files and 1 MB


def check_size(z):
    """A small zip can hold gigabytes. Reading a file from a zip never gives more than the size listed here."""
    if len(z.infolist()) > MAX_FILES or sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
        raise ValueError("That zip is too big to be an update, so it wasn't installed.")


def build_files(z):
    """The program files in a build's zip: {path in the app folder: content}."""
    check_size(z)
    names = [n for n in z.namelist() if not n.endswith("/")]
    top = min((n[:-len("server.py")] for n in names if n.rsplit("/", 1)[-1] == "server.py"), key=len, default="")
    if top + FILE_LIST in names:
        wanted = _listed(z.read(top + FILE_LIST).decode("utf-8"))
        for rel in wanted:
            if top + rel not in names:
                raise ValueError("The update is missing %s, so it wasn't installed." % rel)
        return {rel: z.read(top + rel) for rel in wanted}
    files = {}  # 1.4.1 and older have no list
    for n in names:
        parts = n.split("/")
        rel = "/".join(parts[1:]) if len(parts) > 1 and parts[0] not in ("js", "css") else n
        if rel in CODE_FILES or CODE_PATH_RE.fullmatch(rel):
            files[rel] = z.read(n)
    return files


def _code_paths():
    """The program files on this device, for the copy that is kept before an update."""
    paths = [f for f in CODE_FILES if os.path.exists(os.path.join(HERE, f))]
    for sub in ("js", "css"):
        d = os.path.join(HERE, sub)
        if os.path.isdir(d):
            paths += ["%s/%s" % (sub, f) for f in sorted(os.listdir(d)) if CODE_PATH_RE.fullmatch("%s/%s" % (sub, f))]
    try:
        with open(os.path.join(HERE, FILE_LIST), encoding="utf-8") as f:
            paths += [p for p in _listed(f.read()) if p not in paths and os.path.exists(os.path.join(HERE, *p.split("/")))]
    except (OSError, ValueError):
        pass
    return paths


_maint_lock = threading.Lock()


def backup_now(tag=""):
    import zipfile
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d") if tag == "nightly" else datetime.now().strftime("%Y-%m-%d-%H%M%S")
    name = "backup-%s%s.zip" % (stamp, "" if tag in ("", "nightly") else "-" + tag)
    path = os.path.join(BACKUP_DIR, name)
    with _maint_lock:
        with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
            for f in DATA_FILES:
                p = os.path.join(HERE, f)
                if os.path.exists(p):
                    z.write(p, f)
        os.replace(path + ".tmp", path)
        tidy_backups()
    return name


NIGHTLY_RE = re.compile(r"backup-\d{4}-\d\d-\d\d\.zip")


def tidy_backups():
    """Keeps three weeks of nightly backups. The others are counted apart, so they never push those out."""
    names = sorted(b for b in os.listdir(BACKUP_DIR) if b.endswith(".zip"))
    nightly = [b for b in names if NIGHTLY_RE.fullmatch(b)]
    others = [b for b in names if b.startswith("backup-") and b not in nightly]
    code = sorted((b for b in names if b.startswith("code-")), key=lambda b: b.rsplit("-", 1)[-1])
    for old in nightly[:-21] + others[:-10] + code[:-5]:
        try:
            os.remove(os.path.join(BACKUP_DIR, old))
        except OSError:
            pass


def list_backups():
    if not os.path.isdir(BACKUP_DIR):
        return []
    out = []
    for b in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if b.startswith("backup-") and b.endswith(".zip"):
            p = os.path.join(BACKUP_DIR, b)
            out.append({"name": b, "size": os.path.getsize(p),
                        "time": datetime.fromtimestamp(os.path.getmtime(p)).astimezone().isoformat(timespec="minutes")})
    return out


def restore_backup(name):
    import zipfile
    if not re.fullmatch(r"backup-[0-9A-Za-z\-]+\.zip", name or ""):
        raise ValueError("Unknown backup.")
    path = os.path.join(BACKUP_DIR, name)
    if not os.path.exists(path):
        raise ValueError("That backup is gone.")
    backup_now("before-restore")
    with _config_lock, _family_lock, _ov_lock, _board_lock, _maint_lock, zipfile.ZipFile(path) as z:
        for f in z.namelist():
            if f in DATA_FILES:
                data = z.read(f)
                if f.endswith(".json"):
                    saved = json.loads(data.decode("utf-8"))  # refuse a broken file
                if f == "config.json" and isinstance(saved, dict) and not saved.get("feed_key"):
                    # from before there was a key for the phones' link; the phones have today's
                    now = load_config()
                    data = json.dumps(dict(saved, **{k: now[k] for k in PHONE_SETTINGS if k in now}), indent=2).encode("utf-8")
                tmp = os.path.join(HERE, f + ".tmp")
                with open(tmp, "wb") as out:
                    out.write(data)
                os.replace(tmp, os.path.join(HERE, f))
    schedule_restart()
    return {"ok": True}


# ---------------------------------------------------------------------------
# Export and import: everything the family set up, as one file for another device
# ---------------------------------------------------------------------------
EXPORT_FILES = {  # what is in each file, so that a damaged export is never imported
    "config.json": {"timezone": str, "language": str, "location": dict, "people": [dict], "calendars": [dict], "filters": [dict],
                    "email_inbox": dict, "flights": dict, "night_dim": dict, "hue": dict},
    "family_calendar.json": {"events": [dict], "inbox_log": [dict]},
    "overrides.json": {"*": dict},  # every entry
    "board.json": {"layout": [str], "note": dict, "meals": dict, "meal_recent": [dict], "countdown": dict, "world": [dict]},
}
# how this one device is reached; an import leaves these alone
PHONE_SETTINGS = ("feed_key", "feed_old_link", "wifi_dashboard")
DEVICE_SETTINGS = ("port", "host", "open_browser", "allow_remote_setup", "allowed_hosts") + PHONE_SETTINGS


def export_settings():
    files = {name: read_data(os.path.join(HERE, name)) for name in EXPORT_FILES}
    files["config.json"] = {k: v for k, v in files["config.json"].items() if k not in PHONE_SETTINGS}
    return {"app": "Family Dashboard", "format": 1, "version": APP_VERSION, "made": datetime.now().astimezone().isoformat(timespec="minutes"),
            "files": files}


def export_name():
    return "Family Dashboard settings %s.json" % datetime.now().strftime("%Y-%m-%d-%H%M")


def export_to_downloads():
    """Puts the export in this device's Downloads folder. Returns its name, or None if there is no such folder."""
    data, name = export_settings(), export_name()
    for d in downloads_folders():
        try:
            write_json(os.path.join(d, name), data)
        except OSError:
            continue
        _log("Settings exported to Downloads")
        return name
    return None


def list_exports():
    """Exports waiting in Downloads, the newest first: [{"name", "time", "path"}]."""
    import glob
    found = {}
    for d in downloads_folders():
        for p in glob.glob(os.path.join(d, "Family?Dashboard?settings*.json")):
            try:
                found.setdefault(os.path.basename(p), (os.path.getmtime(p), p))
            except OSError:
                continue
    return [{"name": n, "time": datetime.fromtimestamp(t).astimezone().isoformat(timespec="minutes"), "path": p}
            for n, (t, p) in sorted(found.items(), key=lambda f: f[1][0], reverse=True)][:5]


def check_export(data):
    """The files in an export. Raises ValueError if it isn't one, or if anything in it is damaged."""
    if not isinstance(data, dict) or data.get("app") != "Family Dashboard" or not isinstance(data.get("files"), dict):
        raise ValueError("That isn't a settings file from this dashboard.")
    if data.get("format") != 1:
        raise ValueError("That file is from a newer version. Update this dashboard first, then import it.")

    def fits(v, kind):
        return isinstance(v, list) and all(isinstance(x, kind[0]) for x in v) if isinstance(kind, list) else isinstance(v, kind)
    wrong, files = [], data["files"]
    for name, shape in EXPORT_FILES.items():
        if not isinstance(files.get(name), dict):
            wrong.append(name)
            continue
        kinds = {key: shape.get(key) or shape.get("*") for key in files[name]}
        wrong += ["%s, %s" % (name, key) for key, kind in kinds.items() if kind and not fits(files[name][key], kind)]
    if not wrong:
        wrong += ["an event" for e in files["family_calendar.json"].get("events", []) if not all(isinstance(e.get(k), str) for k in ("id", "title", "start", "end"))]
        wrong += [] if files["config.json"].get("setup_complete") else ["setup was never finished"]
    if wrong:
        _log("Import refused, something is wrong with: " + "; ".join(wrong[:3])[:200])
        raise ValueError("That settings file is damaged, so nothing was changed.")
    files = {name: files[name] for name in EXPORT_FILES}
    for c in files["config.json"].get("calendars", []):
        if not _usable_link(c.get("ics")):
            raise ValueError("The calendar \"%s\" in that file has a link that can't be used, so nothing was changed." % _clean_str(c.get("name"), 40))
    return _clean_import(files)


def _usable_link(link):
    """A calendar's link, or a file kept in the app folder. Never another file on the device."""
    link = clean_link(link)
    if not link or re.match(r"(https?|webcal)://", link):
        return True
    inside = os.path.realpath(HERE) + os.sep
    return "://" not in link and os.path.realpath(os.path.join(HERE, link)).startswith(inside)


def _clean_import(files):
    """Colors end up in the page's styles, so anything that isn't a color goes back to the usual one."""
    files = copy.deepcopy(files)
    cfg = files["config.json"]
    for kind, usual in (("people", "#4f8cff"), ("calendars", "#4f8cff"), ("filters", "")):
        for item in cfg.get(kind, []):
            if "color" in item and not HEX_RE.match(str(item["color"] or usual or "#000000")):
                item["color"] = usual
    for entry in files["overrides.json"].values():
        if "color" in entry and not HEX_RE.match(str(entry["color"])):
            del entry["color"]
    for c in cfg.get("calendars", []):
        if c.get("ics"):
            c["ics"] = clean_link(c["ics"])
    if "flights" in cfg:  # shown as they are on the screen
        cfg["flights"] = {k: v for k, v in cfg["flights"].items() if k not in ("radius_miles", "refresh_seconds", "max_shown") or isinstance(v, (int, float))}
    if cfg.get("update_url") and not clean_link(cfg["update_url"]).startswith("https://"):
        del cfg["update_url"]  # back to the usual channel
    return files


def import_settings(data):
    """Replaces what is set up on this device with an export, after a backup, and restarts."""
    files = check_export(data)
    def with_own(own):
        cfg = {k: v for k, v in files["config.json"].items() if k not in DEVICE_SETTINGS}
        cfg.update({k: own[k] for k in DEVICE_SETTINGS if k in own})
        return cfg
    program = {}
    for rel in _code_paths():
        with open(os.path.join(HERE, *rel.split("/")), "rb") as f:
            program[rel] = f.read()
    try:
        try_out(program, APP_VERSION, with_own(load_config()), data=files)
    except ValueError:
        raise ValueError("The dashboard couldn't start with those settings, so nothing was changed.")
    backup_now("before-import")
    with _config_lock, _family_lock, _ov_lock, _board_lock:
        for name in EXPORT_FILES:
            if name != "config.json":
                write_json(os.path.join(HERE, name), files[name], indent=2)
        write_config(with_own(load_config()))  # last, so an import cut short by a power failure isn't taken for a finished one
    _log("Settings imported from an export made by version %s" % str(data.get("version"))[:12])
    schedule_restart()
    return {"ok": True}


_update_state = {"checked": 0, "available": None, "installing": False, "tries": ("", 0), "last": None}


def _for_the_dot(info):
    """The version the orange dot is for, which may also install overnight. Going back to Live, or a zip that some
    app or person put in Downloads, is only offered in Settings."""
    return None if info.get("downgrade") or info.get("source") == "downloads" else info.get("available")


def daily_update_check(cfg, now):
    """Checks for a new version once a day. Installs it between 3 and 5 AM when Settings allows."""
    # once a day, plus a fresh look when the overnight install window opens, so a build
    # published around midnight is found and installed the same night
    in_window = cfg.get("auto_update") and 3 <= now.hour < 5
    if time.time() - _update_state["checked"] > (3600 if in_window else 20 * 3600):
        _update_state["checked"] = time.time()
        try:
            info = check_update(cfg)
            _update_state["available"] = _for_the_dot(info)
            if _update_state["available"]:
                _log("Version %s is available" % _update_state["available"])
        except Exception as e:
            _log("Update check failed: %s" % e)
    night, tries = _update_state["tries"]
    if night != now.strftime("%Y-%m-%d"):
        tries = 0
    if (_update_state["available"] and in_window and not _update_state["installing"] and tries < 3
            and _update_state["available"] != failed_version()):
        _update_state["installing"] = True
        _update_state["tries"] = (now.strftime("%Y-%m-%d"), tries + 1)
        try:
            if not _for_the_dot(check_update(cfg)):
                raise ValueError("not an update")
            apply_update(cfg, overnight=True)
        except Exception as e:
            _update_state["installing"] = False
            _log("Overnight update failed: %s" % e)


def nightly_worker():
    while True:
        try:
            daily_update_check(load_config(), datetime.now())
        except Exception as e:
            _log("Update check failed: %s" % e)
        try:
            now = datetime.now()
            today = "backup-%s.zip" % now.strftime("%Y-%m-%d")
            if now.hour >= 3 and not os.path.exists(os.path.join(BACKUP_DIR, today)):
                backup_now("nightly")
                _log("Nightly backup saved: %s" % today)
        except Exception as e:
            _log("Nightly backup failed: %s" % e)
        time.sleep(600)


def schedule_restart(delay=1.0):
    def go():
        _log("Restarting the dashboard")
        try:
            sys.stdout.flush()
        except Exception:
            pass
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + [a for a in sys.argv[1:]])
    threading.Timer(delay, go).start()


def _version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4]) or (0,)


def _code_version(code):
    m = re.search(r'APP_VERSION = "([^"]+)"', code.decode("utf-8", "replace"))
    return m.group(1) if m else "1.0"


def _zip_version(data):
    import zipfile, io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check_size(z)
        names = z.namelist()
        srv = [n for n in names if n.rsplit("/", 1)[-1] == "server.py"]
        if not srv:
            raise ValueError("That zip doesn't contain the dashboard.")
        return _code_version(z.read(srv[0]))


RETIRED = {"1.5"}  # an early Dev build whose number is higher than the builds that replaced it


def downloads_folders():
    """Android's Downloads folder goes by the first three names, depending on the tablet."""
    names = [os.path.expanduser("~/storage/downloads"), "/sdcard/Download", "/storage/emulated/0/Download", os.path.expanduser("~/Downloads")]
    return [d for d in names if os.path.isdir(d)]


def _download_candidates():
    import glob
    found = []
    for d in downloads_folders():
        for pat in ("Family Dashboard*.zip", "Family.Dashboard*.zip", "Family-Dashboard*.zip", "family-dashboard*.zip"):
            for p in glob.glob(os.path.join(d, pat)):
                found.append(p)
    ranked = []
    for p in set(found):
        # several versions can sit in Downloads; the highest version number wins, then the newest file
        try:
            if os.path.getsize(p) > MAX_DOWNLOAD:
                continue
            with open(p, "rb") as fh:
                v = _zip_version(fh.read())
        except Exception:
            v = "0"
        if v not in RETIRED:
            ranked.append((_version_tuple(v), os.path.getmtime(p), p))
    return [p for _, _, p in sorted(ranked, reverse=True)]


REPO_RAW = "https://raw.githubusercontent.com/Jcfiddle12/family-dashboard"
# Live is the live branch, Dev is the dev branch. Each holds a manifest.json naming its newest zip.
CHANNELS = {"live": REPO_RAW + "/live/manifest.json", "dev": REPO_RAW + "/dev/manifest.json"}


def update_channel(cfg):
    return "dev" if cfg.get("update_channel") == "dev" else "live"


def _manifest(url):
    man = json.loads(http_get(url, timeout=12, fresh=True).decode("utf-8"))
    if not isinstance(man, dict):
        raise ValueError("not a manifest")
    return man


def _known_on_github(version, data, manifests):
    """For a zip from Downloads: True when it's the same as that version on GitHub, False when it isn't, and None
    when GitHub can't be reached or doesn't have that version as its newest."""
    same = [str(m.get("sha256") or "").lower() for m in manifests if str(m.get("version")) == version and m.get("sha256")]
    return hashlib.sha256(data).hexdigest() in same if same else None


def _find_update(cfg):
    """Looks online first, then in Downloads. Returns (result for Settings, the manifest or the zip's own content)."""
    current = APP_VERSION
    channel = update_channel(cfg)
    custom = (cfg.get("update_url") or "").strip()
    res = {"current": current, "available": None, "source": None, "error": "", "channel": channel,
           "link": custom or CHANNELS[channel], "downgrade": False}
    urls = [custom] if custom else ([CHANNELS["live"], CHANNELS["dev"]] if channel == "dev" else [CHANNELS["live"]])
    found, fails, missing = [], 0, 0
    for u in urls:
        try:
            man = _manifest(u)
            if man.get("url") and man.get("version"):
                found.append(man)
            else:
                missing += 1
        except urllib.error.HTTPError as e:
            if e.code == 404:
                missing += 1
            else:
                fails += 1
        except Exception:
            fails += 1
    if found:
        # Dev also sees Live releases, so whichever is newer wins
        best = max(found, key=lambda m: _version_tuple(str(m["version"])))
        v = str(best["version"])
        notes = str(best.get("notes") or "")[:3000]
        if _version_tuple(v) > _version_tuple(current):
            res.update(available=v, source="online", notes=notes)
            return res, best
        if channel == "live" and not custom and _version_tuple(v) < _version_tuple(current):
            # switched back from Dev: offer the Live version
            res.update(available=v, source="online", notes=notes, downgrade=True)
            return res, best
    elif missing and not fails:
        res["error"] = "No release has been published yet."
    elif fails:
        res["error"] = "Couldn't reach GitHub to check for updates."
    for p in _download_candidates():
        try:
            with open(p, "rb") as f:
                data = f.read()
            v = _zip_version(data)
        except Exception:
            continue
        if _version_tuple(v) > _version_tuple(current):
            for u in CHANNELS.values():  # it may be from the other channel
                if u not in urls and not fails:
                    try:
                        found.append(_manifest(u))
                    except Exception:
                        pass
            res.update(available=v, source="downloads", file=os.path.basename(p), error="", verified=_known_on_github(v, data, found))
            return res, data
        break  # newest zip there is no newer than this one
    return res, None


def check_update(cfg):
    res = _find_update(cfg)[0]
    missed = bool(res["error"]) and "No release" not in res["error"]
    if missed:
        health_set("updates", "Can't check for updates", res["error"])
    else:
        health_set("updates")
    if missed:
        found = "couldn't reach GitHub"
    elif res["available"]:
        found = "%s%s is ready%s" % ("Live " if res["downgrade"] else "", res["available"], " in Downloads" if res["source"] == "downloads" else "")
    else:
        found = "no release has been published yet" if res["error"] else "you're up to date"
    _update_state["last"] = (datetime.now(), found)
    res["checked"] = last_checked()
    return res


def last_checked():
    """When updates were last checked for and what was found: "Checked 9:41 PM, you're up to date"."""
    if not _update_state["last"]:
        return ""
    when, found = _update_state["last"]
    day = "" if when.date() == date.today() else "%s %d, " % (when.strftime("%b"), when.day)
    return "Checked %s%s, %s" % (day, when.strftime("%I:%M %p").lstrip("0"), found)


WHATSNEW_FILE = os.path.join(HERE, "whatsnew.json")
BUG_FILE = os.path.join(HERE, "bug_reports.json")
REPO_URL = "https://github.com/Jcfiddle12/family-dashboard"
STARTED_AT = time.time()


def is_dev_build():
    return BUILD_CHANNEL == "dev"


def _scrub(text, cfg):
    """Takes out anything private before a report leaves the tablet: links, email addresses,
    people's and calendars' names, the home location."""
    text = re.sub(r"(https?|webcal)://\S+", "[link]", without_secrets(text, cfg))
    text = re.sub(r"[^@\s]+@[^@\s]+\.[^@\s]+", "[email]", text)
    names = [p.get("name") for p in cfg.get("people", [])] + [c.get("name") for c in cfg.get("calendars", [])]
    names += [cfg.get("location", {}).get("name"), (cfg.get("email_inbox") or {}).get("username")]
    for n in sorted({n for n in names if n and len(n) > 1}, key=len, reverse=True):
        text = re.sub(r"(?i)\b" + re.escape(n) + r"\b", "[name]", text)
    return text


def make_bug_report(cfg, body):
    """Saves a report on the tablet and returns a link that opens it as a new GitHub issue."""
    what = _scrub(_clean_str(body.get("text"), 1500), cfg).strip()
    if not what:
        raise ValueError("Say what went wrong first.")
    page = body.get("page") if isinstance(body.get("page"), dict) else {}
    platform = "Android" if "ANDROID_ROOT" in os.environ else ("Windows" if os.name == "nt" else sys.platform)
    facts = [
        "Build %s (%s channel)" % (APP_VERSION, update_channel(cfg).capitalize()),
        "%s, Python %s, running %d min" % (platform, sys.version.split()[0], (time.time() - STARTED_AT) // 60),
    ]
    if page:
        facts.append("Screen: %s view, %s, %s" % (_clean_str(page.get("view"), 20) or "?",
                                                 _clean_str(page.get("size"), 20) or "?",
                                                 "Spanish" if cfg.get("language") == "es" else "English"))
    # sensors are named by the family, so a report doesn't say which one it is
    now_wrong = ["A sensor battery is low" if p["key"].startswith("battery:") else p["title"] for p in health_list()]
    if now_wrong:
        facts.append("Problems right now: " + _scrub("; ".join(now_wrong), cfg))
    reports = read_json(BUG_FILE, [])
    if not isinstance(reports, list):
        reports = []
    num = (reports[-1].get("id", 0) if reports else 0) + 1
    log = []
    if body.get("details", True):
        log = [_scrub(l, cfg)[:160] for l in LOG_LINES[-12:]]
    def build(lines):
        b = "**What happened**\n%s\n\n**Build**\n%s\n" % (what, "\n".join("- " + f for f in facts))
        if lines:
            b += "\n**Recent log**\n```\n%s\n```\n" % "\n".join(lines)
        return b + "\nReport #%d from the dashboard, %s." % (num, datetime.now().strftime("%b %d, %Y %I:%M %p"))
    title = "%s: %s" % (APP_VERSION, what.splitlines()[0][:70])
    text = build(log)
    # keep the link short enough for a QR code a phone can read; drop log lines first
    while log and len(urllib.parse.quote(title + text)) > 1600:
        log = log[1:]
        text = build(log)
    if len(urllib.parse.quote(title + text)) > 1600:
        text = build([])
        while len(urllib.parse.quote(title + text)) > 1600 and len(what) > 50:
            what = what[: int(len(what) * 0.8)] + "..."
            text = build([])
    url = REPO_URL + "/issues/new?" + urllib.parse.urlencode({"title": title, "body": text})
    reports.append({"id": num, "made": datetime.now().isoformat(timespec="seconds"), "title": title, "body": text})
    write_json(BUG_FILE, reports[-50:])
    _log("Bug report #%d saved" % num)
    return {"id": num, "title": title, "url": url}


def _version_notes(**change):
    """whatsnew.json: the version whose notes were seen, and when the running version was installed."""
    w = read_json(WHATSNEW_FILE)
    w = {k: w[k] for k in ("seen", "installed") if k in w} if isinstance(w, dict) else {}
    if change:
        w.update(change)
        try:
            write_json(WHATSNEW_FILE, w)
        except OSError:
            pass
    return w


def whats_new():
    """True after an update, until someone taps Got it. The notes themselves are in js/notes.js."""
    return _version_notes().get("seen") != APP_VERSION


def whats_new_seen():
    _version_notes(seen=APP_VERSION)


def installed_at():
    """When this version was installed: the first time it started, whichever way it got here."""
    when = _version_notes().get("installed")
    if not isinstance(when, dict) or when.get("version") != APP_VERSION:
        when = {"version": APP_VERSION, "time": datetime.now().astimezone().isoformat(timespec="minutes")}
        _version_notes(installed=when)
    return when["time"]


UPDATE_PATH = os.path.join(HERE, "update_state.json")  # an install still being tried out, and the last one that failed
PAGE_FILE_RE = re.compile(r'(?:src|href)="((?:js|css)/[a-z0-9\-]+\.(?:js|css))"')


def failed_version():
    """The version that was put back because it wouldn't start, if any."""
    return ((read_json(UPDATE_PATH) or {}).get("failed") or {}).get("version")


def _write_code(files):
    """Everything is on the disk before any file is replaced, so a full disk changes nothing. server.py goes
    last: until then the old version is still the one that starts."""
    dests = {rel: os.path.join(HERE, *rel.split("/")) for rel in sorted(files, key=lambda r: r == "server.py")}
    try:
        for rel, dest in dests.items():
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest + ".new", "wb") as out:
                out.write(files[rel])
                out.flush()
                os.fsync(out.fileno())
            os.chmod(dest + ".new", 0o644)  # the program itself isn't private (see keep_private)
        for dest in dests.values():
            os.replace(dest + ".new", dest)
    except Exception:
        for dest in dests.values():
            try:
                os.remove(dest + ".new")
            except OSError:
                pass
        raise


def try_out(files, version, cfg, wait=60, data=None):
    """Starts a new version in a folder of its own, with a copy of the family's data (or the data given),
    and opens its pages. Raises ValueError if anything is wrong. The version that's running isn't touched."""
    import subprocess
    import tempfile
    os.makedirs(CACHE_DIR, exist_ok=True)
    for old in os.listdir(CACHE_DIR):  # left behind if the power went out during a test run
        if old.startswith("try-") and time.time() - os.path.getmtime(os.path.join(CACHE_DIR, old)) > 3600:
            shutil.rmtree(os.path.join(CACHE_DIR, old), ignore_errors=True)
    folder = tempfile.mkdtemp(prefix="try-", dir=CACHE_DIR)
    proc = log = None
    try:
        for rel, content in files.items():
            dest = os.path.join(folder, *rel.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as out:
                out.write(content)
        for name in DATA_FILES:
            if name == "config.json":
                continue
            if data is not None:
                write_json(os.path.join(folder, name), data.get(name, {}))
            elif os.path.exists(os.path.join(HERE, name)):
                shutil.copyfile(os.path.join(HERE, name), os.path.join(folder, name))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        # no email, lights or calendar links, and nothing gets installed
        quiet = copy.deepcopy(cfg)
        quiet.update(host="127.0.0.1", port=port, open_browser=False, auto_update=False, hue={}, setup_complete=True,
                     email_inbox={"enabled": False}, calendars=[c for c in cfg.get("calendars", []) if c.get("source") == "dashboard"])
        write_json(os.path.join(folder, "config.json"), quiet, indent=2)
        log = open(os.path.join(folder, "try.log"), "w+", encoding="utf-8", errors="replace")
        try:
            proc = subprocess.Popen([sys.executable, "server.py", "--no-browser"], cwd=folder, stdout=log,
                                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        except OSError as e:
            _log("Couldn't start a test run of version %s: %s" % (version, e))
            return

        def fetch(path):
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open("http://127.0.0.1:%d%s" % (port, path), timeout=20) as r:
                return r.read()

        problem, until = "it didn't answer", time.time() + wait
        while time.time() < until:
            if proc.poll() is not None:
                problem = "it stopped right away"
                break
            try:
                got = json.loads(fetch("/api/config").decode("utf-8"))
            except (urllib.error.HTTPError, http.client.RemoteDisconnected) as e:  # it runs, but can't use these settings
                problem = str(e)
                break
            except (OSError, ValueError):
                time.sleep(0.5)
                continue
            try:
                if str(got.get("version")) != version:
                    raise ValueError("it says it's version %s" % got.get("version"))
                today = date.today()
                for path in ("/api/board", "/api/overrides", "/api/events?start=%s&end=%s" % (today, today + timedelta(days=31))):
                    json.loads(fetch(path).decode("utf-8"))
                pages = fetch("/") + fetch("/setup.html")
                for rel in sorted(set(PAGE_FILE_RE.findall(pages.decode("utf-8")))):
                    fetch("/" + rel)
                return
            except (OSError, ValueError) as e:
                problem = str(e)
                break
        log.flush()
        log.seek(0)
        last = [line.strip() for line in log.read().splitlines() if line.strip()][-1:]
        _log("Version %s failed its test run: %s. %s" % (version, problem, " ".join(last)))
        raise ValueError("The update didn't work in a test run, so it wasn't installed. Your current version is untouched.")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if log:
            log.close()
        shutil.rmtree(folder, ignore_errors=True)


def roll_back(pending):
    """Puts back the version and settings from before an update that wouldn't stay running, and restarts."""
    import zipfile
    _log("Version %s didn't stay running. Putting version %s back." % (pending["version"], pending["from"]))
    with zipfile.ZipFile(os.path.join(BACKUP_DIR, pending["code"])) as z:
        files = {n: z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(os.path.join(BACKUP_DIR, pending["data"])) as z:
        # not the Family calendar: an emailed event may have arrived since
        data = {n: z.read(n) for n in z.namelist() if n in ("config.json", "overrides.json", "board.json")}
    for name, content in data.items():
        write_json(os.path.join(HERE, name), json.loads(content.decode("utf-8")), indent=2)
    write_json(UPDATE_PATH, {"failed": {"version": pending["version"], "from": pending["from"], "time": time.time()}})
    _write_code(files)
    schedule_restart(0)


def settle_update():
    """Runs first at every start. Counts how often a new version has started without lasting a minute,
    and goes back to the old one after three. Returns True when it is going back."""
    state = read_json(UPDATE_PATH) or {}
    failed, pending = state.get("failed") or {}, state.get("pending")
    if failed.get("from") == APP_VERSION and time.time() - failed.get("time", 0) < 2 * 86400:
        health_set("rollback", "Version %s didn't start, so version %s was put back" % (failed["version"], failed["from"]))
    if not pending:
        return False
    try:
        if pending["version"] != APP_VERSION:
            if pending["from"] == APP_VERSION:  # the power went out halfway through copying files
                import zipfile
                with zipfile.ZipFile(os.path.join(BACKUP_DIR, pending["code"])) as z:
                    _write_code({n: z.read(n) for n in z.namelist()})
                _log("The update to %s was interrupted, so version %s was put back" % (pending["version"], APP_VERSION))
            write_json(UPDATE_PATH, {})
            return False
        if pending["starts"] >= 3:
            roll_back(pending)
            return True
        pending["starts"] += 1
        write_json(UPDATE_PATH, {"pending": pending})
    except Exception as e:  # never let this stop the dashboard from starting
        _log("Couldn't go back to the version before: %s" % e)
        write_json(UPDATE_PATH, {})
        return False
    settled = threading.Timer(60, lambda: write_json(UPDATE_PATH, {}))
    settled.daemon = True
    settled.start()
    return False


_install_lock = threading.Lock()


def _safe_link(url):
    """https, or this device itself (used for testing builds)."""
    parts = urllib.parse.urlsplit(str(url or ""))
    return parts.scheme.lower() == "https" or (parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1"))


def apply_update(cfg, overnight=False):
    if not _install_lock.acquire(blocking=False):
        raise ValueError("An update is already being installed.")
    try:
        version = _install(cfg, overnight)
    except BaseException:
        _install_lock.release()
        raise
    schedule_restart()  # the lock stays until then
    return {"ok": True, "version": version}


def _install(cfg, overnight):
    import zipfile, io
    info, found = _find_update(cfg)
    if not info["available"] or (overnight and not _for_the_dot(info)):  # GitHub may answer differently than at the check
        raise ValueError("You're on the newest version.")
    if info["source"] == "online":
        man = found
        want = str(man.get("sha256") or "").lower()
        if not _safe_link(info["link"]) or not _safe_link(man["url"]):
            raise ValueError("The update's link isn't secure (https), so it wasn't installed.")
        if not want:
            raise ValueError("The update came without a checksum, so it wasn't installed.")
        data = http_get(man["url"], timeout=120, fresh=True)
        if hashlib.sha256(data).hexdigest() != want:
            raise ValueError("The download didn't match its checksum, so it wasn't installed.")
    else:
        if info.get("verified") is False:
            raise ValueError("The zip in Downloads isn't the same as that version on GitHub, so it wasn't installed.")
        data = found
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = build_files(z)
    for need in ("server.py", "index.html", "setup.html"):
        if need not in files:
            raise ValueError("The update is missing %s, so it wasn't installed." % need)
    new_ver = _code_version(files["server.py"])
    if new_ver != info["available"]:
        raise ValueError("The update isn't the version it says it is, so it wasn't installed.")
    try:
        compile(files["server.py"].decode("utf-8"), "server.py", "exec")  # refuse code that won't start
    except SyntaxError:
        raise ValueError("The update has an error in it, so it wasn't installed. Your current version is untouched.")
    try:
        try_out(files, new_ver, cfg)
        saved = backup_now("before-update")
        with _maint_lock:
            code = "code-%s-%s.zip" % (APP_VERSION, datetime.now().strftime("%Y%m%d%H%M%S"))
            with zipfile.ZipFile(os.path.join(BACKUP_DIR, code), "w", zipfile.ZIP_DEFLATED) as zk:
                for f in _code_paths():
                    zk.write(os.path.join(HERE, f), f)
            if b"def settle_update" in files["server.py"]:  # Live 1.4 and older don't know about this file
                write_json(UPDATE_PATH, {"pending": {"version": new_ver, "from": APP_VERSION, "code": code, "data": saved, "starts": 0}})
            try:
                _write_code(files)
            except Exception:
                with zipfile.ZipFile(os.path.join(BACKUP_DIR, code)) as z:
                    _write_code({n: z.read(n) for n in z.namelist()})
                write_json(UPDATE_PATH, {})
                raise
    except OSError as e:
        _log("Version %s couldn't be copied (%s). Version %s stays." % (new_ver, e, APP_VERSION))
        raise ValueError("The update couldn't be copied, maybe because the storage is full. Your current version stays.")
    _log("Updated to version %s" % new_ver)
    return new_ver


def repair_missing_files():
    """If the page needs script files that aren't here (for example after updating from a version that
    didn't know about the js and css folders), take them from the matching zip in Downloads."""
    import zipfile
    try:
        with open(os.path.join(HERE, "index.html"), "r", encoding="utf-8") as f:
            page = f.read()
    except OSError:
        return
    needed = set(PAGE_FILE_RE.findall(page))
    try:
        with open(os.path.join(HERE, "setup.html"), "r", encoding="utf-8") as f:
            needed |= set(PAGE_FILE_RE.findall(f.read()))
    except OSError:
        pass
    missing = [p for p in needed if not os.path.exists(os.path.join(HERE, *p.split("/")))]
    if not missing:
        return
    for cand in _download_candidates():
        try:
            with open(cand, "rb") as f:
                data = f.read()
            if _zip_version(data) != APP_VERSION:
                continue
            import io
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                _write_code({rel: content for rel, content in build_files(z).items() if CODE_PATH_RE.fullmatch(rel)})
            _log("Restored %d missing file(s) from %s" % (len(missing), os.path.basename(cand)))
            return
        except Exception:
            continue
    _log("Missing files: %s. Run the installer again from the zip." % ", ".join(sorted(missing)))


OVERRIDES_PATH = os.path.join(HERE, "overrides.json")
_ov_lock = threading.Lock()


def load_overrides():
    return read_data(OVERRIDES_PATH)


def _rekeyed(old, new_key):
    """On-screen changes under the keys new_key(old key) gives. A moved one counts more than what was there."""
    data = {}
    for key, entry in old.items():
        to = new_key(key)
        data[to] = dict(data.get(to, {}), **entry) if to != key else dict(entry, **data.get(to, {}))
    return data


def rekey_overrides(new_key):
    with _ov_lock:
        old = load_overrides()
        data = _rekeyed(old, new_key)
        if list(data) != list(old):
            write_json(OVERRIDES_PATH, data)
        return data


def move_overrides(event_id, old, new):
    """An event got a new start: its color, emoji and hiding on the screen go along. They are kept by start, as
    calendar|id|start; for a repeating event each changed day has its own."""
    def shown(v):
        return _iso(v.astimezone() if isinstance(v, datetime) else v)
    old, new = _from_iso(old), _from_iso(new)

    def new_key(key):
        head, found, when = key.rpartition("|%s|" % event_id)
        if not found:
            return key
        if when == shown(old):
            return head + found + shown(new)
        try:
            at = _from_iso(when)
            if isinstance(at, datetime) and isinstance(old, datetime) and isinstance(new, datetime):
                def wall(v):
                    return v.astimezone().replace(tzinfo=None)
                return head + found + shown(wall(at) + (wall(new) - wall(old)))
            if not isinstance(at, datetime) and not isinstance(old, datetime) and not isinstance(new, datetime):
                return head + found + shown(at + (new - old))
        except ValueError:
            pass
        return key
    rekey_overrides(new_key)


def public_overrides(cfg):
    """What the screen gets. A hidden event keeps its title for the list of hidden ones, but not when it's private."""
    data, busy = load_overrides(), busy_word(cfg)
    for cal in cfg.get("calendars", []) if data else []:
        src, prefix = (cal.get("ics") or "").strip(), cal.get("name", "Calendar") + "|"
        cached = src and _cached_ics(src)
        private = _private_uids(cached[1]) if cached else ()
        if not private:
            continue
        # changes made to one without a UID were kept under its title before 1.4.3
        by_title = {prefix + ev.get("SUMMARY", "(No title)"): prefix + _no_uid(ev) for ev in cached[1] if not ev.get("UID") and _no_uid(ev) in private}

        def new_key(key):
            for old in (key, key.rsplit("|", 1)[0]):
                if old in by_title:
                    return by_title[old] + key[len(old):]
            return key
        if any(new_key(k) != k for k in data):
            data = rekey_overrides(new_key)
        def is_private(key):
            rest = key[len(prefix):]
            return key.startswith(prefix) and (rest in private or rest.rsplit("|", 1)[0] in private)
        # remembered, because the event may leave its calendar one day and stay in the list of hidden ones
        fresh = [k for k, entry in data.items() if entry.get("title") and not entry.get("private") and is_private(k)]
        if fresh:
            with _ov_lock:
                data = load_overrides()
                for k in fresh:
                    if k in data:
                        data[k]["private"] = True
                write_json(OVERRIDES_PATH, data)
    return {k: dict(entry, title=busy) if busy and entry.get("private") and entry.get("title") else entry for k, entry in data.items()}


def public_board(cfg, data=None):
    """What the screen gets. A countdown keeps the title of the event it was made from, but not when that's private."""
    b, busy = data or load_board(), busy_word(cfg)
    c = b.get("countdown") or {}
    if c.get("mode") == "filter" or not c.get("label"):
        return b
    if not c.get("private"):
        for cal in cfg.get("calendars", []):
            src = (cal.get("ics") or "").strip()
            cached = src and _cached_ics(src)
            private = _private_uids(cached[1]) if cached else ()
            if private and any(str(ev.get("SUMMARY", "")).strip()[:60] == c["label"].strip()[:60] for ev in cached[1] if (ev.get("UID") or _no_uid(ev)) in private):
                c["private"] = True
                with _board_lock:  # remembered, because the event may leave its calendar before the day comes
                    now = load_board()
                    if (now.get("countdown") or {}).get("label") == c["label"]:
                        now["countdown"]["private"] = True
                        write_json(BOARD_PATH, now)
                break
    return dict(b, countdown=dict(c, label=busy)) if busy and c.get("private") else b


def save_override(body):
    """body: {"key": "...", "color": "#hex"|null, "emoji": "x"|null, "hidden": bool, "title": "...", "date": "..."}
    Empty values remove that change; a key with nothing left is removed."""
    key = str(body.get("key") or "")[:600]
    if not key:
        raise ValueError("missing key")
    with _ov_lock:
        data = load_overrides()
        entry = dict(data.get(key, {}))
        if "color" in body:
            c = body.get("color")
            if c and HEX_RE.match(c):
                entry["color"] = c
            else:
                entry.pop("color", None)
        if "emoji" in body:
            e = str(body.get("emoji") or "").strip()[:8]
            if e:
                entry["emoji"] = e
            else:
                entry.pop("emoji", None)
        if "strong" in body:
            if body.get("strong"):
                entry["strong"] = True
            else:
                entry.pop("strong", None)
        if "filters" in body:
            fl = body.get("filters")
            names = []
            if isinstance(fl, list):
                for n in fl:
                    n = _clean_str(n, 30)
                    if n and n not in names:
                        names.append(n)
            if names:
                entry["filters"] = names[:10]
            else:
                entry.pop("filters", None)
        if "hidden" in body:
            if body.get("hidden"):
                entry["hidden"] = True
                entry["title"] = str(body.get("title") or "")[:200]
                entry["date"] = str(body.get("date") or "")[:40]
            else:
                for k in ("hidden", "title", "date", "private"):
                    entry.pop(k, None)
        if entry:
            data[key] = entry
        else:
            data.pop(key, None)
        write_json(OVERRIDES_PATH, data)
        return data


# ---------------------------------------------------------------------------
# Setup wizard support
# ---------------------------------------------------------------------------

HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def apply_timezone(cfg):
    """Use the timezone chosen in setup. Matters on Android, where background apps
    may not know the tablet's time zone."""
    tz = (cfg.get("timezone") or "").strip()
    if tz and hasattr(time, "tzset"):
        os.environ["TZ"] = tz
        time.tzset()


def write_config(cfg):
    with _config_lock:
        write_json(CONFIG_PATH, cfg, indent=2)
        try:
            write_json(CONFIG_COPY, cfg, indent=2)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Other devices on the Wi-Fi: phones that follow the Family calendar, and the
# dashboard page itself when the family turns that on
# ---------------------------------------------------------------------------
_turned_away = {"seen": False}  # has another device been refused since the start?


def only_this_device(cfg):
    """Is the server set to answer on this device alone ("host" in config.json)?"""
    host = str(cfg.get("host", "127.0.0.1")).strip().lower()
    return host in ("localhost", "::1") or host.startswith("127.")


@changes_config
def ready_for_phones(cfg):
    """Once: makes the key for the Family calendar's link. A family that already lets other devices in keeps what
    works for them today; a new one never starts with that."""
    if cfg.get("feed_key"):
        return cfg
    cfg["feed_key"] = secrets.token_urlsafe(16)
    if cfg.get("setup_complete"):
        if not only_this_device(cfg):
            cfg["feed_old_link"] = True  # phones may be using the link from before there was a key
        if cfg.get("allowed_hosts"):
            cfg.setdefault("wifi_dashboard", True)  # a name of their own in config.json is only for opening it from elsewhere
    try:
        write_config(cfg)
    except OSError as e:
        _log("Couldn't save the key for the phones' link: %s" % e)
    return cfg


def right_feed_key(cfg, given):
    """given: the keys in the link, or None when it has none."""
    if not given:
        return bool(cfg.get("feed_old_link"))
    return bool(cfg.get("feed_key")) and hmac.compare_digest(given[0].encode("utf-8"), str(cfg["feed_key"]).encode("utf-8"))


def phone_links(cfg):
    """The Family calendar's link for phones, with this device's address on the home network."""
    host = str(cfg.get("host") or "0.0.0.0").strip()
    if host == "0.0.0.0":
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.168.1.1", 9))  # only picks the network connection to use; nothing is sent
                host = s.getsockname()[0]
        except OSError:
            host = ""
        if not host or host.startswith(("127.", "0.")):
            host = "<direcci\u00f3n de esta tableta>" if cfg.get("language") == "es" else "<this tablet's address>"
    return ["http://%s:%d/family.ics?key=%s" % (host, int(cfg.get("port", 8765)), cfg.get("feed_key", ""))]


def setup_view(cfg):
    """The config for the wizard, with passwords and keys left out."""
    v = copy.deepcopy(cfg)
    inbox = v.setdefault("email_inbox", {})
    inbox["has_app_password"] = bool(inbox.get("app_password"))
    inbox["has_api_key"] = bool(inbox.get("anthropic_api_key"))
    inbox["app_password"] = ""
    inbox["anthropic_api_key"] = ""
    v["setup_complete"] = bool(cfg.get("setup_complete"))
    v.pop("feed_key", None)
    if isinstance(v.get("hue"), dict):
        v["hue"].pop("username", None)
    closed = only_this_device(cfg)
    # nothing about other devices unless one can get this far, or has tried through a proxy
    if not closed or cfg.get("wifi_dashboard") or _turned_away["seen"]:
        v["network"] = {"links": [] if closed else phone_links(cfg), "old_link": bool(cfg.get("feed_old_link")) and not closed}
    return v


def _clean_str(v, limit=200):
    return str(v or "").strip()[:limit]


def clean_filters(items):
    """Your own filters, like Trips or School: [{"name", "color", "emoji"}]."""
    out, seen = [], set()
    for f in items if isinstance(items, list) else []:
        if not isinstance(f, dict):
            continue
        name = _clean_str(f.get("name"), 30)
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        color = f.get("color") if HEX_RE.match(str(f.get("color") or "")) else ""
        out.append({"id": f.get("id"), "name": name, "color": color, "emoji": _clean_str(f.get("emoji"), 8)})
    return out[:20]


@changes_config
def save_setup(new):
    """Checks the wizard's answers and writes them into config.json. Returns (cfg, errors)."""
    cfg = load_config()
    errors = []

    loc = new.get("location") or {}
    try:
        lat, lon = float(loc["lat"]), float(loc["lon"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
        cfg["location"] = {"name": _clean_str(loc.get("name"), 80) or "Home", "lat": round(lat, 4), "lon": round(lon, 4)}
    except (KeyError, TypeError, ValueError):
        errors.append("Pick a location.")

    tz = _clean_str(new.get("timezone"), 60)
    if tz:
        zone = _get_tz(tz)
        if zone is None and ZoneInfo is not None:
            try:
                ZoneInfo(tz)
            except Exception:
                tz = ""
        tz = _zone_name(zone) or tz
        if tz:
            cfg["timezone"] = tz

    people = clean_people(new.get("people"))
    new_people = settle_ids("people", people, cfg.get("people"))
    cfg["people"] = people
    person_names = {p["name"] for p in people}

    cals, family = [], None
    for c in new.get("calendars") or []:
        name = _clean_str(c.get("name"), 40)
        color = c.get("color") if HEX_RE.match(str(c.get("color", ""))) else "#4f8cff"
        if c.get("source") == "dashboard":
            if family is None:
                family = {"id": c.get("id"), "name": name or "Family", "color": color, "source": "dashboard"}
                if c.get("quiet"):
                    family["quiet"] = True
                cals.append(family)
            continue
        link = clean_link(_clean_str(c.get("ics"), 2000))
        if not link:
            continue
        if not re.match(r"^(https?|webcal)://", link, re.I):
            errors.append(f'The link for "{name or "a calendar"}" should start with https:// or webcal://')
            continue
        entry = {"id": c.get("id"), "name": name or "Calendar", "color": color, "ics": link}
        if c.get("quiet"):
            entry["quiet"] = True
        who = c.get("person")
        who = who if who in person_names else new_people.get(who)  # a page that still sends the old name
        if who:
            entry["person"] = who
        cals.append(entry)
    if family is None:
        cals.insert(0, {"name": "Family", "color": "#2bb673", "source": "dashboard"})
    old_cals, new_cals, new_filters = cfg.get("calendars"), settle_ids("calendars", cals, cfg.get("calendars")), {}
    cfg["calendars"] = cals

    old_inbox = cfg.get("email_inbox", {})
    ni = new.get("email_inbox") or {}
    inbox = dict(old_inbox)
    inbox["enabled"] = bool(ni.get("enabled"))
    inbox["imap_host"] = _clean_str(ni.get("imap_host"), 100) or old_inbox.get("imap_host", "imap.gmail.com")
    inbox["imap_port"] = int(old_inbox.get("imap_port", 993))
    inbox["username"] = _clean_str(ni.get("username"), 120)
    if ni.get("app_password"):
        inbox["app_password"] = _clean_str(ni["app_password"], 100)
    inbox["allowed_senders"] = [e.strip().lower() for e in (ni.get("allowed_senders") or []) if EMAIL_RE.match(e.strip())]
    inbox["use_claude"] = bool(ni.get("use_claude"))
    inbox["bounce_unknown_senders"] = bool(ni.get("bounce_unknown_senders", old_inbox.get("bounce_unknown_senders", False)))
    if ni.get("anthropic_api_key"):
        inbox["anthropic_api_key"] = _clean_str(ni["anthropic_api_key"], 300)
    inbox.setdefault("folder", "INBOX")
    inbox.setdefault("check_every_minutes", 2)
    inbox.setdefault("claude_model", "claude-haiku-5-5")
    if inbox["enabled"]:
        if not EMAIL_RE.match(inbox["username"]):
            errors.append("Enter the dashboard's email address, or turn email forwarding off.")
        if not inbox.get("app_password"):
            errors.append("Enter the app password for the dashboard's email, or turn email forwarding off.")
    cfg["email_inbox"] = inbox

    fl = dict(cfg.get("flights", {}))
    try:
        fl["radius_miles"] = max(1, min(50, int(float((new.get("flights") or {}).get("radius_miles", fl.get("radius_miles", 10))))))
    except (TypeError, ValueError):
        pass
    cfg["flights"] = fl

    cfg["merge_duplicates"] = new.get("merge_duplicates", cfg.get("merge_duplicates", True)) is not False
    cfg["overlap_warnings"] = new.get("overlap_warnings", cfg.get("overlap_warnings", True)) is not False
    cfg["private_busy"] = new.get("private_busy", cfg.get("private_busy", True)) is not False
    cfg["weather_alerts"] = new.get("weather_alerts", cfg.get("weather_alerts", True)) is not False
    if new.get("language") in ("en", "es"):
        cfg["language"] = new["language"]
    try:
        cfg["idle_minutes"] = max(0, min(30, int(new.get("idle_minutes", cfg.get("idle_minutes", 3)))))
    except (TypeError, ValueError):
        pass
    if "update_channel" in new:
        cfg["update_channel"] = "dev" if new.get("update_channel") == "dev" else "live"
    if "auto_update" in new:
        cfg["auto_update"] = bool(new.get("auto_update"))
    if "update_url" in new:
        u = clean_link(_clean_str(new.get("update_url"), 500))
        if u and not re.match(r"^https://", u, re.I):
            errors.append("The update link should start with https://")
        else:
            cfg["update_url"] = u
    if "filters" in new:
        filters = clean_filters(new.get("filters"))
        new_filters = settle_ids("filters", filters, cfg.get("filters"))
        cfg["filters"] = filters
    if "wifi_dashboard" in new:
        cfg["wifi_dashboard"] = bool(new["wifi_dashboard"])
    if cfg.get("feed_old_link") and "feed_old_link" in new:  # can be turned off, never back on
        cfg["feed_old_link"] = bool(new["feed_old_link"])

    nd = new.get("night_dim") or {}
    night = dict(cfg.get("night_dim", {}))
    night["enabled"] = bool(nd.get("enabled"))
    night["blackout"] = bool(nd.get("blackout"))
    for k in ("start", "end"):
        if HHMM_RE.match(str(nd.get(k, ""))):
            night[k] = nd[k]
    cfg["night_dim"] = night

    if errors:
        return None, errors
    cfg["setup_complete"] = True
    try:
        with carried_names(old_cals, new_people, new_cals, new_filters):
            write_config(cfg)
    except OSError as e:
        _log("Settings couldn't be saved: %s" % e)
        return None, ["Couldn't save. This device's storage may be full."]
    apply_timezone(cfg)
    with _ics_lock:
        _ics_cache.clear()
    return cfg, []


def test_calendar_link(link):
    link = clean_link(link)
    if not re.match(r"^(https?|webcal)://", link, re.I):
        return {"ok": False, "error": "Calendar links start with https:// or webcal://"}
    try:
        raw = _download_ics(link)[0]
    except urllib.error.HTTPError as e:
        hint = " Copy the secret iCal address again; it may have been reset." if e.code in (401, 403, 404) else ""
        return {"ok": False, "error": f"The calendar service said no (error {e.code}).{hint}"}
    except Exception as e:
        return {"ok": False, "error": "Couldn't reach that link: " + without_secrets(e, {"calendars": [{"ics": link}]})}
    if "BEGIN:VCALENDAR" not in raw:
        return {"ok": False, "error": "That link opens a web page, not a calendar feed. Use the iCal (.ics) address."}
    try:
        _check_ics(raw)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    m = re.search(r"^X-WR-CALNAME:(.+)$", raw, re.M)
    today = date.today()
    count = len(events_in_range(parse_ics(raw), today, today + timedelta(days=30), "test", "#000"))
    return {"ok": True, "name": unescape(m.group(1).strip()) if m else "", "upcoming": count}


def login_to_test(saved, asked):
    """(server, address, password). A blank password means the saved one, but only for the server and address it was saved for."""
    was = saved.get("imap_host") or "imap.gmail.com"
    host, user = _clean_str(asked.get("imap_host")) or was, _clean_str(asked.get("username"))
    same = (host.lower(), user.lower()) == (was.lower(), str(saved.get("username") or "").strip().lower())
    return host, user, str(asked.get("app_password") or (saved.get("app_password") if same else "") or "")


def test_email_login(host, username, password):
    if not username or not password:
        return {"ok": False, "error": "Enter the email address and app password first."}
    try:
        conn = imap_connect(host, timeout=20)
    except ssl.SSLCertVerificationError:
        return {"ok": False, "error": "The mail server's security certificate couldn't be verified, so the password wasn't sent. Check the date and time on this device."}
    except Exception:
        return {"ok": False, "error": "Couldn't reach the mail server. Check the internet connection and the server name."}
    try:
        conn.login(username, password.replace(" ", ""))
        typ, data = conn.select("INBOX", readonly=True)
        return {"ok": True, "messages": int(data[0]) if data and data[0] else 0}
    except imaplib.IMAP4.error as e:
        msg = str(e)
        if "AUTHENTICATIONFAILED" in msg.upper() or "invalid credentials" in msg.lower():
            msg = ("The login was rejected. Use a 16-letter app password, not the account's regular password, "
                   "and check that 2-Step Verification is on for that Gmail account.")
        return {"ok": False, "error": msg}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def search_places(q):
    q = (q or "").strip()
    if len(q) < 2:
        return []
    url = ("https://geocoding-api.open-meteo.com/v1/search?count=6&language=en&format=json&name="
           + urllib.parse.quote(q))
    data = json.loads(http_get(url, timeout=10))
    out = []
    for r in data.get("results") or []:
        label = ", ".join(x for x in (r.get("name"), r.get("admin1"), r.get("country_code")) if x)
        out.append({"label": label, "name": f"{r.get('name')}, {r.get('admin1') or r.get('country_code') or ''}".strip(", "),
                    "lat": r.get("latitude"), "lon": r.get("longitude"), "timezone": r.get("timezone")})
    return out


# plain IP addresses and the endings home routers and Tailscale use
HOME_NAME_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$|\.(local|localhost|lan|home|internal|home\.arpa|fritz\.box|ts\.net)$")
STATIC_RE = re.compile(r"/(css|js)/[a-z0-9\-]+\.(css|js)")
PAGES = {"/": "/index.html", "/index.html": "/index.html", "/setup": "/setup.html", "/setup.html": "/setup.html"}


LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")  # this device itself
PROXY_HEADERS = ("X-Forwarded-For", "Forwarded", "X-Real-IP")  # something on this device passing on a request from another one

# What the pages may load: their own scripts, the forecast, map tiles and photos of planes
PAGE_RULES = ("default-src 'self'; script-src 'self'%s; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; "
              "connect-src 'self' https://api.open-meteo.com; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")


def page_rules(page):
    """The Content-Security-Policy for a page. A script written inside the page itself (setup.html has one) is
    allowed by its checksum, so nothing that gets into the page later can run."""
    import base64
    marks = ""
    if page in PAGES.values():
        with open(os.path.join(HERE, page[1:]), encoding="utf-8") as f:  # reads line ends the way a browser does
            for script in re.findall(r"<script>(.*?)</script>", f.read(), re.S):
                marks += " 'sha256-%s'" % base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
    return PAGE_RULES % marks


# What another device sees instead of the dashboard. js/i18n.js doesn't load there, so both languages are here.
ONLY_HERE = {
    "en": ("Family Dashboard", "This dashboard only opens on its own device",
           'To open it on other devices on your Wi-Fi, go to Settings, Calendars on the dashboard itself and turn on '
           '"Other devices on your Wi-Fi can open the dashboard".'),
    "es": ("Family Dashboard", "Este panel solo se abre en su propio dispositivo",
           'Para abrirlo en otros dispositivos de tu Wi-Fi, ve a Ajustes, Calendarios en el propio panel y activa '
           '"Otros dispositivos de tu Wi-Fi pueden abrir el panel".'),
}
ONLY_HERE_PAGE = """<!DOCTYPE html>
<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>%s</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f3f0ea;color:#1d2127;font:18px/1.5 system-ui,sans-serif}
main{max-width:480px;padding:32px}h1{font-weight:500;font-size:28px;line-height:1.2;margin:0 0 12px}p{margin:0;color:#5b626c}</style></head>
<body><main><h1>%s</h1><p>%s</p></main></body></html>
"""


class Handler(SimpleHTTPRequestHandler):
    timeout = 30  # seconds without a byte; a connection that stops halfway is dropped

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def parse_request(self):
        """Every request comes through here, whatever its method, so none can go around the checks."""
        return super().parse_request() and not self.refused() and not self.kept_out()

    def end_headers(self):
        path = getattr(self, "path", None) or ""
        # pages and scripts are checked for changes each time, so an update never mixes old and new files
        if self.command in ("GET", "HEAD") and not path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")  # map tiles ask for more themselves (js/details.js)
        try:
            self.send_header("Content-Security-Policy", page_rules(path))
        except (OSError, ValueError):
            self.send_header("Content-Security-Policy", PAGE_RULES % "")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass  # keep the console quiet

    def send_body(self, body, kind, status=200, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, obj, status=200):
        self.send_body(json.dumps(obj).encode("utf-8"), "application/json", status, [("Cache-Control", "no-store")])

    def read_json_body(self, limit=2_000_000):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= limit:
            raise ValueError("too large")
        body = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(body, dict):
            raise ValueError("not what the dashboard sends")
        return body

    # private links, passwords, lights and maintenance: only on the dashboard device
    LOCAL_ONLY = ("/api/setup", "/api/people", "/api/update", "/api/backups", "/api/restart", "/api/hue", "/api/bugreport", "/api/health", "/api/log")

    def blocked(self, path, cfg):
        if path.startswith(self.LOCAL_ONLY) and not self.is_local(cfg):
            self.send_json({"error": "This only works on the dashboard device itself."}, 403)
            return True
        return False

    def host_name(self):
        """The name or address the dashboard was opened by."""
        try:
            return (urllib.parse.urlsplit("//" + (self.headers.get("Host") or "").strip()).hostname or "").lower()
        except ValueError:
            return "?."

    def is_here(self):
        """Does the request come from the dashboard's own device? One that a program on it passes on for
        another device (a proxy, like tailscale serve) doesn't count."""
        return (self.client_address[0] in LOOPBACK and self.host_name() in ("localhost", "127.0.0.1", "::1")
                and not any(self.headers.get(h) for h in PROXY_HEADERS))

    def is_local(self, cfg):
        """Setup pages show private links and passwords, so only this device may open them."""
        return self.is_here() or bool(cfg.get("allow_remote_setup"))

    def refused(self):
        """Pages from other websites open in the same browser can't read or change the dashboard. Its own
        pages always come from an address in this home, never from a website's name."""
        name = self.host_name()
        ok = "." not in name or ":" in name or HOME_NAME_RE.search(name)
        if not ok:
            try:
                ok = name in [str(h).lower() for h in load_config().get("allowed_hosts") or []]
            except Exception:
                pass
        # another website may link to the page itself, but not load it, or anything else, behind the scenes
        origin = (self.headers.get("Origin") or "").strip().lower()
        if ok and (self.command not in ("GET", "HEAD") or self.path.split("?")[0] not in PAGES):
            ok = (not origin or origin.split("://", 1)[-1] == (self.headers.get("Host") or "").strip().lower())
            ok = ok and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")
        if not ok:
            self.close_connection = True
            self.send_json({"error": "This address isn't allowed."}, 403)
        return not ok

    def kept_out(self):
        """Other devices only get the Family calendar, with the key from its link, unless Settings lets them in."""
        if self.is_here():
            return False
        try:
            cfg = load_config()
        except Exception:
            cfg = {}
        me = self.client_address[0]
        # opened on this device by its own Wi-Fi address; Settings still wants localhost
        own = me == self.host_name() == self.connection.getsockname()[0] and not any(self.headers.get(h) for h in PROXY_HEADERS)
        if cfg.get("wifi_dashboard") or cfg.get("allow_remote_setup") or own:
            return False
        path, _, query = self.path.partition("?")
        if self.command in ("GET", "HEAD") and path == "/family.ics" and right_feed_key(cfg, urllib.parse.parse_qs(query).get("key")):
            return False
        self.close_connection = True
        _turned_away["seen"] = True
        if self.command in ("GET", "HEAD") and path in PAGES:
            lang = "es" if cfg.get("language") == "es" else "en"
            self.send_body((ONLY_HERE_PAGE % ((lang,) + ONLY_HERE[lang])).encode("utf-8"), "text/html; charset=utf-8", 403)
        else:
            self.send_json({"error": "This only works on the dashboard device itself."}, 403)
        return True

    def do_HEAD(self):
        self.do_GET()  # the same checks and answers; send_body leaves out the content

    def do_POST(self):
        self.answered = False
        try:
            self.answer_post()
        except (ConnectionError, TimeoutError):
            raise  # nobody is listening any more
        except Exception as e:
            _log("Couldn't use a request for %s: %r" % (self.path.split("?")[0][:60], e))
            if not self.answered:
                bad = isinstance(e, (ArithmeticError, AttributeError, LookupError, TypeError, ValueError))
                self.send_json({"error": "Bad request." if bad else "The dashboard couldn't save that. Try again."}, 400 if bad else 500)

    def send_response(self, *args, **kwargs):
        self.answered = True
        super().send_response(*args, **kwargs)

    def answer_post(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            cfg = load_config()
            # years of Family events can make an export large
            body = self.read_json_body(20_000_000) if path == "/api/backups/import" and self.is_local(cfg) else self.read_json_body()
        except Exception as e:
            return self.send_json({"error": f"Bad request: {e}"}, 400)
        if self.blocked(path, cfg):
            return
        if path.startswith("/api/setup"):
            if path == "/api/setup":
                saved, errors = save_setup(body)
                return self.send_json({"ok": not errors, "errors": errors}, 200 if not errors else 400)
            if path == "/api/setup/test-calendar":
                return self.send_json(test_calendar_link(body.get("ics")))
            if path == "/api/setup/test-email":
                return self.send_json(test_email_login(*login_to_test(cfg.get("email_inbox") or {}, body)))
            return self.send_json({"error": "not found"}, 404)
        if path == "/api/family":
            try:
                all_day = bool(body.get("allDay"))
                start, end = _from_iso(body["start"]), _from_iso(body["end"])
                if end <= start:
                    end = start + (timedelta(days=1) if all_day else timedelta(hours=1))
                ev = add_family_event(body.get("title"), start, end, all_day, body.get("location", ""),
                                      body.get("description", ""), source={"type": "manual"},
                                      person=body.get("person") or "Everyone")
                return self.send_json({"event": ev})
            except (KeyError, ValueError) as e:
                return self.send_json({"error": f"Could not save: {e}"}, 400)
        if path == "/api/board":
            return self.send_json({"board": public_board(cfg, save_board(body))})
        if path == "/api/bugreport":
            if not is_dev_build():
                return self.send_json({"error": "Bug reports are only on Dev builds."}, 404)
            try:
                return self.send_json(make_bug_report(cfg, body))
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
        if path == "/api/whatsnew/seen":
            whats_new_seen()
            return self.send_json({"ok": True})
        if path in ("/api/update", "/api/backups", "/api/backups/restore", "/api/backups/export", "/api/backups/import", "/api/restart"):
            try:
                if path == "/api/update":
                    return self.send_json(apply_update(cfg))
                if path == "/api/backups":
                    return self.send_json({"ok": True, "name": backup_now(), "backups": list_backups()})
                if path == "/api/backups/restore":
                    return self.send_json(restore_backup(body.get("name")))
                if path == "/api/backups/export":
                    # someone using Settings from another computer gets the file there instead
                    return self.send_json({"ok": True, "saved": export_to_downloads() if self.is_here() else None})
                if path == "/api/backups/import":
                    data = body.get("data")
                    if body.get("name"):
                        waiting = [x["path"] for x in list_exports() if x["name"] == body["name"]]
                        if not waiting:
                            raise ValueError("That file isn't in Downloads any more.")
                        data = read_json(waiting[0])
                    return self.send_json(import_settings(data))
                schedule_restart()
                return self.send_json({"ok": True})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
        if path.startswith("/api/hue"):
            try:
                if path == "/api/hue/pair":
                    return self.send_json(hue_pair(body.get("ip")))
                if path == "/api/hue/forget":
                    return self.send_json(hue_forget())
                if path == "/api/hue/rooms":
                    return self.send_json(hue_set_rooms(body.get("rooms")))
                if path in ("/api/hue/all-off", "/api/hue/all-on"):
                    return self.send_json(hue_all(path.endswith("on")))
                if path == "/api/hue/undo-off":
                    return self.send_json(hue_undo_off())
                m = re.fullmatch(r"/api/hue/group/(\d+)", path)
                if m:
                    return self.send_json(hue_set_group(m.group(1), body))
                m = re.fullmatch(r"/api/hue/light/(\d+)", path)
                if m:
                    return self.send_json(hue_set_light(m.group(1), body))
                m = re.fullmatch(r"/api/hue/sensor/(\d+)", path)
                if m:
                    return self.send_json(hue_set_sensor(m.group(1), body))
            except HueError as e:
                return self.send_json({"error": str(e)}, 502)
            return self.send_json({"error": "not found"}, 404)
        if path == "/api/overrides":
            try:
                save_override(body)
                return self.send_json({"overrides": public_overrides(cfg)})
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
        if path == "/api/people":
            saved = save_people(body.get("people"), body.get("allowed_senders"))
            return self.send_json({"ok": True, "people": get_people(saved),
                                   "allowed_senders": saved.get("email_inbox", {}).get("allowed_senders", [])})
        m = re.fullmatch(r"/api/inbox/([0-9a-f]{6,16})", path)
        if m:
            out, code = inbox_action(m.group(1), body.get("action"), body)
            return self.send_json(out, code)
        m = re.fullmatch(r"/api/family/([0-9a-f]{6,32})", path)
        if m:
            names = [p["name"] for p in get_people(cfg)] + ["Everyone"]
            if body.get("person") not in names:
                return self.send_json({"error": "unknown person"}, 400)
            ev = update_family_event(m.group(1), person=body["person"])
            return self.send_json({"event": ev} if ev else {"error": "not found"}, 200 if ev else 404)
        return self.send_json({"error": "not found"}, 404)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        m = re.fullmatch(r"/api/family/([0-9a-f]{6,32})", path)
        if not m:
            return self.send_json({"error": "not found"}, 404)
        return self.send_json({"deleted": delete_family_event(m.group(1))})

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        try:
            cfg = load_config()
        except Exception as e:
            return self.send_json({"error": f"config.json could not be read: {e}"}, 500)
        if self.blocked(parsed.path, cfg):
            return

        if parsed.path.startswith("/api/setup"):
            if parsed.path == "/api/setup":
                return self.send_json(setup_view(cfg))
            if parsed.path == "/api/setup/places":
                try:
                    return self.send_json({"results": search_places((qs.get("q") or [""])[0])})
                except Exception as e:
                    _log("Place search problem: %s" % e)
                    return self.send_json({"error": "Place search isn't working right now."}, 502)
            return self.send_json({"error": "not found"}, 404)
        if parsed.path == "/api/config":
            return self.send_json({
                "setup_complete": bool(cfg.get("setup_complete")),
                "merge_duplicates": cfg.get("merge_duplicates", True) is not False,
                "overlap_warnings": cfg.get("overlap_warnings", True) is not False,
                "filters": clean_filters(cfg.get("filters")),
                "location": cfg.get("location"),
                "people": [{"name": p["name"], "color": p["color"]} for p in get_people(cfg)],
                "version": APP_VERSION,
                "update_available": _update_state.get("available"),
                "update_channel": update_channel(cfg),
                "installed": installed_at(),
                "checked": last_checked(),
                "whats_new": whats_new(),
                "dev_build": is_dev_build(),
                "weather_alerts": cfg.get("weather_alerts", True) is not False,
                "language": cfg.get("language", "en") if cfg.get("language") in ("en", "es") else "en",
                "idle_minutes": int(cfg.get("idle_minutes", 3) or 0),
                "calendars": [{"name": c.get("name"), "color": c.get("color"), "family": c.get("source") == "dashboard",
                               "person": c.get("person"), "quiet": bool(c.get("quiet")),
                               "configured": c.get("source") == "dashboard" or bool((c.get("ics") or "").strip())}
                              for c in cfg.get("calendars", [])],
                "flights": {k: cfg.get("flights", {}).get(k) for k in ("radius_miles", "refresh_seconds", "source")},
                "night_dim": cfg.get("night_dim", {}),
                "calendar_refresh_minutes": cfg.get("calendar_refresh_minutes", 10),
            })
        if parsed.path == "/api/events":
            try:
                start = date.fromisoformat(qs["start"][0])
                end = date.fromisoformat(qs["end"][0])
                # the longest the page asks for is the search: two months back and a year ahead
                if not (0 <= (end - start).days <= 450 and 1900 <= start.year and end.year <= 2200):
                    raise ValueError
            except Exception:
                return self.send_json({"error": "start and end (YYYY-MM-DD) are required, at most 450 days apart"}, 400)
            events, errors, stale = get_calendar_events(cfg, start, end, force=(qs.get("refresh") or ["0"])[0] == "1")
            return self.send_json({"events": events, "errors": [without_secrets(e, cfg) for e in errors], "stale": stale})
        if parsed.path == "/api/inbox":
            with _family_lock:
                log = _load_family()["inbox_log"]
            return self.send_json({"log": public_inbox(log),
                                   "needs_look": sum(1 for e in log if e.get("status") in NEEDS_LOOK),
                                   "enabled": bool(cfg.get("email_inbox", {}).get("enabled")),
                                   "address": cfg.get("email_inbox", {}).get("username", "")})
        if parsed.path == "/api/people":
            return self.send_json({"people": get_people(cfg),
                                   "allowed_senders": cfg.get("email_inbox", {}).get("allowed_senders", [])})
        if parsed.path == "/family.ics":
            return self.send_body(family_ics().encode("utf-8"), "text/calendar; charset=utf-8")
        if parsed.path == "/api/overrides":
            return self.send_json({"overrides": public_overrides(cfg)})
        if parsed.path == "/api/board":
            return self.send_json({"board": public_board(cfg)})
        if parsed.path == "/api/alerts":
            return self.send_json(weather_alerts(cfg))
        if parsed.path in ("/api/update", "/api/backups"):
            if parsed.path == "/api/update":
                info = check_update(cfg)
                _update_state.update(checked=time.time(), available=_for_the_dot(info))
                return self.send_json(info)
            return self.send_json({"backups": list_backups(), "version": APP_VERSION,
                                   "exports": [{"name": x["name"], "time": x["time"]} for x in list_exports()]})
        if parsed.path == "/api/log":
            return self.send_json({"lines": [without_secrets(line, cfg) for line in list(LOG_LINES)]})
        if parsed.path == "/api/backups/export":
            return self.send_body(json.dumps(export_settings(), indent=1).encode("utf-8"), "application/json", headers=[
                ("Content-Disposition", 'attachment; filename="%s"' % export_name()), ("Cache-Control", "no-store")])
        if parsed.path == "/api/health":
            return self.send_json({"problems": [dict(p, title=without_secrets(p["title"], cfg), detail=without_secrets(p["detail"], cfg)) for p in health_list()]})
        if parsed.path == "/api/hue":
            try:
                return self.send_json(hue_status())
            except HueError as e:
                return self.send_json({"paired": True, "error": str(e), "rooms": []})
        m = re.fullmatch(r"/api/aircraft/([0-9a-fA-F]{6})", parsed.path)
        if m:
            return self.send_json({"aircraft": lookup_aircraft(m.group(1))})
        if parsed.path == "/api/flights":
            try:
                d = get_flights(cfg)
                health_set("flights")
                return self.send_json(d)
            except Exception as e:
                health_set("flights", "Flight data unavailable", without_secrets(e, cfg))
                return self.send_json({"error": "Flight data unavailable: " + without_secrets(e, cfg)}, 502)
        if parsed.path in PAGES:
            self.path = PAGES[parsed.path]
        elif STATIC_RE.fullmatch(parsed.path):
            self.path = parsed.path
        elif parsed.path not in ("/favicon.ico",):
            return self.send_json({"error": "not found"}, 404)
        return super().do_HEAD() if self.command == "HEAD" else super().do_GET()


def keep_private():
    """Passwords, private links and events are only for the user that runs the dashboard, not for others on a Raspberry Pi."""
    if hasattr(os, "geteuid") and os.geteuid() == 0 and os.stat(HERE).st_uid:
        return  # started once with sudo: files made now have to stay readable for the usual user
    os.umask(0o077)
    for name in os.listdir(HERE):  # made by older versions
        path = os.path.join(HERE, name)
        try:
            if _is_kept(name) and name != "inbox_drop":  # another user may be the one dropping emails there
                os.chmod(path, 0o700 if os.path.isdir(path) else 0o600)
        except OSError:
            pass


def main():
    keep_private()
    if settle_update():
        time.sleep(30)  # the restart is on its way
        return
    tidy_temp_files()
    cfg = check_settings_file()
    cfg = give_ids(cfg)
    if not cfg.get("setup_complete"):
        whats_new_seen()  # nothing is new on a new tablet
    cfg = ready_for_phones(cfg)
    apply_timezone(cfg)
    installed_at()
    port = int(cfg.get("port", 8765))
    server = ThreadingHTTPServer((cfg.get("host", "127.0.0.1"), port), Handler)
    url = f"http://localhost:{port}"
    print(f"Family Dashboard running at {url}")
    if not cfg.get("setup_complete"):
        print(f"First run: the setup wizard opens at {url}")
    print("Leave this window open. Press Ctrl+C to stop.")
    threading.Thread(target=inbox_worker, daemon=True).start()
    repair_missing_files()
    threading.Thread(target=nightly_worker, daemon=True).start()
    threading.Thread(target=health_worker, daemon=True).start()
    _log("Version %s started" % APP_VERSION)
    if cfg.get("email_inbox", {}).get("enabled"):
        print(f"Checking {cfg['email_inbox'].get('username')} for forwarded emails.")
    if cfg.get("open_browser", True) and "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
