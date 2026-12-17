"""Reconstruct discovery matching labels without reading any event or forward outcomes.

Only the thirteen non-US discovery countries and the OECD aggregate enter here.
Use --work for the original inputs. The published audit contains counts, no levels.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
from bisect import bisect_right
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from phase_audit import checked, month, reader, sign
from turn_attribution import CUT, DAY, HERE

FIRST = date(1900, 1, 1)
MARKET = dict(
    BRA="BOVESPA",
    CHE="SMI",
    CHL="IPSA",
    FRA="CAC",
    GBR="FTSE",
    HKG="HSI",
    IND="NIFTY",
    MEX="MXX",
    MYS="KLSE",
    NLD="AEX",
    NOR="OSEBX",
    SWE="OMX30",
    TWN="TAIEX",
)
SCOPE = set(MARKET) | {"WLD"}
UNAVAILABLE = {"PMI_FRA", "PMI_GBR", "PMI_NLD", "PMI_IND", "PMI_TWN", "IP_MYS"}


def inputs(work):
    c08 = work / "research" / "c08"
    known = json.loads((HERE / "manifest.json").read_bytes())["c08_sha256"]
    names = [
        "market_map.csv",
        "macro_map.csv",
        "macro_dates.csv.gz",
        "policy_moves.csv",
        "phase_changes.csv.gz",
    ]
    paths = {name: checked(c08 / name, known[name]) for name in names}
    grid = json.loads((HERE / "grid.json").read_bytes())
    assert MARKET == {
        r["economy"]: r["equity"] for r in reader(paths["market_map.csv"]) if r["economy"] in MARKET
    }
    receipt = json.loads((HERE / "grid_receipt.json").read_bytes())["sha256"]
    checked(HERE / "oecd_sources.csv", receipt["oecd_sources.csv"])
    assert SCOPE == set(grid["discovery"]) - {"USA"}
    assert all(sha256(("C09|" + name).encode()).digest()[0] % 2 == 0 for name in MARKET)
    for file in ("cash.csv", "oecd.csv"):
        paths[file] = checked(work / "inputs" / file, grid["input_hashes"][file])
    return paths


def editions(work):
    """Only monthly OECD releases for the named countries and aggregate."""
    out = defaultdict(dict)
    for src in reader(HERE / "oecd_sources.csv"):
        if not src["file"].startswith("revision_") or src["file"] == "revision_q":
            continue
        path = checked(work / "oecd" / "raw" / src["file"], src["sha256"])
        for r in reader(path):
            cc = "WLD" if r["REF_AREA"] == "OECD" else r["REF_AREA"]
            if cc not in SCOPE or not r["OBS_VALUE"]:
                continue
            assert r["FREQ"] == "M" and r["MEASURE"] in ("LI_AA", "PRVM")
            tag = ("CLI_" if r["MEASURE"] == "LI_AA" else "IP_") + cc
            t = date.fromisoformat(r["EDITION"] + "01")
            stamp = (t.replace(day=28) + 4 * DAY).replace(day=1)
            k = month(date.fromisoformat(r["TIME_PERIOD"] + "-01"))
            sample = out[tag, stamp]
            assert k not in sample
            sample[k] = Decimal(r["OBS_VALUE"])
    return out


def growth(values, tag, key):
    if key not in values:
        return None
    if tag.startswith("CLI_"):
        return values[key]
    if key - 12 not in values:
        return None
    assert values[key - 12] > 0
    return (values[key] / values[key - 12] - 1) * 100


def economic(paths, raw):
    """Latest reference on a shared day. A missing comparator permits fallback."""
    codes = {
        r["series"]
        for r in reader(paths["macro_map.csv"])
        if r["economy"] in SCOPE
        and r["freq"] == "M"
        and r["kind"] in ("CLI", "IP", "PMI")
        and int(r["dated_n"]) > 0
    }
    public = defaultdict(dict)
    for row in reader(paths["macro_dates.csv.gz"]):
        code = row["series"]
        if code not in codes or row["eligible"] != "1":
            continue
        ref, issue = [date.fromisoformat(row[k]) for k in ("date", "available")]
        assert month(ref) not in public[code] and ref <= issue <= CUT
        public[code][month(ref)] = issue
    assert set(public) == codes
    monthly = defaultdict(dict)
    for r in reader(paths["oecd.csv"]):
        tag = r["series"]
        if r["eligible"] != "1" or tag not in codes:
            continue
        k = month(date.fromisoformat(r["date"]))
        d = date.fromisoformat(r["available"])
        assert public[tag][k] == d and k not in monthly[tag]
        value = growth(raw[tag, d], tag, k)
        assert value is not None and abs(value - Decimal(r["value"])) < Decimal("1e-9"), (tag, d, k)
        monthly[tag][k] = value
    assert codes - set(monthly) == UNAVAILABLE
    assert all(set(public[tag]) == set(data) for tag, data in monthly.items())
    out = {}
    for tag, clock in public.items():
        events = {}
        prev = FIRST
        for k, d in sorted(clock.items()):
            assert prev <= d
            prev = d
            old, joint = 0, None
            if k - 3 in clock:
                if tag in UNAVAILABLE:
                    old = None
                else:
                    old = sign(monthly[tag][k], monthly[tag][k - 3])
                    other = growth(raw[tag, d], tag, k - 3)
                    if other is not None:
                        joint = sign(monthly[tag][k], other)
            events[d] = (old, joint)
        out[tag] = (sorted(events), events)
    return out


def prices(paths):
    """Use local close changes and US business dates solely for the common schedule."""
    records = defaultdict(list)
    closes = {}
    for r in reader(paths["cash.csv"]):
        d = date.fromisoformat(r["date"])
        if d.year >= 1928 and month(d) < month(CUT) and r["SPX"]:
            closes[month(d)] = d
        for c, sym in MARKET.items():
            if r[sym]:
                records[c].append((d, Decimal(r[sym])))
    out = {}
    for cc, seq in records.items():
        assert [d for d, _ in seq] == sorted(set(d for d, _ in seq))
        vals = {d: sign(v, w) for (d, v), (a, w) in zip(seq[126:], seq) if (d - a).days <= 220}
        out["EQ_" + cc] = sorted(vals), {k: (v, None) for k, v in vals.items()}
    assert len(closes) == 1187 and sorted(closes) == list(range(1928 * 12 + 1, month(CUT)))
    return out, {d - DAY for d in closes.values()}


def half_year(d):
    y, m = divmod(d.year * 12 + d.month - 1 + 6, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def policy(paths):
    segments = defaultdict(list)
    for r in reader(paths["policy_moves.csv"]):
        if r["economy"] in SCOPE:
            segments[r["economy"], r["segment"]].append(r)
    out = defaultdict(dict)
    for (cc, _), seq in segments.items():
        (start,) = (date.fromisoformat(r["date"]) for r in seq if r["clock"] == "open")
        (stop,) = (date.fromisoformat(r["date"]) for r in seq if r["clock"] == "close")
        events = {
            date.fromisoformat(r["published"]): int(r["move"])
            for r in seq
            if r["move"] != "0" and r["eligible"] == "1"
        }
        assert len(events) == sum(r["move"] != "0" and r["eligible"] == "1" for r in seq)
        assert all(start <= d <= stop for d in events)
        last, state = start, ""
        d = start
        while d <= stop:
            if d in events:
                last, state = d, ("CB_hiking" if events[d] > 0 else "CB_cutting")
            assert d not in out[cc]
            out[cc][d] = "CB_pause" if d >= half_year(last) else state
            d += DAY
    return out


def lookup(cc, day, histories, rates):
    for kind in ("CLI", "IP", "PMI", "EQ"):
        dates, data = histories.get(kind + "_" + cc, ([], {}))
        slot = bisect_right(dates, day) - 1
        if slot < 0 or (day - dates[slot]).days > (10 if kind == "EQ" else 75):
            continue
        t = dates[slot]
        flag, other = data[t]
        if flag is None:
            return kind + "?", t, "unverified"
        if flag:
            if kind == "EQ":
                state = "market"
            else:
                assert other in (-1, 0, 1)
                state = "agree" if flag == other else "tie" if other == 0 else "reverse"
            return kind + ("+" if flag > 0 else "-"), t, state
    # After 1998 both countries always resolve before the policy step.
    # There is no need to read the euro area policy record.
    assert cc not in ("FRA", "NLD") or day < date(1999, 1, 1)
    q = rates.get(cc, {}).get(day, "")
    return q, None, ("policy" if q else "blank")


def audit(work):
    paths = inputs(work)
    histories = economic(paths, editions(work))
    eq, decisions = prices(paths)
    histories.update(eq)
    rates = policy(paths)
    by_country = defaultdict(dict)
    for r in reader(paths["phase_changes.csv.gz"]):
        if r["economy"] in SCOPE:
            d = date.fromisoformat(r["date"])
            assert d not in by_country[r["economy"]]
            by_country[r["economy"]][d] = r["phase"]
    assert set(by_country) == SCOPE
    runs = []
    for cc in sorted(SCOPE):
        shifts = by_country[cc]
        assert min(shifts) == FIRST and max(shifts) <= CUT
        d = FIRST
        current = None
        while d <= CUT:
            if d in shifts:
                pinned = shifts[d]
            actual, report, state = lookup(cc, d, histories, rates)
            if state == "unverified":
                unavailable = actual[:-1] + "_" + cc
                assert unavailable in UNAVAILABLE
                # A higher-priority raw reading is missing. Even if the next
                # available input agrees, it cannot prove the missing one tied.
                if not pinned.startswith(actual[:-1]):
                    assert pinned.startswith("EQ")
                    assert lookup(cc, d, eq, rates)[0] == pinned
            else:
                unavailable = ""
                assert actual == pinned, (cc, d, pinned, actual, report, state)
            publication = report if state not in ("market", "policy", "blank") else None
            identity = pinned, state, publication, unavailable
            if current != identity:
                current = identity
                runs.append(
                    dict(
                        economy=cc,
                        start=d,
                        end=d,
                        phase=pinned,
                        evidence=state,
                        publication=publication or "",
                        unverified=unavailable,
                        days=0,
                        schedule_dates=0,
                    )
                )
            runs[-1]["end"] = d
            runs[-1]["days"] += 1
            # WLD has only dated event targets. It has no forward schedule.
            runs[-1]["schedule_dates"] += int(cc in MARKET and d in decisions)
            d += DAY
    return runs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--write", action="store_true", help="Write the signed intervals instead of checking them")
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    runs = audit(args.work)
    buf = io.StringIO()
    table = csv.DictWriter(buf, fieldnames=list(runs[0]), lineterminator="\n")
    table.writeheader()
    table.writerows(runs)
    path = HERE / "international_phase.csv.gz"
    data = buf.getvalue().encode()
    if args.write:
        path.write_bytes(gzip.compress(data, mtime=0))
    else:
        assert gzip.decompress(path.read_bytes()) == data
    for key in ("days", "schedule_dates"):
        counts = Counter()
        for r in runs:
            if r["economy"] in MARKET:
                counts[r["evidence"]] += r[key]
        print(key, dict(counts))
    print("Calendar intervals", len(runs))


if __name__ == "__main__":
    main()
