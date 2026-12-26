"""Inspect public CFTC file timestamps to resolve publication-day exceptions.

Use only the first-party historical short-format COMEX weekly file's HTTP
Last-Modified header. It is a cross-check on release timing, not a signed
publication ledger. Dates before the 2018 site migration are overwritten.
A regular COT file is usually staged minutes before 15:30 NY. Do not use
that early timestamp to treat data as public before the scheduled time.
"""
import csv
import datetime as dt
from email.utils import parsedate_to_datetime
from pathlib import Path
import time
from zoneinfo import ZoneInfo

import requests

NY = ZoneInfo("America/New_York")
BASE = "https://www.cftc.gov/sites/default/files/files/dea/cotarchives/"
RECEIPT = Path(__file__).resolve().parents[1] / "cftc_clock.csv"


def url(day):
    d = dt.date.fromisoformat(day)
    return f"{BASE}{d.year}/futures/deacmxsf{d:%m%d%y}.htm"


def clock_entry(day, value):
    """Only a plausible update near release time can corroborate publication."""
    if not value:
        return None
    local = dt.datetime.fromisoformat(value).astimezone(NY)
    lag = (local.date() - dt.date.fromisoformat(day)).days
    backlog = any(a <= day <= b for a, b in [
        ("2018-12-24", "2019-03-05"), ("2023-01-31", "2023-03-14"),
        ("2025-09-30", "2025-12-23")])
    if (local.weekday() >= 5 or not 2 <= lag <= (90 if backlog else 7) or
            not dt.time(14, 30) <= local.time() <= dt.time(16, 30)):
        return None
    return max(local, local.replace(hour=15, minute=30, second=0))


def read_clock():
    """Use committed evidence for repeatability across server changes."""
    if not RECEIPT.exists():
        return {}
    with RECEIPT.open(encoding="utf-8") as f:
        return {row["position_date"]: tick for row in csv.DictReader(f)
                if (tick := clock_entry(row["position_date"], row["last_modified_ny"]))}


def collect(days, cache):
    """Store only timestamps and status. Slow down on rate limits or errors."""
    path = cache.with_name("cftc_headers.csv")
    rows = {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            rows = {row["position_date"]: row for row in csv.DictReader(f)}
    fields = ["position_date", "last_modified_ny", "status", "fetched_utc", "url"]
    with requests.Session() as client, path.open("a", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields)
        if not rows:
            writer.writeheader()
        for day in sorted(days, reverse=True):
            if day < "2018-01-16" or day in rows:
                continue
            target = url(day)
            status, value = None, None
            for retry in range(3):
                try:
                    response = client.head(target, timeout=16, allow_redirects=False)
                    status = response.status_code
                    if status in (429, 503):
                        wait = response.headers.get("Retry-After", "30")
                        time.sleep(max(30, int(wait)) if wait.isdigit() else 60)
                        continue
                    if status == 200 and "Last-Modified" in response.headers:
                        stamp = parsedate_to_datetime(response.headers["Last-Modified"])
                        value = stamp.astimezone(NY).isoformat()
                    break
                except (requests.RequestException, ValueError):
                    time.sleep(2**retry)
            if status in (403, 429, 503):
                break
            today = dt.datetime.now(dt.timezone.utc).date().isoformat()
            rows[day] = dict(position_date=day, last_modified_ny=value, status=status,
                             fetched_utc=today, url=target)
            writer.writerow(rows[day])
            f.flush()
            time.sleep(.65)
    with RECEIPT.open("w", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows[d] for d in sorted(rows))


if __name__ == "__main__":
    from positioning import CACHE, parse, DATE
    collect(parse(CACHE.read_bytes())[DATE].unique(), CACHE)
