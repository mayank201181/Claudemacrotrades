"""Verify scheduled dates without using returns. The tab uses no external calendar file."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import datetime as dt
import hashlib
import io
from pathlib import Path
import re
import subprocess
import tarfile

import requests

from .calendars import jp_estimate, DAY
from .verify_inputs import HERE, WORK, INPUTS

C24 = "9565b1ed99593c02856414964d0bfcf63778697b"
STATIC = "https://codeload.github.com/guangwang1983/static_data/tar.gz/40bf7ff8e5ea0da774de10fd163d426c635c3fd7"
CALENDAR = "us_surveys/nonus_calendar_tradingview_20261226.csv"


def extract_msci(row, cache):
    # C24 schedule_primary.msci's implementation-close extraction.
    path = cache / row["source"]
    if not path.exists():
        r = requests.get(row["url"], timeout=40)
        r.raise_for_status()
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"changed {path.name}")
    pattern = r"Geneva, (\w+ \d+, 20\d\d).{10,270}close of (?:business on )?(\w+ \d+, 20\d\d)"
    [(ann, close)] = re.findall(pattern, " ".join(path.read_text().split()))
    a, d = (dt.datetime.strptime(x, "%B %d, %Y").date() for x in (ann, close))
    if d.strftime("%Y-%m") != path.name[8:15] or not 7 <= (d-a).days <= 31:
        raise ValueError("unexpected effective date")
    return d, a, "MSCI Global Standard review", row["url"], row["sha256"]


def from_git(commit, path):
    return subprocess.check_output(["git", "show", commit+":"+path]).decode("utf-8-sig")


def msci(cache, out):
    sources = csv.DictReader(io.StringIO(from_git(C24, "research/c24/schedule_sources.csv")))
    with ThreadPoolExecutor(4) as pool:
        rows = sorted(pool.map(lambda r: extract_msci(r, cache),
                               [s for s in sources if s["source"].startswith("earlier_20")]))
    if len(set(x[0] for x in rows)) != 19 * 4:
        raise ValueError("incomplete MSCI schedule")
    with (out / "msci_dates.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["effective_close", "announcement", "source", "url", "sha256"])
        w.writerows(rows)


def mof(cache, out):
    # Calendar records contain dates, no returns. In particular no matching on reported amounts.
    target = cache / "japan_calendar.tsv"
    if not target.exists():
        with requests.get(STATIC, stream=True, timeout=180) as response, target.open("w") as output:
            response.raise_for_status()
            with tarfile.open(fileobj=response.raw, mode="r|gz") as archive:
                for entry in archive:
                    if "/ko_ecocalendar/" not in entry.name or not entry.name.endswith(".csv"):
                        continue
                    buf = archive.extractfile(entry).read()
                    for line in buf.decode(errors="ignore").splitlines():
                        if "foreignbondinvestment" in line.lower() or "foreign bond investment" in line.lower():
                            print(entry.name.split("/")[-1], hashlib.sha256(buf).hexdigest(),
                                  line, sep="\t", file=output)
    events = []
    for line in target.read_text().splitlines():
        name, digest, fields = line.split("\t")
        d, clock = fields.split(";")[1:3]
        if clock != "23:50":
            raise ValueError("calendar clock changed")
        events.append((dt.datetime.strptime(d, "%Y%m%d").date() + DAY, name, digest))
    raw = from_git(INPUTS, CALENDAR)
    for row in csv.DictReader(io.StringIO(raw)):
        if row["country"] == "JP" and row["title"] == "Foreign Bond Investment" and row["date"] < "2026-12-25":
            stamp = dt.datetime.fromisoformat(row["date"]).astimezone(dt.timezone(dt.timedelta(hours=9)))
            events.append((stamp.date(), "TradingView " + row["id"], hashlib.sha256(raw.encode()).hexdigest()))
    with (out / "mof_calendar_checks.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["release_jst", "implied_last_saturday", "calendar_model", "day_error", "file", "sha256"])
        for label, src, digest in sorted(events):
            week = label - ((label.weekday()-5) % 7)*DAY
            est = jp_estimate(week)
            w.writerow([label, week, est, (est-label).days, src, digest])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    path = a.work / "calendars"
    path.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    msci(path, a.out)
    mof(path, a.out)
