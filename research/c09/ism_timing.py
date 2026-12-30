"""Cross-check inherited manufacturing survey inputs without changing any clock.

The Gretl export is an older St Louis Fed snapshot, not an archive of first
prints. Cross-check it separately from the two dated calendar mirrors. No
missing month, revision, price or market outcome is inserted in any test.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal
import gzip
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from curve_vintages import serial, sign
from protocol import HERE, WORK, digest
from survey_vintages import index, start
from turn_attribution import rows

CODES = {
    "L1": ("PMI_USA", "napm", "ISM Manufacturing PMI"),
    "864": ("EMPLOYMENT_HISTORY_USA", "napmei", "ISM Manufacturing Employment"),
    "1445": ("ISM_PRICES_USA", "napmpri", "ISM Manufacturing Prices"),
    "1554": ("ORDERS_HISTORY_USA", "napmnoi", "ISM Manufacturing New Orders Index"),
}
ARCHIVE = "https://raw.githubusercontent.com/progtologist/gretl/153aa306f05d78698511b8dc03468d16f45bad58/share/gretl/bcih/"
PINS = {"fedstl.idx": "9a63432ed75f943c6ab565c4f49a2c37c412e89d7ef9cf10ad2d8f883e8c531c",
        "fedstl.dat": "3f62fe6c4936bbfb5a6f67e2e44d40412bf08320ffba3967759a4b53e8eacd6a"}


def snapshot(root, names=None):
    """Use the index lengths for all 2,111 series. Read only requested ISM columns."""
    if names is None:
        names = {x[1] for x in CODES.values()}
    for filename, expected in PINS.items():
        assert digest(root/filename) == expected
    info = (root/"fedstl.idx").read_text().splitlines()[1:]
    values = (root/"fedstl.dat").read_text().splitlines()
    assert len(info) == 4222 and len(values) == 735411
    found = {}
    offset = 0
    for desc, period in zip(info[::2], info[1::2], strict=True):
        name, n = desc.split()[0], int(period.split()[-1])
        if name in names:
            assert "ISM Manufacturing" in desc and period.split()[:4] == ["M", "1948.01", "-", "2014.01"]
            assert n == 793 and name not in found
            x = [Decimal(k) for k in values[offset:offset+n]]
            assert all(0 <= k <= 100 for k in x)
            found[name] = {1948*12+i: k for i, k in enumerate(x)}
        offset += n
    assert offset == len(values) and set(found) == set(names)
    return found


def current(work):
    hashes = json.loads((HERE/"grid.json").read_text())["input_hashes"]
    data = defaultdict(dict)
    for file in ("usmacro.csv", "usmacro_extra.csv"):
        src = work/"inputs"/file
        assert digest(src) == hashes[file]
        with src.open() as f:
            for r in csv.DictReader(f):
                key = r["series"]
                if key not in {c[0] for c in CODES.values()}:
                    continue
                t = index(date.fromisoformat(r["date"]))
                assert t not in data[key]
                data[key][t] = (date.fromisoformat(r["available"]), Decimal(r["value"]), int(r["eligible"]))
    return data


def calendars(work):
    """Put both mirrors on the New York date, keeping dummy times separate."""
    src = work/"usmacro"
    receipts = {r["file"]: r for r in rows("realtime_sources.csv")}
    def verified(name):
        path = src/name
        assert digest(path) == receipts[name]["sha256"]
        return path.open(encoding="utf-8-sig", newline="")

    ff, inv = defaultdict(dict), defaultdict(dict)
    zone = ZoneInfo("America/New_York")
    labels = {c[-1]: k for k, c in CODES.items()}
    with verified("gb_events.csv") as handle:
        for r in csv.reader(handle):
            if len(r) < 5 or r[1] != "USD" or r[3] not in labels or not r[4]:
                continue
            d = datetime.fromisoformat(r[0]).astimezone(zone).date()
            key, t = labels[r[3]], index(d)-1
            assert t not in ff[key]
            ff[key][t] = d, Decimal(r[4])
    for year in range(2007, 2027):
        with verified(f"calendar-{year}.csv") as handle:
            for r in csv.DictReader(handle):
                title = re.fullmatch(r"(.*?)(?:\s+\(([A-Z][a-z]{2})\))?", r["Event"].strip())
                if r["Cur."] != "USD" or not r["Actual"] or title[1] not in labels:
                    continue
                key = labels[title[1]]
                local = datetime.fromisoformat(r["Date"]+"T"+r["Time"]).replace(
                    tzinfo=ZoneInfo("Asia/Singapore")).astimezone(zone)
                t = index(local)-1
                if local.hour < 9:
                    if key in ("L1", "1445"):
                        continue
                    assert local.day == 1 and r["Time"] == "17:00" and title[2]
                assert t not in inv[key] and (not title[2] or start(t).strftime("%b") == title[2])
                d = local.date() if local.hour >= 9 else None
                inv[key][t] = d, Decimal(r["Actual"])
    assert len(ff["L1"]) == len(ff["1445"]) == 240
    for k, n in (("L1", 171), ("1445", 170)):
        assert len(inv[k]) == n and all(ff[k][t] == row for t, row in inv[k].items())
    with verified("pmi-subindices-wayback.json") as f:
        direct = {index(date.fromisoformat(r["date"])): r for r in json.load(f)["observations"]}
    assert len(direct) == 83
    return ff, inv, direct


def tapes(work):
    anchor = work/"research"/"c08"/"lead_calendar.csv.gz"
    assert digest(anchor) == json.loads((HERE/"manifest.json").read_text())["c08_sha256"][anchor.name]
    with gzip.open(anchor, "rt") as f:
        for r in csv.DictReader(f):
            if r["series"] == "PMI_USA":
                yield "L1", r
    assert digest(HERE/"discovery_clocks.csv.gz") == json.loads(
        (HERE/"grid_receipt.json").read_text())["sha256"]["discovery_clocks.csv.gz"]
    for r in rows("discovery_clocks.csv.gz"):
        if r["signal"] in CODES:
            yield r["signal"], r


def compare(path, alternative, side):
    known = sum(v is not None for v in alternative)
    if known < 7:
        return known, "", ""
    return known, sum(x == y for x, y in zip(path, alternative, strict=True)), int(sign(alternative, 1) == side)


def check(work, historical):
    evidence = snapshot(historical)
    series = current(work)
    ff, inv, direct = calendars(work)
    anchors = {r["release"] for r in rows("episodes.csv") if r["lead"] == "L1" and r["release"]}
    first = {r["first_release"] for r in rows("alarm_dates.csv") if r["lead"] == "L1"}
    uses = defaultdict(list)
    for r in rows("turn_attribution.csv"):
        for i in "12":
            name, pub = r["signal_"+i], r["turn_"+i]
            if name in CODES and pub:
                uses[name, pub].append((r["id"], r["sample"]))
    for key, r in tapes(work):
        name, snapshot_name, _ = CODES[key]
        t = index(date.fromisoformat(r["month"]))
        d = date.fromisoformat(r["available"])
        span = range(t-6, t+1)
        active = series[name]
        points = [active[j][1] for j in span]
        assert max(active[j][0] for j in span) == d
        side = int(r["direction"])
        assert sign(points, 1) == side, (key, t)
        old = [evidence[snapshot_name].get(j) for j in span]
        extent, same, agrees = compare(points, old, side)
        cal = ff[key] if key in ("L1", "1445") else inv[key]
        portion = [cal.get(j, (None, None)) for j in span]
        n, matched, ok = compare(points, [x for _, x in portion], side)
        stamps = [day for day, _ in portion if day]
        calendar = max(stamps) if len(stamps) == 7 else None
        if calendar:
            assert calendar <= d
        archived = None
        if key in ("864", "1554"):
            field = "employment" if key == "864" else "newOrders"
            archived = sum(j in direct for j in span)
            assert all(Decimal(str(direct[j][field])) == active[j][1] for j in span if j in direct)
        elif key == "L1":
            archived = sum(active[j][2] for j in span)
        records = uses[key, d.isoformat()]
        yield dict(signal=key, series=name, reference=start(t), scheduled=d, direction=side,
                   l1_hit=int(key == "L1" and str(d) in anchors), l1_first=int(key == "L1" and str(d) in first),
                   onset_uses="|".join(q for q, s in records if s == "discovery"),
                   cut_uses="|".join(q for q, s in records if s == "snapshot"),
                   archived_months=archived, snapshot_months=extent, snapshot_equal=same, snapshot_agreement=agrees,
                   calendar_months=n, calendar_dated=len(stamps), calendar_equal=matched, calendar_agreement=ok,
                   calendar_publication=calendar, extra_days=(d-calendar).days if calendar else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--historical", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    records = list(check(args.work, args.historical))
    for k in CODES:
        print(k, Counter((r["snapshot_agreement"], r["calendar_agreement"]) for r in records if r["signal"] == k))
    for name, table in (("ism_timing.csv", records), ("ism_inputs.csv", [
            dict(file=k, url=ARCHIVE+k, sha256=v) for k, v in PINS.items()])):
        path = HERE/name
        body = serial(table)
        if args.check:
            assert path.read_bytes() == body
        else:
            path.write_bytes(body)


if __name__ == "__main__":
    main()
