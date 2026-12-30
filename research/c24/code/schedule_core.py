"""Shared types for the C24 dated calendar. No market series or outcomes."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


DAY = timedelta(days=1)
START, END, ASOF = date(2000, 1, 1), date(2027, 1, 31), date(2026, 12, 24)
ROOT = Path(__file__).resolve().parents[1]
ZONES = {
    "US": "America/New_York", "CA": "America/Toronto", "MX": "America/Mexico_City",
    "BR": "America/Sao_Paulo", "GB": "Europe/London", "EU": "Europe/Berlin",
    "DE": "Europe/Berlin", "CH": "Europe/Zurich", "NO": "Europe/Oslo",
    "SE": "Europe/Stockholm", "ZA": "Africa/Johannesburg", "IN": "Asia/Kolkata",
    "CN": "Asia/Shanghai", "HK": "Asia/Hong_Kong", "TH": "Asia/Bangkok",
    "JP": "Asia/Tokyo", "KR": "Asia/Seoul", "ID": "Asia/Jakarta", "SG": "Asia/Singapore",
    "MY": "Asia/Kuala_Lumpur", "TW": "Asia/Taipei", "PH": "Asia/Manila",
    "AU": "Australia/Sydney", "NZ": "Pacific/Auckland", "XX": "UTC",
}
# Decision/release clocks when only a day is stated. Explicit listing times take priority.
CPI = dict(US="08:30", CA="08:30", MX="06:00", BR="09:00", GB="07:00", EU="11:00",
           DE="14:00", CH="08:30", NO="08:00", SE="08:00", ZA="10:00", IN="16:00",
           CN="09:30", HK="16:30", TH="10:00", JP="08:30", KR="08:00", ID="11:00",
           SG="13:00", MY="12:00", TW="16:00", PH="09:00", AU="11:30", NZ="10:45")
BANK = dict(US="14:00", CA="09:45", MX="13:00", BR="18:30", GB="12:00", EU="14:15",
            CH="09:30", NO="10:00", SE="09:30", ZA="15:00", IN="10:00",
            CN="09:00", TH="14:00", JP="12:00", KR="10:00", ID="14:20", SG="08:00",
            MY="15:00", TW="16:30", PH="15:00", AU="14:30", NZ="14:00")
CB_EVENT = dict(US="fed", EU="ecb", JP="boj", GB="boe", AU="rba", CN="lpr")
OTHER_TIMES = dict(opec="12:00", msci="12:00", auction10="13:00", auction30="13:00",
                   eia_gas="10:30", payrolls="08:30")
FIELDS = ("event", "country", "date", "time", "zone", "known", "retired", "quality", "source")
BOUNDS = ("event", "country", "first", "last", "scope", "source")


def cb_event(cc):
    return CB_EVENT.get(cc, "local_cb")


def cpi_event(cc):
    return "us_cpi" if cc == "US" else "local_cpi"


def iso(d):
    return date.fromisoformat(d) if isinstance(d, str) and d else d


def release_clock(event, country, day):
    if event in OTHER_TIMES:
        return OTHER_TIMES[event]
    if event in ("us_cpi", "local_cpi"):
        return CPI[country]
    if event == "fed" and day < date(2013, 3, 1):
        press = {2011: (4, 6, 11), 2012: (1, 4, 6, 9, 12)}
        return "12:30" if day.month in press.get(day.year, ()) else "14:15"
    if event == "ecb" and day < date(2022, 7, 21):
        return "13:45"
    if event == "rba" and day < date(2008, 2, 1):
        return "09:30"
    if country == "CA" and day < date(2023, 1, 1):
        return "10:00"
    if country == "IN" and day < date(2016, 10, 1):
        return "11:00"
    return BANK[country]


def local_date(cc, utc):
    """Do not round a late-UTC publication backwards for an Asian audience."""
    assert utc.tzinfo is not None
    return max(utc.astimezone(timezone.utc).date(), utc.astimezone(ZoneInfo(ZONES[cc])).date())


def csv_bytes(fields, rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


class Sources:
    """Rebuild from source-pinned bytes. Refuse drift, including edited issuer pages."""
    def __init__(self, cache):
        self.cache = Path(cache).resolve()
        if self.cache.is_relative_to(ROOT.parents[1]):
            raise ValueError("Use a cache outside Git")
        with (ROOT / "schedule_sources.csv").open() as f:
            self.rows = {r["source"]: r for r in csv.DictReader(f)}

    def body(self, key):
        body = (self.cache / key).read_bytes()
        if hashlib.sha256(body).hexdigest() != self.rows[key]["sha256"]:
            raise ValueError("Source changed: " + key)
        return body

    def text(self, key):
        return self.body(key).decode("utf-8-sig", errors="replace")

    def json(self, key):
        return json.loads(self.text(key))

    def csv(self, key):
        return csv.DictReader(io.StringIO(self.text(key)))

    def commit(self, key):
        return datetime.fromisoformat(self.rows[key]["commit_utc"])

    def keys(self, prefix):
        return sorted(k for k in self.rows if k.startswith(prefix))

    def fetch(self):
        import requests

        def download(item):
            name, record = item
            target = self.cache / name
            if target.parent != self.cache or not record["url"].startswith("https://"):
                raise ValueError(name)
            if target.exists():
                self.body(name)
                return
            result = requests.get(record["url"], timeout=60, allow_redirects=False,
                                  headers={"User-Agent": "Mozilla/5.0"})
            result.raise_for_status()
            if hashlib.sha256(result.content).hexdigest() != record["sha256"]:
                raise ValueError("Check the original frozen source for " + name)
            target.write_bytes(result.content)

        self.cache.mkdir(exist_ok=True, parents=True)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(download, self.rows.items()))


@dataclass(frozen=True)
class Announcement:
    event: str
    country: str
    date: date
    time: str
    zone: str
    known: date | None
    retired: date | None
    quality: str
    source: str


class Book:
    def __init__(self):
        self.forward = {}
        self.revivals = []
        self.history = {}
        self.spans = defaultdict(list)

    def cover(self, event, cc, start, end, source):
        a, b = max(START, iso(start)), min(END, iso(end))
        if a <= b:
            self.spans[event, cc].append((a, b, source))

    def add(self, event, cc, day, source, known=None, retired=None, clock=None,
            quality="verified", span=0):
        day, known, retired = iso(day), iso(known), iso(retired) or None
        if not START <= day <= (ASOF if known is None else END):
            return
        if known is not None and (known > ASOF or day <= known):
            return
        if retired and retired <= known + DAY:
            return
        zone = "Europe/Vienna" if event == "opec" else ZONES[cc]
        clock = clock or release_clock(event, cc, day)
        if known is None:
            quality = "archive"
        item = Announcement(event, cc, day, clock, zone, known, retired, quality, source)
        key = event, cc, day
        if known is None:
            # Issuer and C12/C03 times precede secondary sources in the archive.
            self.history.setdefault(key, item)
            return
        if span:
            self.cover(event, cc, max(day - DAY * span, known + DAY),
                       min(day, retired - DAY if retired else day), source.split(":")[0])
        old = self.forward.get(key)
        if old is not None:
            # Distinct, non-contiguous C14 publication spells can legitimately
            # revive the same date. Keep each spell with its original issue date.
            if old.retired and known + DAY > old.retired and source.startswith("c14:"):
                self.revivals.append(old)
                self.forward[key] = item
                return
            # Later evidence of the same day cannot improve the *old* clock.
            first = old if old.known <= known else item
            dates = [d for d in (old.retired, retired) if d is not None]
            item = replace(first, retired=min(dates, default=None))
        self.forward[key] = item

    def retire(self, event, cc, day, first_excluded):
        key = event, cc, iso(day)
        old = self.forward[key]
        replacement = iso(first_excluded)
        assert old.known < replacement <= old.date + DAY
        self.forward[key] = replace(old, retired=replacement)

    def coverage(self):
        # Intervals concern *event dates*. Each individual forecast must also
        # pass the applicable local close, notice and withdrawal tests.
        for (event, cc), spans in sorted(self.spans.items()):
            combined = []
            for a, b, source in sorted(spans):
                if combined and combined[-1][1] + DAY >= a:
                    combined[-1][1] = max(combined[-1][1], b)
                else:
                    combined.append([a, b])
            for a, b in combined:
                yield dict(zip(BOUNDS, (event, cc, a, b, "continuous", "schedule.csv")))
        dates = defaultdict(list)
        for event, cc, day in self.history:
            dates[event, cc].append(day)
        for (event, cc), days in sorted(dates.items()):
            yield dict(zip(BOUNDS, (event, cc, min(days), max(days), "archive", "schedule_archive.csv")))

    def output(self):
        def pack(table):
            records = list(table.values()) + (self.revivals if table is self.forward else [])
            records.sort(key=lambda x: (x.event, x.country, x.date, x.known))
            return csv_bytes(FIELDS, (asdict(row) for row in records))
        return {"schedule.csv": pack(self.forward), "schedule_archive.csv": pack(self.history),
                "schedule_coverage.csv": csv_bytes(BOUNDS, self.coverage())}
