"""Independent headline audit. Run with C24_WORK pointing to the raw download cache.

Inputs are three Yahoo chart responses and two price-free calendar files. No
imports or intermediate results from the main study. All schedule math below
uses New York wall time. Entry i precedes move i, from closes i to i+1.
"""

import csv
import json
import os
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from math import erf, sqrt
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import QuantLib as ql


ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("C24_WORK", ROOT.parents[2] / "scratch" / "c24"))
DAILY = WORK / "md/source/raw/query1.finance.yahoo.com"
START, SPLIT, END = date(2000, 1, 3), date(2019, 1, 1), date(2026, 12, 24)
EVENTS = ("payrolls", "us_cpi", "fed")
NY = ZoneInfo("America/New_York")

# Cache keys and SHA-256 of the actual response bodies are distinct.
SOURCES = {
    "SPX": (
        "^GSPC", DAILY / "300fb8232f9ecb7df984e0a4c0450bd8a7d440a3c6801afa2a175b2d30f17598",
        "4d646ea182940a5747878c7d7e06c6416814682ea4afd966bd2ad6b9ea548b4f",
    ),
    "US10Y": (
        "^TNX", DAILY / "024120526076a716b8417c82fdb89fc4919d2d6ba532cf99c0dc8fb7ed559302",
        "b1581ce1d101485011aac45dcb715fca9055eb5909bbdf45999df935361e2b45",
    ),
    "VIX1D": (
        "^VIX1D", WORK / "options/raw/d53a682d76409f5993b58ae4f1905e270ca8f5b76d6ca63495f02750d8042569",
        "00f26e77e5b6dce744e5e05f95d5152cb311e90bc99ac976d8af79a075593758",
    ),
}


def raw(key):
    symbol, path, digest = SOURCES[key]
    body = path.read_bytes()
    if sha256(body).hexdigest() != digest:
        raise ValueError(f"{symbol} response differs from the audit snapshot")
    result = json.loads(body)["chart"]["result"][0]
    meta, q = result["meta"], result["indicators"]["quote"][0]
    assert meta["symbol"] == symbol
    assert meta["dataGranularity"] == ("1h" if key == "VIX1D" else "1d")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    for i, ts in enumerate(result["timestamp"]):
        local = datetime.fromtimestamp(ts, zone).replace(tzinfo=None)
        if START <= local.date() <= END and local.weekday() < 5:
            yield local, tuple(q[name][i] for name in ("close", "high", "low", "volume"))


def daily(key):
    by_day = {stamp.date(): bar for stamp, bar in raw(key)}
    dates, levels = [], []
    for day, (close, high, low, volume) in sorted(by_day.items()):
        if close is None or (levels and levels[-1] == close and high == low and not volume):
            continue
        dates.append(day)
        levels.append(close)
    if key == "US10Y":
        levels = [round(x * 100, 7) for x in levels]
        moves = [b - a for a, b in zip(levels, levels[1:])]
    else:
        moves = [10000 * (b - a) / a for a, b in zip(levels, levels[1:])]
    return dates, moves


def plans():
    xn = xc.get_calendar("XNYS", start="1999-01-01", end="2027-12-31")
    early = set(xn.early_closes.date)
    rates = ql.UnitedStates(ql.UnitedStates.GovernmentBond)
    bonds = {d.to_date() for d in rates.businessDayList(ql.Date(1, 1, 1999), ql.Date(31, 12, 2027))}
    # These closures were surprises, so keep them on the advance schedule.
    extra = set(map(date.fromisoformat, (
        "2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14", "2004-06-11",
        "2007-01-02", "2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09",
    )))
    grids = {}
    for market, days, hour in [("SPX", set(xn.sessions.date), 13), ("US10Y", bonds, 14)]:
        grids[market] = [datetime.combine(d, time(hour if d in early else 16))
                         for d in sorted(days | extra)]
    return grids, early


def calendars(plan):
    appointments, coverage = defaultdict(list), defaultdict(set)
    with (ROOT / "schedule.csv").open() as f:
        for a in csv.DictReader(f):
            if a["event"] not in EVENTS:
                continue
            assert a["country"] == "US" and a["zone"] == NY.key and a["quality"] == "verified"
            release = datetime.fromisoformat(a["date"] + "T" + a["time"])
            j = bisect_right(plan, release)
            if j < 3 or j == len(plan) or release == plan[j - 1]:
                continue
            # The announcement date becomes usable at the following midnight.
            known = date.fromisoformat(a["known"]) + timedelta(days=1)
            retired = date.fromisoformat(a["retired"]) if a["retired"] else date.max
            if known <= plan[j - 3].date():
                appointments[plan[j]].append((a["event"], release, known, retired))
    with (ROOT / "schedule_coverage.csv").open() as f:
        for a in csv.DictReader(f):
            if a["event"] in EVENTS and a["scope"] == "continuous":
                d, end = date.fromisoformat(a["first"]), date.fromisoformat(a["last"])
                while d <= end:
                    coverage[d].add(a["event"])
                    d += timedelta(days=1)
    return appointments, coverage


def vix_at_cash(early):
    # Yahoo reports the start of each hourly bucket. Exclude the 13:00 print
    # on short days. A bucket ending at the bell cannot certify a tick time.
    return {stamp.date(): bar[0] for stamp, bar in raw("VIX1D")
            if stamp.time() == time(12 if stamp.date() in early else 15, 30)
            and bar[0] is not None and bar[0] > 0}


def atm_bp(iv, short_next):
    # 4*Phi(sigma*sqrt(T)/2)-2, evaluated without subtraction near zero.
    t = (225 if short_next else 405) / 102060
    return 20000 * erf(iv * 0.01 * sqrt(t / 8))


def big(moves, k, floor):
    return [None] * k + [
        abs(moves[i]) >= 2 * max(floor, 1.2533 * fmean(map(abs, moves[i-k:i])))
        for i in range(k, len(moves))
    ]


def audit(market, plan, early, vols, groups):
    dates, moves = daily(market)
    events, covered = calendars(plan)
    floor = 2 if market == "SPX" else 0.5
    flags = {k: big(moves, k, floor) for k in (21, 250)}
    rms = [None] * 21 + [sqrt(fmean(x*x for x in moves[i-21:i])) for i in range(21, len(moves))]
    for i in range(21, len(moves)):
        day = dates[i]
        short_hour = 13 if market == "SPX" else 15
        entry = datetime.combine(day, time(short_hour if day in early else 16))
        target = plan[bisect_right(plan, entry)]
        live = {event for event, release, known, retired in events[target]
                if known <= day < retired and entry < release}
        eligible = live | covered[target.date()]
        labels = [(e, e in live) for e in EVENTS if e in eligible]
        if live or len(eligible) == len(EVENTS):
            labels.append(("us_news", bool(live)))
        for h in (1, 3, 5):
            if i + h >= len(dates) or day < SPLIT <= dates[i + h]:
                continue

            def record(test, sample, k=21, premium=None):
                window = flags[k][i:i+h]
                assert len(window) == h and None not in window
                row = (day, dates[i + h], any(window), abs(moves[i]), premium)
                for era in ("all", "through_2018" if day < SPLIT else "2019_2026"):
                    groups[market, test, sample, k, h, era].append(row)

            record("unconditional", "all")
            if i >= 22:
                record("last_big_1", "eligible")
                if flags[21][i-1]:
                    record("last_big_1", "flagged")
            if i >= 273:
                low = rms[i] <= min(rms[i-252:i])
                for k in (21, 250):
                    record("rv_low_1y", "eligible", k)
                    if low:
                        record("rv_low_1y", "flagged", k)
            if h != 1:
                continue
            for event, on in labels:
                record(event, "eligible")
                if on:
                    record(event, "flagged")
            if market == "SPX" and day in vols and dates[i+1] == target.date():
                premium = atm_bp(vols[day], dates[i+1] in early)
                record("vix1d_cash", "all", premium=premium)
                for event, on in labels:
                    record("vix1d_cash_" + event, "eligible", premium=premium)
                    if on:
                        record("vix1d_cash_" + event, "flagged", premium=premium)


def check(groups):
    for key, rows in groups.items():
        market, test, sample, k, h, period = key
        origins = [row[0] for row in rows]
        assert origins == sorted(set(origins))
        assert all(START <= a < b <= END and not a < SPLIT <= b for a, b, *_ in rows)
        if period == "all":
            before = groups.get((*key[:-1], "through_2018"), [])
            after = groups.get((*key[:-1], "2019_2026"), [])
            assert rows == before + after
        if sample == "flagged":
            assert set(rows) <= set(groups[market, test, "eligible", k, h, period])
        if k == 250:
            assert origins == [r[0] for r in groups[market, test, sample, 21, h, period]]
        if test == "vix1d_cash_us_news" and sample == "flagged":
            assert set(rows) == set().union(*(
                groups[market, "vix1d_cash_" + e, sample, k, h, period] for e in EVENTS))


def output(groups):
    path = ROOT / "tables" / "blind.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("market", "test", "sample", "scale_sessions", "horizon", "period",
                         "first_entry", "last_entry", "last_outcome", "n", "hits", "probability",
                         "realized_abs_bp", "premium_bp", "cost_bp", "long_gross_bp", "long_net_bp",
                         "short_gross_bp", "short_net_bp"))
        for key, rows in sorted(groups.items()):
            n, hits = len(rows), sum(row[2] for row in rows)
            stats = [""] * 7
            if key[1].startswith("vix1d_cash"):
                realized = fmean(row[3] for row in rows)
                premium = fmean(row[4] for row in rows)
                cost, gross = 2 + 0.10 * premium, realized - premium
                stats = [realized, premium, cost, gross, gross - cost, -gross, -gross - cost]
            writer.writerow([*key, rows[0][0], rows[-1][0], rows[-1][1], n, hits, hits / n, *stats])


if __name__ == "__main__":
    grids, early_days = plans()
    cash = vix_at_cash(early_days)
    counts = defaultdict(list)
    for name in grids:
        audit(name, grids[name], early_days, cash, counts)
    check(counts)
    output(counts)
