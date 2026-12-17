"""Recreate the small offline C14 calendar. All input snapshots predate the flags."""
import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

from .calendar_events import PIN
from .calendar_boj import boj
from .calendar_boe import boe
from .calendar_data import data as payrolls
from .calendar_issuers import official, india
from .calendar_markets import BANK, COUNTRY
from .calendar_rbi import rbi
from .calendar_snapshots import c03, checked


LAST = "2026-12-16"
HORIZON = "2026-12-31"
ROOT = Path(__file__).resolve().parents[2]
RELEASES = {
    "cpi_yoy": "CPI", "core_cpi_yoy": "CPI", "cpi_mom": "CPI", "core_cpi_mom": "CPI",
    "real_gdp_qoq": "GDP", "real_gdp_yoy": "GDP", "unemployment": "jobs", "employment": "jobs",
    "employment_change": "jobs", "wages": "wages",
}


def dash(add, monitor):
    """Country calendars checked into main before the final observation dates."""
    checked(ROOT / "countries/cb_meetings.csv", "2e55cd65ad6faecea8d0e3dbabfbb5088f23a20e30839e5ab75907f32c295673")
    checked(ROOT / "countries/calendar.csv", "c6e43b625fb046e5590be13119da758e443311bd49b1898c1baf204e495d0c97")
    with (ROOT / "countries/cb_meetings.csv").open(encoding="utf8") as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            cc = COUNTRY[row["country"]]
            if row["event_type"] == "policy decision" and row["decision_date"] > "2026-11-30":
                monitor(cc, "meeting", "2026-11-30", LAST)
                add(cc, "meeting", "2026-11-30", row["decision_date"], "", f"cb:{line}")
    with (ROOT / "countries/calendar.csv").open(encoding="utf8") as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            cc = COUNTRY[row["country"]]
            name = RELEASES.get(row["indicator"])
            title = row["publisher_event"].lower()
            if any(x in title for x in ("second estimate", "third estimate", "second preliminary",
                                       "revision", "quarterly national accounts")):
                continue
            if "personal income and outlays" in title:
                name = "PCE"
            elif "employment situation" in title:
                name = "payrolls"
            elif "hicp" in title:
                name = "HICP"
            elif "job openings and labor turnover" in title:
                name = "JOLTS"
            if name and row["release_date"] > "2026-12-04":
                monitor(cc, "data", "2026-12-04", LAST)
                add(cc, "data", "2026-12-04", row["release_date"], name, f"countries:{line}")


def _combine(windows):
    """Coalesce adjacent observable days without filling gaps."""
    result = []
    for (cc, kind), spans in sorted(windows.items()):
        previous = None
        for start, end in sorted(spans):
            if previous and start <= (date.fromisoformat(previous[-1]) + timedelta(days=1)).isoformat():
                previous[-1] = max(previous[-1], end)
            else:
                previous = [cc, kind, start, end]
                result.append(previous)
    return result


def _resolve(records):
    """Honor a prospective revision from the next day's open only.

    A vendor can re-date an upcoming event, especially around a shutdown.
    Do not consult the later release print to decide which date was right.
    """
    seen = defaultdict(dict)
    result = []
    for cc, kind, known, when, label, source, retired, _ in sorted(records, key=lambda a: (a[2], a[7], a[5])):
        active = seen[cc, kind, label]
        if when in active:
            continue
        if "speech" not in label:
            # Treat nearby duplicate listings as calendar revisions. Use
            # less than half a February for monthly/quarterly data to
            # capture longer changes (US shutdown). Never rewrite dates
            # preceding the revision or replace an issuer timetable.
            span = 13 if kind == "data" else 7
            nearby = {prev: row for prev, row in active.items() if prev > known
                      and abs((date.fromisoformat(when) - date.fromisoformat(prev)).days) <= span}
            if source.startswith("pin:") and any(not row[5].startswith("pin:") for row in nearby.values()):
                continue
            for prev, row in nearby.items():
                if row[5].startswith("pin:"):
                    row[6] = known
                    del active[prev]
        active[when] = [cc, kind, known, when, label, source, retired]
        result.append(active[when])
    return sorted(row for row in result if row[6] != row[2])


def build(c03code, cache, canada, out):
    records = []
    windows = defaultdict(set)

    def add(cc, kind, known, when, name, source, retired="", stamped=""):
        if when > HORIZON or known > LAST:
            return
        if known >= when or cc not in BANK or kind not in {"data", "meeting"}:
            raise ValueError((cc, kind, known, when, source))
        if kind == "meeting":
            label = "LPR" if name == "LPR" else BANK[cc] + (" speech" if name else "")
        else:
            label = f"{cc} {name}"
        records.append((cc, kind, known, when, label, source, retired, stamped))

    def monitor(cc, kind, start, end):
        if start <= LAST:
            windows[cc, kind].add((start, min(end, LAST)))

    official(add, monitor, canada)
    india(add, monitor)
    rbi(add, monitor)
    boj(add, monitor)
    boe(add, monitor)
    payrolls(add, monitor)
    dash(add, monitor)
    c03(add, monitor, c03code, cache)
    data = {"monitored": _combine(windows), "dates": _resolve(records)}
    # One record per line keeps a clock or source change visible in review.
    lines = []
    for key, rows in data.items():
        lines.append(f'"{key}":[\n' + ",\n".join(json.dumps(row, separators=(",", ":")) for row in rows) + "]")
    out.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf8")
    print(len(data["dates"]), "announcements,", len(data["monitored"]), "coverage spans")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("c03code", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("canada", type=Path)
    parser.add_argument("--out", type=Path, default=PIN)
    build(**vars(parser.parse_args()))
