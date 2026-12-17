"""Rebuild the published discovery dates and signs from pinned inputs.

No estimates, rank, validation sample, or new market definition are involved.
The signed files are compared by target and date. The private audit file
contains counts and dates only.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
import gzip
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from types import SimpleNamespace

from replicate import CUT, DAY, HERE, load
from replicate_b import (DiscoveryData, Question, c08_key, match_months, regime,
                         verify_discovery)


def plan():
    for row in load(HERE / "targets.csv"):
        iso = row["economy"]
        assert iso == "USA" or sha256(("C09|"+iso).encode()).digest()[0] % 2 == 0
        ticker = row["instrument"]
        assert ticker not in ("AUDUSD", "USDJPY")
        floor = 1900 if iso != "USA" else 1976 if ticker in ("US2Y", "US10Y") else 1970
        row["sign"], row["horizon"] = int(row["sign"]), int(row["horizon"])
        target = SimpleNamespace(**row)
        yield Question(int(row["target"]), 0, (), (), "all", target, date(floor, 1, 1))


def read_groups(name, keys):
    seen = set()
    with gzip.open(HERE / (name+".csv.gz"), "rt") as f:
        reader = csv.reader(f)
        next(reader)
        for key, rows in groupby(reader, key=lambda x: tuple(x[:keys])):
            assert key not in seen
            seen.add(key)
            records = {}
            for r in rows:
                day = date.fromisoformat(r[keys])
                assert day not in records and day <= CUT
                records[day] = tuple(r[keys+1:])
            yield key, records


def events(q, data):
    if data.pinned(c08_key(q.target)) is None and q.target.family in ("macro", "policy"):
        return {}
    candidates, occurrences = data.calendar(q)
    return {d: (str(int(d in occurrences)),) for d, _ in
            match_months(candidates, data.phases[q.target.economy])}


def future(q, data):
    t = q.target
    moves = data.path(t.instrument, q.start, t.horizon, 1, t.family == "yield")
    signs = {}
    for d in data.observations:
        if d < q.start:
            continue
        if d not in moves:
            signs[d] = ("", "-9")
        else:
            row = moves[d]
            assert d < row.first < row.last <= CUT
            signs[d] = row.last.strftime("%Y%m%d"), str(int(row.move > 0) - int(row.move < 0))
    return signs


def conditions(key, data, extra=False):
    state, ticker, start = key
    start = date(int(start), 1, 1)
    is_yield = ticker in ("US2Y", "US10Y")
    assert start.year >= (1976 if is_yield or state.startswith("slope_") else 1970)
    target = SimpleNamespace(instrument=ticker, family="yield" if is_yield else "other")
    temp = Question(-1, 0, (), (), state, target, start)
    dates = [d for d in data.observations if d >= start]
    if extra:
        dates = [CUT]
    values = regime(temp, dates, lambda name: data.sliced(name, start), data.ip, data.fed)
    return {d: (str(int(values.get(d, -1))),) for d in dates}


def compare(what, key, reconstructed, printed):
    missing = reconstructed.keys() - printed.keys()
    excess = printed.keys() - reconstructed.keys()
    wrong = {d for d in printed.keys() & reconstructed.keys() if reconstructed[d] != printed[d]}
    differences = missing | excess | wrong
    first = min(differences) if differences else ""
    return dict(panel=what, key=key, reconstructed=len(reconstructed), released=len(printed),
                absent=len(missing), extra=len(excess), unequal=len(wrong), first=first)


def cut(data, targets):
    """Check all market states and their dates at the incomplete December cut."""
    from replicate_b import fed_policy
    data.fed = fed_policy([CUT], data.root)
    match = {}
    for name in ("bull", "bear", "hiking", "cutting", "pause", "high_vix", "low_vix"):
        match[name] = conditions((name, "USA", 1970), data, extra=True)[CUT] == ("1",)
    signals = {r["signal"]: int(r["discovery_start"][:4]) for r in load(HERE / "signals.csv")}
    questions = {r["id"]: r for r in load(HERE / "shortlist.csv")}
    days = sorted(data.bars["SPX"])
    assert days[-1] == CUT

    def check_age(row, prefix, ticker, d, known):
        assert row[prefix+"_instrument"] == ticker
        assert row[prefix+"_date"] == str(d)
        assert row[prefix+"_available"] == str(known)
        assert int(row[prefix+"_age_sessions"]) == sum(day > d for day in days)
        assert int(row[prefix+"_age_days"]) == (CUT-d).days
        assert row[prefix+"_before_cut"] == str(d < CUT)
        assert row[prefix+"_stale"] == str(d < days[-2] or known > CUT)

    flag_count = 0
    for row in load(HERE / "odds_now.csv"):
        assert row["market"] in targets and row["as_of"] == CUT.isoformat()
        assert all(match[row[c]] for c in ("spx_trend", "fed_phase", "vix_regime"))
        assert max(data.bars["VIX"]).isoformat() == row["vix_date"]
        q = questions[row["id"]]
        name = row["state"]
        year = max(signals[q["signal"]], signals.get(q["confirm"], 1970),
                   1976 if name.startswith("slope_") else 1970)
        symbol = row["market"] if name in ("above_ma", "high_rv") else "USA"
        if name != "all":
            calculated = conditions((name, symbol, year), data, extra=True)[CUT]
            assert calculated == (str(int(row["state_met"] == "True")),)
            if name == "slope_pos":
                common = data.bars["US2Y"].keys() & data.bars["US10Y"].keys()
                d = max(t for t in common if t+DAY <= CUT)
                check_age(row, "state", "US10Y minus US2Y", d, d+DAY)
            else:
                ticker = symbol if symbol != "USA" else "SPX"
                d = max(data.bars[ticker])
                check_age(row, "state", ticker, d, d)
        end = max(data.bars[row["market"]])
        check_age(row, "target", row["market"], end, end)
        flag_count += 1
    assert flag_count == 20
    return flag_count


def run(work, private):
    verify_discovery(work)
    tasks = list(plan())
    data = DiscoveryData(work, tasks)
    reports = []
    for what, expected, fn in [
        ("event_masks", [q for q in tasks if q.target.mode == "event"], events),
        ("market_signs", [q for q in tasks if q.target.sign == 1], future),
    ]:
        available = {q.cell: q for q in expected}
        for i, ((idx,), printed) in enumerate(read_groups(what, 1)):
            q = available.pop(int(idx))
            reports.append(compare(what, idx, fn(q, data), printed))
            if not i % 40:
                print(what, i, "/", len(expected), flush=True)
        for idx, q in available.items():
            reports.append(compare(what, idx, fn(q, data), {}))
    for j, (key, printed) in enumerate(read_groups("state_clocks", 3)):
        reports.append(compare("state_clocks", "|".join(key), conditions(key, data), printed))
        if not j % 20:
            print("state_clocks", j, flush=True)
    with (private / "panels.csv").open("x", newline="") as stream:
        out = csv.DictWriter(stream, reports[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(reports)
    totals = Counter()
    for r in reports:
        totals.update({k: r[k] for k in ("absent", "extra", "unequal", "released")})
    print(dict(totals))
    snapshot = cut(data, {q.target.instrument for q in tasks if q.target.economy == "USA"})
    print("US snapshot rows", snapshot)
    assert totals["absent"] + totals["extra"] + totals["unequal"] == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    assert not args.private.resolve().is_relative_to(HERE.parents[1])
    args.private.mkdir(parents=True, exist_ok=False)
    run(args.work, args.private)
