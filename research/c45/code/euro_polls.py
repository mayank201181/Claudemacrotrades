"""Replay dated EA flash consensus snapshots from Trading Economics archives.

The workbook writer labels UTC−05:00 as EST and UTC+05:30 as IST throughout.
Require the exact event clock as well as reference month. Do not infer a
poll from the separate Trading Economics forecast column.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
INPUTS = ROOT / "inputs"
TABLES = ROOT / "tables"
PINS = pd.read_csv(INPUTS / "euro_poll_sources.csv")
OFFSETS = {"EST": -300, "IST": 330}


def read_file(record, fetch):
    path = CACHE / record.file
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(f"{path} missing, use --fetch")
        urls = [
            record.url,
            record.url.replace("raw.githubusercontent.com/", "api.github.com/repos/").replace(
                f"/{record.commit}/", "/contents/") + f"?ref={record.commit}",
        ]
        for url in urls:
            headers = ({"Accept": "application/vnd.github.raw+json"}
                       if "api.github.com" in url else {})
            try:
                reply = requests.get(url, headers=headers, timeout=90)
                reply.raise_for_status()
            except requests.RequestException:
                continue
            if hashlib.sha256(reply.content).hexdigest() == record.sha256:
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(reply.content)
                break
    if hashlib.sha256(path.read_bytes()).hexdigest() != record.sha256:
        raise ValueError(f"Changed workbook {path}")
    return path


def fields(fragment):
    row = ET.fromstring(b"<row " + fragment.split(b"</row>", 1)[0] + b"</row>")
    return {c.get("r")[0]: "".join(c.itertext()).strip() for c in row}


def workbook(path, record):
    with ZipFile(path) as z:
        modified = pd.Timestamp(ET.fromstring(z.read("docProps/core.xml")).findtext("{*}modified"))
        assert "xl/sharedStrings.xml" not in z.namelist()
        rows = z.read("xl/worksheets/sheet1.xml").split(b"<row ")[1:]
    assert list(fields(rows[0]).values())[:7] == [
        "DATE", "COUNTRY", "EVENTS", "ACTUAL", "PREVIOUS", "CONSENSUS", "FORECAST"]
    suffix = pd.Period(record.period).strftime("%b").upper()
    labels = {"Inflation Rate YoY Flash"+suffix: "ea", "Core Inflation Rate YoY Flash"+suffix: "ec"}
    hits = {"ea": [], "ec": []}
    date = None
    for row in rows[1:]:
        if b"day " in row[:100]:
            head = fields(row).get("A", "")
            if re.fullmatch(r"[A-Z][a-z]+day [A-Z][a-z]+ \d{1,2} 20\d\d", head):
                date = head
        if b">EA<" not in row or b"Inflation Rate YoY Flash" not in row:
            continue
        r = fields(row)
        key = labels.get(r.get("C"))
        if not key or r.get("B") != "EA":
            continue
        assert date
        local = datetime.strptime(date+" "+r["A"], "%A %B %d %Y %I:%M %p")
        assert local.strftime("%A") == date.split()[0]
        inferred = pd.Timestamp(local, tz="UTC") - pd.Timedelta(minutes=OFFSETS[record.timezone])
        hits[key].append((inferred, r.get("D", ""), r.get("F", "")))
    return modified, hits


def recent(path, labels):
    data = json.loads(path.read_text())
    assert data["timezone"] == "UTC"
    assert data["source"] == "https://tradingeconomics.com/calendar"
    hits = {k: [] for k in labels.values()}
    # The other sheets repeat dated subsets of Recent.
    for event in data["sheets"]["Recent"]:
        key = labels.get((event["CountryCode"], event["Event"]))
        if not key:
            continue
        assert event["Timezone"] == "UTC"
        local = datetime.strptime(event["Date"]+" "+event["Time"], "%Y-%m-%d %I:%M %p")
        hits[key].append((pd.Timestamp(local, tz="UTC"), event["Actual"], event["Consensus"]))
    return pd.Timestamp(data["generatedAt"]), hits


def sheet(record, fetch, clocks):
    path = read_file(record, fetch)
    issued = pd.Timestamp(record.committed_utc)
    if path.suffix == ".json":
        labels = {("EA", "Inflation Rate YoY Flash"): "ea", ("EA", "Core Inflation Rate YoY Flash"): "ec"}
        if record.anchor == "calendar only":
            labels = {("ES", "Inflation Rate YoY Prel"): "es", ("KR", "Inflation Rate YoY"): "kr"}
        modified, hits = recent(path, labels)
    else:
        modified, hits = workbook(path, record)
    observed = max(issued, modified)
    for key, group in hits.items():
        stamp = clocks[key, record.period]
        matched = [q for q in group if q[0] == stamp]
        available = [q[2] for q in matched if not q[1] and re.fullmatch(r"-?\d+(?:\.\d+)?%", q[2])]
        result = None
        if observed >= stamp:
            reason = "late capture"
        elif not group:
            reason = "no matching label"
        elif not matched:
            reason = "calendar clock mismatch"
        elif any(q[1] for q in matched):
            reason = "actual present"
        elif not available:
            reason = "no displayed consensus"
        elif len(set(available)) != 1:
            reason = "ambiguous consensus"
        else:
            result = float(available[0].rstrip("%"))
            reason = "matched"
        yield dict(release=key, period=record.period, time_utc=stamp, observed_utc=observed,
                   modified_utc=modified, committed_utc=issued, file=record.file,
                   timezone=record.timezone, label_rows=len(group), exact_rows=len(matched),
                   consensus=result, reason=reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    releases = pd.read_csv(INPUTS / "events.csv", usecols=["release", "period", "time_utc"])
    releases["time_utc"] = pd.to_datetime(releases.time_utc, utc=True)
    clocks = releases.set_index(["release", "period"]).time_utc.to_dict()
    assert not PINS.duplicated(["period", "commit", "timezone"]).any()
    with ThreadPoolExecutor(3) as pool:
        scanned = pool.map(lambda row: list(sheet(row, args.fetch, clocks)), PINS.itertuples())
        audit = pd.DataFrame([r for rows in scanned for r in rows])
    keys = ["release", "period", "observed_utc"]
    order = keys + ["timezone"]
    audit.sort_values(order, inplace=True)
    used = audit.reason.eq("matched")
    disagreement = audit.groupby(keys).consensus.transform("nunique").gt(1)
    audit.loc[disagreement & used, "reason"] = "clock copies disagree"
    paired = audit[audit.reason.eq("matched")].duplicated(keys)
    audit.loc[paired[paired].index, "reason"] = "same poll in companion copy"
    accepted = audit[audit.reason.eq("matched") & audit.release.isin(["ea", "ec"])].copy()
    accepted["provider"] = "TradingEconomics"
    accepted["actual"] = None
    assert (accepted.time_utc > accepted.observed_utc).all()
    assert accepted.consensus.notna().all() and not accepted.duplicated(keys).any()
    order = ["time_utc", "observed_utc", "release"]
    options = dict(date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.8g", index=False)
    audit.sort_values(order + ["timezone"]).to_csv(TABLES / "euro_poll_audit.csv", **options)
    cols = ["release", "provider", "time_utc", "observed_utc", "actual", "consensus", "file"]
    accepted.sort_values(order)[cols].to_csv(INPUTS / "euro_poll_vintages.csv", **options)
    print(accepted.groupby(["period", "release"]).consensus.agg(["size", "min", "max"]))
    print(audit.reason.value_counts())


if __name__ == "__main__":
    main()
