"""Agency evidence, separate from calendar actuals and survey choice.

Exact archived BLS and BEA schedule bytes are matched to their published-content
hashes in the archive's manifest. ONS version dates corroborate dates only.
"""
from __future__ import annotations

from datetime import datetime
from html import unescape
import json
import re
from zoneinfo import ZoneInfo

from c03io import CODE, read, iso, when, require
from design import CUTOFF, C01

NY = ZoneInfo("America/New_York")


def table(text):
    def clean(s):
        return " ".join(unescape(re.sub(r"<.*?>", " ", s, flags=re.S)).split())
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.I | re.S):
        yield [clean(v) for v in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)]


def calendars(cache):
    output = {}
    archive = cache / "official/usgb"
    limit = when(CUTOFF)

    def add(event, t, quality, source, url, ref=""):
        day = t if isinstance(t, str) else iso(t)[:10]
        stamp = "" if isinstance(t, str) else iso(t)
        if day < "2009-01-01" or day > CUTOFF[:10] or (stamp and when(stamp) > limit):
            return
        key = event, day
        if key in output:
            old = output[key]
            if stamp and old["utc"]:
                require(stamp == old["utc"], f"Disagreeing official times {event} {day}")
            if old["utc"] or not stamp:
                return
        output[key] = dict(event=event, date=day, utc=stamp, quality=quality,
                           file=source, evidence_url=url, reference=ref)

    for p in read(CODE / "agency_pins.csv"):
        name, url = p["file"], p["agency_url"]
        body = (archive / name).read_text(encoding="utf-8-sig", errors="replace")
        if name.startswith("bls-schedule"):
            for row in table(body):
                if len(row) != 3:
                    continue
                day, clock, title = row
                if title.startswith("Employment Situation for "):
                    events = ["US_NFP"]
                elif title.startswith("Consumer Price Index for "):
                    events = ["US_CPI", "US_CORE_CPI"]
                else:
                    continue
                t = datetime.strptime(day + " " + clock, "%A, %B %d, %Y %I:%M %p").replace(tzinfo=NY)
                for event in events:
                    add(event, t, "BLS_schedule", name, url, title.split(" for ")[-1])
        elif name.startswith("bea-schedule"):
            rows = list(table(body))
            year = rows[0][0].split()[-1]
            for row in rows[1:]:
                if len(row) == 4 and row[2].startswith("Personal Income and Outlays, "):
                    t = datetime.strptime(year + " " + row[0], "%Y %B %d %I:%M %p").replace(tzinfo=NY)
                    add("US_CORE_PCE", t, "BEA_schedule", name, url, row[2].split(", ")[-1])
        elif name == "census-retail-schedule.html":
            rows = list(table(body))
            require(rows[0][1] == "Release Date at 8:30 am", "Census changed its time")
            for row in rows[1:]:
                if len(row) != 2 or row[0] == "Data Month" or "announced" in row[1]:
                    break
                t = datetime.strptime(row[1], "%B %d, %Y").replace(hour=8, minute=30, tzinfo=NY)
                add("US_RETAIL", t, "Census_schedule", name, url, row[0])
        elif name.endswith("-versions.html"):
            events = ["GB_CPI", "GB_SERVICES"] if "cpi" in name else ["GB_UNEMP"]
            for row in table(body):
                if len(row) == 3 and row[1] == "Scheduled update/revision":
                    day = datetime.strptime(row[2], "%d %B %Y").date().isoformat()
                    for event in events:
                        add(event, day, "ONS_series_date", name, url)
        elif name.endswith("calendar-published.json"):
            for item in json.loads(body)["releases"]:
                r = item["description"]
                if r["cancelled"] or not r["published"]:
                    continue
                if r["title"].startswith("Consumer price inflation, UK:"):
                    events = ["GB_CPI", "GB_SERVICES"]
                elif r["title"].startswith("UK Labour Market:"):
                    events = ["GB_PAY", "GB_UNEMP"]
                else:
                    continue
                for e in events:
                    add(e, when(r["release_date"]), "ONS_schedule", name, url)
        elif name == "US_combined.ics":
            # A secondary calendar expressly identifying the BLS schedule and
            # default Eastern clock, not original agency evidence.
            for part in re.sub(r"\n[ \t]", "", body).split("BEGIN:VEVENT")[1:]:
                if "Employment Situation for " in part and url in part:
                    start = re.search(r"DTSTART:(\d{8}T\d{6}Z)", part)
                    if start:
                        add("US_NFP", when(start[1]), "BLS_linked_calendar", name, url)

    c01 = cache / "research/c01"
    for r in read(c01 / "macro_cpi_events.csv"):
        if r["release"] >= "2009-01-01":
            for e in ("US_CPI", "US_CORE_CPI"):
                add(e, when(r["available_utc"]), "ALFRED_date_C01_clock", "macro_cpi_events.csv",
                    f"https://github.com/mayank201181/Claudemacrotrades/blob/{C01}/research/c01/macro_cpi_events.csv",
                    r["reference"][:7])
    keys = dict(CA="CA_BOC", CH="CH_SNB", GB="GB_BOE", KR="KR_BOK", NO="NO_NORGES",
                NZ="NZ_RBNZ", SE="SE_RIKS", XM="EA_ECB")
    for r in read(c01 / "policy_calendar.csv"):
        if r["code"] in keys and r["quality"].startswith("official"):
            add(keys[r["code"]], r["decision_date"], "C01_official_date", "policy_calendar.csv", r["url"])
    return output


if __name__ == "__main__":
    from collections import Counter
    from pathlib import Path
    import sys
    print(Counter((a["event"], a["quality"]) for a in calendars(Path(sys.argv[1])).values()))
