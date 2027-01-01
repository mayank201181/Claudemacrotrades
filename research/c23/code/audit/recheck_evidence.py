"""Independently validate latest E evidence from raw observations, no production imports."""

import csv
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import isclose, sqrt
from os import environ
from pathlib import Path
from statistics import fmean, median, stdev

import numpy as np

P = Path(environ["C23_WORK"])
R = Path(__file__).resolve().parents[2]


def rows(p):
    with p.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


pos = defaultdict(dict)
for row in rows(P / "cftc/legacy.csv"):
    d = date.fromisoformat(row["report_date_as_yyyy_mm_dd"][:10])
    if d.weekday() > 2:
        continue
    key = d - timedelta(days=d.weekday())
    pos[row["cftc_contract_market_code"]][key] = (
        d,
        int(row["noncomm_positions_long_all"]) - int(row["noncomm_positions_short_all"]),
    )
cot = {row["market"]: row for row in rows(R / "cftc_sources.csv")}
current = json.loads((P / "latest.json").read_text())


def approx(a, b):
    if b is None or not np.isfinite(b):
        return a is None
    return a is not None and isclose(a, b, abs_tol=1e-7, rel_tol=1e-7)


totals = Counter()
ranked = set()
for market, record in current.items():
    x = list(rows(P / f"bars/{market}.csv"))

    def check(key, value):
        a = record[key]
        if isinstance(value, str):
            assert value == a, (market, key, value, a)
        else:
            assert approx(a, value), (market, key, value, a)

    prices = np.array([float(r["value"]) for r in x])
    c = np.array([float(r["close"]) for r in x])
    days = [date.fromisoformat(r["date"]) for r in x]
    segments = [r["segment"] for r in x]
    q = len(x) - 1
    day = days[-1]
    assert record["date"] == day.isoformat() == "2026-12-24"
    if market in cot:
        meta = cot[market]
        code = meta["contract"]
        reports = pos[code]
        s = int(meta["sign"])
        week = date(2026, 12, 21)
        hist = [s * reports[t][1] for j in range(156) if (t := week - timedelta(days=7 * j)) in reports]
        if week in reports and len(hist) >= 125 and (week - min(reports)).days >= 155 * 7:
            pct = (sum(x < hist[0] for x in hist) + (hist.count(hist[0]) - 1) / 2) / (len(hist) - 1) * 100
            check("cftc_rank", pct)
            check("cftc_position_date", "2026-12-21")
            check("cftc_release", "2026-12-23")
            check("cftc_weeks", len(hist))
            ranked.add(market)
            totals["cftc"] += 1
    if market not in ranked:
        check("cftc_rank", None)
    for h in (10, 20):
        hist = []
        for year in range(days[0].year, day.year):
            start = date(year, day.month, day.day)
            j = bisect_left(days, start)
            if (
                j < 60
                or j + h >= q
                or days[j] - start > timedelta(days=7)
                or len(set(segments[j - 60 : j + h + 1])) != 1
            ):
                continue
            delta = np.diff(prices[j - 60 : j + 1])
            sd = stdev(delta.tolist())
            if sd > 0:
                hist.append((prices[j + h] - prices[j]) / (sd * sqrt(h)))
        check(f"season{h}_n", len(hist))
        check(f"season{h}_up", sum(a > 0 for a in hist))
        check(f"season{h}_down", sum(a < 0 for a in hist))
        check(f"season{h}_median", median(hist) if hist else None)
        totals[f"season{h}"] += len(hist)
    valid = np.array(segments)
    if len(set(segments[-100:])) == 1:
        check("ma_gap", (fmean(c[-20:]) - fmean(c[-100:])) / (stdev(np.diff(c[-61:]).tolist()) * sqrt(20)))
    if len(set(segments[-61:])) == 1:
        check(
            "momentum_change",
            (prices[-1] - prices[-21] - prices[-6] + prices[-26])
            / (stdev(np.diff(prices[-61:]).tolist()) * sqrt(20)),
        )
    if len(set(segments[-273:])) == 1:
        prior = median(np.std(np.diff(prices[j - 20 : j + 1]), ddof=1) for j in range(q - 252, q))
        check("vol_ratio", stdev(np.diff(prices[-21:]).tolist()) / prior)
    matches = []
    z = []
    signs = []
    if len(set(segments[-120:])) == 1:
        paths = np.lib.stride_tricks.sliding_window_view(c, 120)
        path_z = (paths - paths.mean(axis=1)[:, None]) / paths.std(axis=1)[:, None]
        dist = np.linalg.norm(path_z[:-180] - path_z[-1], axis=1)
        order = np.lexsort((-np.arange(len(dist)), dist))
        for i in order:
            j = i + 119
            if (
                not np.isfinite(dist[i])
                or any(abs(j - k) < 180 for k in matches)
                or valid[i] != valid[j + 60]
            ):
                continue
            sd = stdev(np.diff(prices[j - 60 : j + 1]).tolist())
            if sd <= 0:
                continue
            matches.append(j)
            z.append((prices[j + 60] - prices[j]) / (sd * sqrt(60)))
            signs.append("up" if z[-1] > 0 else "down" if z[-1] < 0 else "flat")
            if len(matches) == 5:
                break
    totals["analogs"] += len(matches)
    totals["markets"] += 1
    check("analog_dates", " ".join(days[j].isoformat() for j in matches))
    check("analog_n", len(matches))
    check("analog_outcomes", " ".join(signs))
    check("analog_up", signs.count("up"))
    check("analog_down", signs.count("down"))
    check("analog_median", median(z) if z else None)
print(dict(totals))
