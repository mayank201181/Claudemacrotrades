"""Independent C32 replay of five locked comparisons, using raw files only.

Run with Python 3.12, holidays and openpyxl. Pass the raw macro cache directory
and redirect stdout to a JSON file. No network or project
imports. All dates in the event hashes are completed information dates, sorted,
in ISO format joined with LF, with no trailing LF.

The initial blind reading collapsed duplicated publication dates before any
calculation, treated the HY sign as requiring only one change and checked the
response release date at the era boundary. Use --first-reading to reproduce it.
The clarified reading preserves all session increments, takes one observation
per release as a possible signal, requires 21 earlier HY moves and uses the
exit observation at the era boundary. Both check exit release against the cut.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import statistics
from bisect import bisect_right
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays
import openpyxl

START = date(2000, 1, 1)
SPLIT = date(2019, 1, 1)
END = date(2026, 12, 25)
BOND_CLOSED = holidays.financial_holidays("XSIF", years=range(2000, 2028))
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/"
            "interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-")
GITHUB = "https://raw.githubusercontent.com/"
MOVE = (GITHUB + "DarshitSarda/Global_Macro_Pulse/"
        "72e82880e2f2bcba8a46f4c1befe9dff2f46251a/volatility/MOVE_Index.xlsx")
HY_EARLY = (GITHUB + "IE7374-MachineLearningOperations/StockPricePrediction/"
            "4958892d15f66a3e020ba15cb464de12079b69f1/pipeline/airflow/dags/"
            "data/FRED_Variables/BAMLH0A0HYM2.csv")
HY_LATE = (GITHUB + "bpdulog/econ-dashboard/"
           "811dac292ec2249d478e6ca451839c1a955a1362/data/fred-snapshot.json")


def source(root, url):
    path = root / hashlib.sha256(url.encode()).hexdigest()
    meta = json.loads(path.with_suffix(".json").read_bytes())
    if meta["url"] != url or meta["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError(f"Source mismatch for {url}")
    return path


def in_sample(d):
    return START <= d <= END and d.weekday() < 5 and (d.month, d.day) != (12, 25)


def index_prices(root, code):
    path = root / "yahoo" / END.isoformat() / f"%5E{code}-1d.json.gz"
    with gzip.open(path) as archive:
        data = json.load(archive)["chart"]["result"][0]
    zone = ZoneInfo(data["meta"]["exchangeTimezoneName"])
    q = data["indicators"]["quote"][0]
    prices = {}
    for i, ts in enumerate(data["timestamp"]):
        d = datetime.fromtimestamp(ts, zone).date()
        o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
        if not in_sample(d) or None in (o, h, l, c) or (l == h and v == 0):
            continue
        if 0 < l <= o <= h and l <= c <= h:
            prices[d] = c
    return prices


def treasury_bp(root):
    belly, long_end = {}, {}
    for period in ("1990-2023", "2024", "2025", "2026"):
        with source(root, TREASURY + period + ".csv").open() as stream:
            for row in csv.DictReader(stream):
                r = {k.lower(): v for k, v in row.items()}
                d = datetime.strptime(r["date"], "%m/%d/%Y").date()
                if not in_sample(d) or not r["10 yr"]:
                    continue
                # These CSVs quote every tenor to one basis point.
                long_end[d] = round(100 * float(r["10 yr"]))
                if r["2 yr"] and r["5 yr"]:
                    short, mid = (round(100 * float(r[k])) for k in ("2 yr", "5 yr"))
                    belly[d] = 2 * mid - short - long_end[d]
    return belly, long_end


def next_business_day(d):
    d += timedelta(days=1)
    while d.weekday() >= 5 or d in BOND_CLOSED:
        d += timedelta(days=1)
    return d


def delayed(values, spx, first_reading):
    sessions = sorted(values.keys() & spx.keys())
    if not first_reading:
        return {d: values[d] for d in sessions}
    latest = {}
    for d in sessions:
        published = next_business_day(d)
        if published <= END:
            latest[published] = d
    return {d: values[d] for d in latest.values()}


def risk_levels(root, spx, first_reading):
    with source(root, MOVE).open("rb") as stream:
        book = openpyxl.load_workbook(stream, read_only=True, data_only=True)
        rows = list(book.active.values)
        book.close()
    if rows[0][1] != "MOVE Index" or rows[6][1] != "PX_LAST":
        raise ValueError("Unexpected MOVE worksheet")
    move = {d.date(): v for d, v, _ in rows[7:] if isinstance(v, (int, float))}
    recent = json.loads(source(root, HY_LATE).read_bytes())["series"]["BAMLH0A0HYM2"]
    spreads = {date.fromisoformat(r["d"]): round(100 * r["v"]) for r in recent}
    first = min(spreads)
    with source(root, HY_EARLY).open() as stream:
        for row in csv.DictReader(stream):
            d, v = date.fromisoformat(row["DATE"]), row["BAMLH0A0HYM2"]
            if d < first and v not in ("", "."):
                spreads[d] = round(100 * float(v))
    return delayed(move, spx, first_reading), delayed(spreads, spx, first_reading)


def same_day(d):
    return d


class Sessions:
    """Observation dates, availability and the first row of each clean segment."""

    def __init__(self, *legs, release=same_day, first_reading=False):
        self.days = sorted(set.intersection(*(set(x) for x in legs)))
        self.info = [release(d) for d in self.days]
        self.boundary = self.info if first_reading else self.days
        self.last = {d: i for i, d in enumerate(self.info) if d <= END}
        self.start = []
        for i, d in enumerate(self.days):
            new = i == 0 or (d - self.days[i - 1]).days > 12
            self.start.append(i if new else self.start[-1])

    def levels(self, series):
        return [series[d] for d in self.days]

    def changes(self, series, log=False):
        values = self.levels(series)
        moves = [math.nan]
        for a, b in zip(values, values[1:]):
            x = 100 * math.log(b / a) if log else b - a
            moves.append(round(x, 10))
        return moves

    def window(self, signal, h):
        entry = bisect_right(self.days, signal)
        end = entry + h
        if end >= len(self.days) or self.start[end] > entry:
            return None
        if (self.days[entry] - signal).days > 12 or (self.days[end] - self.days[entry]).days > 2*h + 10:
            return None
        if self.info[end] > END or signal < SPLIT <= self.boundary[end]:
            return None
        return entry, end


def quantile(ordered, p):
    position = (len(ordered) - 1) * p
    k = int(position)
    return ordered[k] + (position - k) * (ordered[k + 1] - ordered[k])


def normal(moves):
    return 1.2533 * statistics.fmean(abs(x) for x in moves)


def summarize(universe, events):
    dates = sorted(events)
    return {
        "n": len(events),
        "median": statistics.median(events.values()) if events else None,
        "ordinary_n": len(universe),
        "ordinary_median": statistics.median(universe.values()) if universe else None,
        "dates_sha256": hashlib.sha256("\n".join(d.isoformat() for d in dates).encode()).hexdigest(),
    }


def replay(grid, warmup, trigger, target, h, outcome):
    """Choose all event indices before asking which responses are complete."""
    universe, events, details = {}, {}, []
    eligible = [i for i in grid.last.values() if i - grid.start[i] >= warmup]
    chosen = set()
    next_allowed = 0
    for i in eligible:
        if i >= next_allowed and trigger(i):
            chosen.add(i)
            next_allowed = i + 21
    for i in eligible:
        d = grid.info[i]
        window = target.window(d, h)
        if not window:
            continue
        entry, end = window
        y = outcome(entry, end)
        if not math.isfinite(y):
            continue
        universe[d] = y
        if i in chosen:
            events[d] = y
            details.append(dict(obs=grid.days[i], date=d, entry=target.days[entry],
                                exit=target.days[end], value=y))
    result = dict(selected_before_completion=len(chosen), full=summarize(universe, events))
    for label, late in (("through_2018", False), ("from_2019", True)):
        def era(values):
            return {d: v for d, v in values.items() if (d >= SPLIT) == late}
        result[label] = summarize(era(universe), era(events))
    result["events"] = details
    return result


def compute(root, first_reading=False):
    spx, sox, vix = (index_prices(root, name) for name in ("GSPC", "SOX", "VIX"))
    fly, ten = treasury_bp(root)
    move, hy = risk_levels(root, spx, first_reading)
    stocks = Sessions(spx)
    equity = stocks.changes(spx, log=True)
    findings = {}

    vol = Sessions(move, vix, spx, release=next_business_day)
    m, v = vol.levels(move), vol.levels(vix)

    def dislocation(i):
        return (m[i] >= quantile(sorted(m[i-252:i]), 0.90)
                and v[i] <= quantile(sorted(v[i-252:i]), 0.25))

    findings["move_vix_spx_size_5"] = replay(
        vol, 252, dislocation, stocks, 5, lambda a, b: normal(equity[a+1:b+1]))

    yields = Sessions(fly)
    level = yields.levels(fly)

    def low_fly(i):
        past = sorted(level[i-252:i])
        return level[i] <= quantile(past, 0.05) < quantile(past, 0.95)

    findings["fly_spx_20"] = replay(
        yields, 252, low_fly, stocks, 20, lambda a, b: math.fsum(equity[a+1:b+1]))

    chips = Sessions(sox, spx)
    gap = [round(x-y, 10) for x, y in zip(chips.changes(sox, True), chips.changes(spx, True))]

    def ahead(i):
        # i-40 through i-20 give 21 earlier changes. The last 20 start at i-19.
        scale = max(0.05, normal(gap[i-40:i-19]))
        return math.fsum(gap[i-19:i+1]) >= 2 * math.sqrt(20) * scale

    findings["sox_spx_gap_20"] = replay(
        chips, 41, ahead, chips, 20, lambda a, b: math.fsum(gap[a+1:b+1]))

    joint = Sessions(spx, ten)
    s = joint.changes(spx, log=True)
    bond = [-r for r in joint.changes(ten)]

    def rho(a, b):
        return statistics.correlation(s[a+1:b+1], bond[a+1:b+1])

    def upward(i):
        return rho(i-61, i-1) <= 0 < rho(i-60, i)

    findings["positive_stock_bond_correlation_20"] = replay(joint, 61, upward, joint, 20, rho)

    credit = Sessions(hy, vix, spx, release=next_business_day)
    spread, fear = credit.changes(hy), credit.changes(vix)
    high_yield = Sessions(hy, release=next_business_day, first_reading=first_reading)
    oas_bp = high_yield.levels(hy)
    findings["hy_wider_vix_lower_oas_5"] = replay(
        credit, 1 if first_reading else 22, lambda i: spread[i] > 0 > fear[i], high_yield, 5,
        lambda a, b: oas_bp[b] - oas_bp[a])
    return findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("macro_directory", type=Path)
    parser.add_argument("--first-reading", action="store_true",
                        help="Reproduce the initial blind assumptions")
    args = parser.parse_args()
    print(json.dumps(compute(args.macro_directory, args.first_reading), indent=2,
                     default=str, allow_nan=False))
