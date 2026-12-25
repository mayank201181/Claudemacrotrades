"""Independent point-in-time, units and C02 overlap checks. No prices or scoring."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path

from prerelease import BASE, parse, read, extract, eligible, valid_period

UTC = timezone.utc


def check(test, message):
    if not test:
        raise ValueError(message)


def boundary_tests():
    t = datetime(2025, 4, 10, 12, 30, tzinfo=UTC)
    first, created = t - timedelta(days=7), t - timedelta(days=30)
    us = timedelta(microseconds=1)
    check(eligible(t, first, first, created), "Inclusivity of seven-day limit")
    check(not eligible(t, first-us, first, created), "Too early")
    check(not eligible(t, first, t, created), "Commit at release")
    check(not eligible(t, t, t, created), "Capture at release")
    check(not eligible(t, first, first, first+us), "Repository not yet created")
    check(eligible(t, first+us, first, created), "Commit precision")
    check(not eligible(t, first+timedelta(seconds=1), first, created), "Future capture")
    check(not valid_period("GB_PAY", t, "Mar"), "Wrong pay month")
    check(valid_period("GB_PAY", t, "Feb"), "Correct pay month")
    check(not valid_period("KR_EXPORTS", t, "Mar"), "Revised Korean exports")
    check(not valid_period("AU_CPI_M", t, "Q1"), "Quarterly Australian print")
    check(parse("3.4万人", "US_NFP", "wscn") == "34.0", "Jobs conversion")
    check(parse("992亿美元", "CN_TRADE", "wscn") == "99.2", "Dollar conversion")
    check(parse("<0.5%", "JP_BOJ", "ff_json") is None, "Range instead of point")
    check(parse("6.9", "CA_EMP", "myfxbook") is None, "Unstated jobs unit")
    row = {"title": "CPI m/m", "country": "USD", "date": t.isoformat(), "forecast": "0.2%"}
    pin = dict(kind="ff_json", url="test", sha256="test", commit_utc=first.isoformat(),
               repo_created_utc=created.isoformat())
    check(len(extract(pin, json.dumps([row]).encode())) == 1, "Absent actual")
    check(extract(pin, json.dumps([dict(row, forecast="0%")]).encode())[0]["consensus"] == "0",
          "Zero forecast")
    check(not extract(pin, json.dumps([dict(row, actual="0%")]).encode()), "Printed zero")
    check(not extract(pin, json.dumps([dict(row, actual=0)]).encode()), "Numeric zero")
    check(not extract(pin, json.dumps([row, dict(row, forecast="0.1%")]).encode()), "Conflicting quotes")
    check(not extract(pin, json.dumps([dict(row, title="Core Retail Sales m/m")]).encode()),
          "Wrong concept")


def check_file(cache, path):
    rows = read(path)
    pins = {p["url"]: p for p in read(BASE / "pre_pins.csv")}
    c02 = cache / "research/c02/consensus"
    names = {r["file"]: r["url"] for r in read(c02 / "sources.csv")}
    targets = {"cpi_yoy": "GB_CPI", "services_yoy": "GB_SERVICES",
               "unemployment": "GB_UNEMP", "awe_whole_3m": "GB_PAY"}
    old = {(names[r["file"]], targets[r["target"]], r["release_utc"],
            r["snapshot_utc"], r["commit_utc"], Decimal(r["consensus"]))
           for r in read(c02 / "observations.csv") if r["target"] in targets and r["timing"] == "pre_release"}
    new = set()
    cutoff = datetime(2026, 12, 14, 23, 51, 24, tzinfo=UTC)
    for r in rows:
        source, event = r["source"], r["event"]
        pin = pins[source]
        check(all(pin[f] == r[f] for f in ["kind", "commit_utc", "repo_created_utc", "sha256"]),
              f"Source mismatch {source}")
        check(r["actual_field"] in ("absent", "blank"), f"Contaminated forecast {source}")
        created, captured, committed, public = [datetime.fromisoformat(r[key]) for key in
                                               ("repo_created_utc", "capture_utc", "commit_utc", "release_utc")]
        check(all(t.utcoffset() == timedelta(0) for t in [created, captured, committed, public]), "UTC")
        check(created <= captured and captured.replace(microsecond=0) <= committed, f"Clock order {source}")
        check(all(timedelta(0) < public - t <= timedelta(days=7) for t in (captured, committed))
              and public <= cutoff, f"Outside quote window {source}")
        value = Decimal(r["consensus"])
        check(value.is_finite(), f"Not finite {event}")
        new.add((source, event, r["release_utc"], r["capture_utc"], r["commit_utc"], value))
    check(len(old) == 228 and old <= new, f"C02 pre-release rows missing {len(old-new)}")
    counts = Counter((r["source"], r["event"], r["release_utc"]) for r in rows)
    check(max(counts.values()) == 1, "Repeated dated event within source")
    check(len({r["event"] for r in rows}) == 47, "Incomplete event inventory")
    print(f"Clock and source tests passed on {len(rows)} snapshots. All {len(old)} in-scope "
          "C02 UK pre-release records reproduced.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    a = p.parse_args()
    boundary_tests()
    check_file(a.cache, a.input)
