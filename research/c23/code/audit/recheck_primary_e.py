"""Standalone primary Part E verification for both owner margins."""

import csv
import json
from bisect import bisect_left
from collections import Counter
from datetime import date, timedelta
from math import sqrt
from os import environ
from pathlib import Path
from statistics import median

import numpy as np

P = Path(environ["C23_WORK"])
R = Path(__file__).resolve().parents[2]


def rows(p):
    with p.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


for margin in ["study", "study_one"]:
    C = P / margin
    v = np.load(C / "cases.npy", mmap_mode="r")
    cases = {tuple(key): set(v[i:j]) for key, i, j in json.loads((C / "cases.json").read_text())}
    counter = Counter()
    for meta in rows(C / "included.csv"):
        market = meta["market"]
        x = list(rows(P / f"bars/{market}.csv"))
        offset = int(float(meta["offset"]))
        c = np.array([float(r["close"]) for r in x])
        p = np.array([float(r["value"]) for r in x])
        days = [date.fromisoformat(r["date"]) for r in x]
        seg = [r["segment"] for r in x]
        sd = np.r_[
            np.full(60, np.nan),
            np.std(np.lib.stride_tricks.sliding_window_view(np.diff(p), 60), ddof=1, axis=1),
        ]
        sd[60:][np.array(seg[60:]) != np.array(seg[:-60])] = np.nan
        for side in [1, -1]:
            key = lambda name, arm: ("E", "21+", name, arm, side)
            entry = cases["B_bucket", "21+", "age", "once", side]
            for arm in ("with", "without"):
                assert cases[key("season_for", arm)] <= entry
            for i in entry:
                j = i - offset
                if j < 0 or j >= len(x):
                    continue
                d = days[j]
                wins = {}
                for h in (10, 20):
                    values = []
                    for year in range(days[0].year, d.year):
                        target = date(year, d.month, 1) + timedelta(days=d.day - 1)
                        t = bisect_left(days, target)
                        if t + h >= j or (days[t] - target).days > 7 or seg[t] != seg[t + h] or not sd[t] > 0:
                            continue
                        values.append(side * (p[t + h] - p[t]) / (sd[t] * sqrt(h)))
                    vote = None
                    if len(values) >= 10:
                        vote = 0
                        for direction in [-1, 1]:
                            if (
                                sum(z * direction > 0 for z in values) * 100 >= 65 * len(values)
                                and median(values) * direction >= 0.25
                            ):
                                vote = direction
                    wins[h] = vote
                wins[0] = None if None in wins.values() else int(np.sign(sum(wins.values())))
                for h, vote in wins.items():
                    for label, sign in [("for", 1), ("against", -1)]:
                        name = "season" + (str(h) if h else "") + "_" + label
                        assert (i in cases[key(name, "with")]) == (vote == sign), (market, d, name, vote)
                        assert (i in cases[key(name, "without")]) == (vote is not None and vote != sign), (
                            market,
                            d,
                            name,
                            vote,
                        )
                counter[(side, wins[0])] += 1
    print(margin, sum(counter.values()), dict(counter))
