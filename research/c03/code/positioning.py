"""Dated context only. No positioning signal, screening or entry filter."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile
import requests

from c03io import GITHUB, digest, read, require, write, pull_pin, now

# Snapshot compiled by cftc_live/build.py. Check each current futures-only
# position and percentile directly against the Commission's annual archives.
REF = "d5822896965eaa81a8d2dbdbeacfc741ed1df1d5"
BRANCH = dict(file="cftc.json", url=GITHUB+f"mayank201181/Claudemacrotrades/{REF}/cftc.json",
              sha256="f0372c7f33edbe02030231061943003407f38d8b05af8d7868ab9172d2897bfc")
PRICE_PIN = dict(file="policy_rates.csv",
                 url=GITHUB + "Jozzanova/Market_summary/c554f202b11ec8970c7833ec6d1ae30f90c1a0a6/data/policy_rates.csv",
                 sha256="72032c505b886c757400e373014ddb83922f4832cd0d217890fdeec209b31d46")
KEYS = ("EUR", "JPY", "GBP", "AUD", "NZD", "CAD", "CHF", "DXY", "UST2", "SOFR3")
ASOF = "2026-12-08"


def percentile(xs):
    return round(100 * (sum(n < xs[-1] for n in xs) + (xs.count(xs[-1]) - 1)/2)/(len(xs)-1), 1)


def create(cache, out, offline):
    root = cache / "official"
    ctx = json.loads(pull_pin(BRANCH, root, offline).read_bytes())
    require(ctx["meta"]["report_date"] == ASOF, "TFF vintage mismatch")
    rows = {r["code"]: r for r in ctx["rows"] if r["key"] in KEYS}
    history = {code: {} for code in rows}
    sources = []
    for y in range(2023, 2027):
        path = root / f"tff{y}.zip"
        url = f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{y}.zip"
        if not path.exists() and not offline:
            resp = requests.get(url, timeout=40, allow_redirects=False)
            require(resp.status_code == 200 and resp.content.startswith(b"PK"), "CFTC annual file unavailable")
            path.write_bytes(resp.content)
        sources.append(dict(file=path.name, url=url, sha256=digest(path)))
        with ZipFile(path) as archive:
            with archive.open(archive.namelist()[0]) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="latin-1")):
                    code = r["CFTC_Contract_Market_Code"].strip()
                    day = r["Report_Date_as_YYYY-MM-DD"]
                    if day <= ASOF and code in rows:
                        require(day not in history[code], "Duplicate CFTC market week")
                        history[code][day] = r
    findings = []
    for code, d in rows.items():
        dates = sorted(history[code])[-156:]
        require(len(dates) == 156 and dates[-1] == ASOF, "Missing CFTC history")
        for name, tag in (("Lev_Money", "lev"), ("Asset_Mgr", "am")):
            positions = [history[code][day] for day in dates]
            net = [int(r[name + "_Positions_Long_All"]) - int(r[name + "_Positions_Short_All"])
                   for r in positions]
            g = d["g"][tag]
            pct = percentile(net)
            require((net[-1], net[-1]-net[-2], pct) == (g["net"], g["chg"], g["p3y"]),
                    f"CFTC mismatch {code} {tag}")
            findings.append(dict(market=d["key"], group=tag, contract=code, report_date=ASOF,
                                 reported_release_utc=ctx["meta"]["expected_release_utc"],
                                 archive_generated_utc=ctx["meta"]["generated"], net_contracts=net[-1],
                                 weekly_change=net[-1]-net[-2], percentile_156w=pct,
                                 open_interest=int(positions[-1]["Open_Interest_All"]), note=d["note"]))
    require(len(findings) == len(KEYS)*2, "Partial futures coverage")
    pricing = read(pull_pin(PRICE_PIN, root, offline))
    by_name = {r["bank"]: r for r in pricing}
    require(by_name["Bank of England"]["pricing_date"] == "2026-12-10" and
            "near 90" in by_name["Bank of England"]["pricing_note_en"] and
            by_name["ECB (deposit facility)"]["pricing_date"] == "2026-12-11" and
            "fully priced" in by_name["ECB (deposit facility)"]["pricing_note_en"], "Dated pricing archive")
    write(out / "positioning.csv", findings)
    write(root / "context_sources.csv", [BRANCH, PRICE_PIN] + sources)
    print(len(findings), "CFTC series rechecked")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    create(a.cache, a.out, a.offline)
