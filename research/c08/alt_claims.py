"""Check the UI release 180 calendar against ALFRED vintages.

Run from the repo root. Exa web_fetch_exa can supply the public text export of any
URL in --requests if the direct St Louis gateway is unavailable. Save each CSV
without the reader's title/URL in .cache/alt/vintages as <request key>.csv.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent / ".cache" / "alt"
V = BASE / "vintages"
CAL_URL = "https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=180"
CAL = BASE / "ALFRED180.txt"
URL = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
END = dt.date(2026, 12, 16)


def calendar(cal=CAL):
    text = cal.read_text()
    assert "Release Dates" in text
    dates = [dt.date.fromisoformat(v) for v in re.findall(r"(?m)^\d{4}-\d{2}-\d{2}$", text)]
    assert dates and dates == sorted(set(dates))
    return [d for d in dates if d <= END]


def request_url(dates, codes=("ICSA", "CCSA"), cal=CAL):
    # Three observations per weekly vintage capture both claims and subsequent revisions.
    # The first date after a reporting hiatus also reads back over the whole gap.
    all_dates = calendar(cal)
    ids, vintages, starts = [], [], []
    for d in dates:
        i = all_dates.index(d)
        start = (min(d, all_dates[i-1]) if i else d) - dt.timedelta(days=19)
        for code in codes:
            ids.append(code)
            vintages.append(d.isoformat())
            starts.append(start.isoformat())
    return f"{URL}?id={','.join(ids)}&vintage_date={','.join(vintages)}&cosd={','.join(starts)}"


def request_plan(size=6):
    dates = calendar()
    return {dates[i].isoformat(): request_url(dates[i:i+size]) for i in range(0, len(dates), size)}


def parse_csv(content, url):
    keys = dict(kv.split("=", 1) for kv in url.split("?")[1].split("&"))
    requested = set(zip(keys["id"].split(","), keys["vintage_date"].split(",")))
    rows = csv.reader(io.StringIO(content.strip()))
    cols = next(rows)
    assert cols[0] == "observation_date"
    names = [(s.split("_")[0], dt.datetime.strptime(s.split("_")[1], "%Y%m%d").date())
             for s in cols[1:]]
    assert all((code, stamp.isoformat()) in requested for code, stamp in names)
    records = []
    for row in rows:
        if not row:
            continue
        assert len(row) == len(cols)
        day = dt.date.fromisoformat(row[0])
        assert day.weekday() == 5
        for v, (code, stamp) in zip(row[1:], names):
            if v in ("", "."):
                continue
            x = float(v)
            assert stamp > day
            if code != "WEI":
                assert x > 0 and x.is_integer()
            records.append((code, day, stamp, x if code == "WEI" else int(x)))
    return records


def wei_plan(size=10):
    cal = BASE / "ALFRED465.txt"
    dates = calendar(cal)
    return {dates[i].isoformat(): request_url(dates[i:i+size], ("WEI",), cal=cal)
            for i in range(0, len(dates), size)}


def wei_records():
    rows = []
    for p in sorted((BASE / "wei_vintages").glob("*.csv")):
        rows.extend(parse_csv(p.read_text(), Path(str(p)+".url").read_text()))
    v = pd.DataFrame(rows, columns=["series","date","available","value"])
    assert len(v) and not v.duplicated(["date","available"]).any()
    # A revision to an earlier week is not a new print.
    live = v[(pd.to_datetime(v.available) - pd.to_datetime(v.date)).dt.days <= 7]
    return live.sort_values(["date","available"]).drop_duplicates("date")


def labor_documents():
    """Original weekly DOL text. Check release date and both reference weeks."""
    docs = []
    miss = []
    for p in sorted(BASE.glob("dol??????.txt")):
        pub = dt.datetime.strptime(p.stem[3:], "%m%d%y").date()
        url = Path(str(p) + ".url").read_text()
        assert url.startswith(f"https://oui.doleta.gov/press/{pub:%Y/%m%d%y}.")
        sat = pub - dt.timedelta(days=(pub.weekday() - 5) % 7)
        raw = " ".join(p.read_text().replace("*", "").replace("|", " ").split())
        if not re.search(pub.strftime("%B %-d, %Y"), raw, re.I):
            miss.append(("release", p.name, ""))
            continue
        for series, day, pattern in [
            ("ICSA", sat, r"week ending ([A-Za-z.]+) *(\d{1,2}), the advance figure for seasonally adjusted initial claims was ([\d,]+)"),
            ("CCSA", sat-dt.timedelta(days=7), r"advance number for seasonally adjusted insured unemployment during the week ending ([A-Za-z.]+) *(\d{1,2}) was ([\d,]+)")]:
            m = re.search(pattern, raw, re.I)
            if not m or day.strftime("%b").lower() != m[1][:3].lower() or day.day != int(m[2]):
                miss.append((series, p.name, m.group(0) if m else ""))
            else:
                amount = int(m[3].replace(",", ""))
                assert amount > 0 and amount % 1000 == 0
                docs.append((series, day, pub, amount))
    pd.DataFrame(miss, columns=["key","name","reason"]).to_csv(BASE / "dol_missing.csv",index=False)
    return pd.DataFrame(docs, columns=["series", "date", "available", "value"])


def build():
    records = []
    for p in sorted(V.glob("*.csv")):
        records.extend(parse_csv(p.read_text(), Path(str(p)+".url").read_text()))
    frame = pd.DataFrame(records, columns=["series", "date", "available", "value"])
    assert not frame.empty
    assert frame.groupby(["series", "date", "available"]).value.nunique().max() == 1
    frame = frame.drop_duplicates().sort_values(["series", "date", "available"])
    frame.to_csv(BASE / "weekly_audit.csv", index=False)
    # Only the release week of the new reference Saturday qualifies as first-print.
    # Skip a catch-up T+several-weeks batch. A later revision can never fill a missed release.
    possible = []
    for pub in calendar():
        sat = pub - dt.timedelta(days=(pub.weekday() - 5) % 7)
        possible.extend([("ICSA", sat, pub), ("CCSA", sat - dt.timedelta(days=7), pub)])
    key = ["series", "date", "available"]
    candidates = pd.DataFrame(possible, columns=key)
    valid = candidates.merge(frame, on=key, how="left")
    first = valid.dropna().sort_values(key).drop_duplicates(["series", "date"])
    first = first.astype({"value": int})
    dol = labor_documents()
    both = dol.merge(first, on=key, suffixes=("_dol", "_alfred"))
    print("DOL vs ALFRED overlap", len(both), "disagreements", (both.value_dol != both.value_alfred).sum())
    first = pd.concat([dol, first], ignore_index=True).sort_values(key, kind="stable")
    first = first.drop_duplicates(["series", "date"])
    first.to_csv(BASE / "weekly_vintage.csv", index=False)
    valid[~valid.set_index(["series", "date"]).index.isin(
        first.set_index(["series", "date"]).index
    )].to_csv(BASE / "weekly_missing.csv", index=False)
    print(first.groupby("series").date.agg(["min", "max", "size"]))
    print("Consecutive-vintage revisions", frame.groupby(["series", "date"]).value.nunique().gt(1).groupby(level=0).sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", action="store_true")
    parser.add_argument("--size", type=int, default=6)
    args = parser.parse_args()
    if args.requests:
        V.mkdir(parents=True, exist_ok=True)
        print(json.dumps(request_plan(size=args.size)))
    else:
        build()
