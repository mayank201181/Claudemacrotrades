"""Do not import study code. Compare the card overlay against the raw dated public inputs."""

import csv
import json
import math
from collections import Counter, defaultdict
from datetime import date
from os import environ
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(environ["C23_WORK"])


def read(path):
    with path.open() as f:
        for row in csv.DictReader(f):
            yield row


d = json.loads((ROOT / "today.json").read_text())
meta = {r["market"]: r for r in read(ROOT / "data_sources.csv") if r["status"] in ("use", "range_only")}
cftc = {r["market"]: r for r in read(ROOT / "cftc_sources.csv")}
open_stays = {m: defaultdict(list) for m in (0.5, 1)}
counts = Counter()
for m, path in ((0.5, ROOT), (1, ROOT / "one_atr")):
    for r in read(path / "stays.csv"):
        if r["L"] == "252" and (r["end_type"] == "open" or r["confirmed_on"] > "2026-12-16"):
            open_stays[m][r["market"]].append(r)
priority = {"ASIA": 0, "EUROPE": 1, "US": 2, "FX": 3}
close_dates = {}
for m in meta:
    close_dates[m] = [
        (r["date"], r["clock"]) for r in read(WORK / "bars" / (m + ".csv")) if r["date"] >= "2026-12-16"
    ]


def eq(a, b, n):
    if isinstance(b, float) and math.isnan(b):
        b = None
    assert (
        isinstance(b, float) and a is not None and math.isclose(a, b, abs_tol=1e-8, rel_tol=1e-8)
    ) or a == b, (a, b, n)


def summarize(got, values, n):
    eq(got["n"], len(values), n + " n")
    eq(got["up"], sum(x > 0 for x in values), n + " up")
    eq(got["down"], sum(x < 0 for x in values), n + " down")
    eq(got["median"], float(np.median(values)) if values else None, n + " median")


def live(mkey, k, day):
    ss = [
        s
        for s in open_stays[mkey][k]
        if s["start"] <= day and (not s["confirmed_on"] or s["confirmed_on"] > day)
    ]
    if not ss:
        return None
    return max(ss, key=lambda s: (s["last_inside"] == day, s["start"]))


for r in d["markets"]:
    m = r["market"]
    bars = list(read(WORK / "bars" / (m + ".csv")))
    c = np.array([float(x["close"]) for x in bars])
    v = np.array([float(x["value"]) if x["value"] else np.nan for x in bars])
    days = [x["date"] for x in bars]
    dates = np.array([date.fromisoformat(x).toordinal() for x in days])
    seg = np.array([x["segment"] for x in bars])
    q = len(v) - 1
    sd = np.full(q + 1, np.nan)
    sd[60:] = np.lib.stride_tricks.sliding_window_view(np.diff(v), 60).std(axis=1, ddof=1)
    sd[60:][seg[60:] != seg[:-60]] = np.nan
    for h in (10, 20):
        values = []
        for yy in range(int(days[0][:4]) - 1, 2026):
            target = date(yy, 12, 24).toordinal()
            i = np.searchsorted(dates, target)
            if dates[i] - target > 7 or i + h >= q or seg[i + h] != seg[i] or not sd[i] > 0:
                continue
            result = v[i + h] - v[i]
            if np.isfinite(result):
                values.append(result / sd[i] / math.sqrt(h))
        got = r["seasonality"][str(h)]
        summarize(got, values, m + " seasonal " + str(h))
        md = float(np.median(values)) if values else 0.0
        direction = None
        if len(values) >= 10:
            if md >= 0.25 and sum(x > 0 for x in values) >= 0.65 * len(values):
                direction = "up"
            elif md <= -0.25 and sum(x < 0 for x in values) >= 0.65 * len(values):
                direction = "down"
        eq(got["direction"], direction, m + " seasonal direction")
        counts["seasonal_windows"] += 1
        counts["calendar_years"] += len(values)
    query = c[-120:]
    target = query - query.mean()
    matrix = np.lib.stride_tricks.sliding_window_view(c, 120)
    candidate = matrix - matrix.mean(axis=1, keepdims=True)
    corr = (candidate @ target) / (np.linalg.norm(candidate, axis=1) * np.linalg.norm(target))
    order = np.argsort(-corr[: q - 179 - 119], kind="stable") + 119
    selected = []
    for j in order:
        if (
            j + 60 >= q - 119
            or not sd[j] > 0
            or seg[j - 119] != seg[j + 60]
            or not np.isfinite(v[j : j + 61]).all()
            or any(abs(j - k) < 180 for k in selected)
        ):
            continue
        selected.append(j)
        if len(selected) == 5:
            break
    expected = [days[j] for j in selected]
    a = r["analogs"]
    eq(a["dates"], expected, m + " analog dates")
    values = [(v[j + 60] - v[j]) / sd[j] / math.sqrt(60) for j in selected]
    summarize(a, values, m + " analog")
    eq(
        a["outcomes"],
        ["up" if x > 0 else "down" if x < 0 else "flat" for x in values],
        m + " analog outcomes",
    )
    counts["analogs"] += len(values)
    changes = np.diff(v)
    sd20 = np.lib.stride_tricks.sliding_window_view(changes, 20).std(axis=1, ddof=1)
    eq(r["volatility"]["vol_ratio"], sd20[-1] / np.median(sd20[-253:-1]), m + " vol ratio")
    eq(
        r["momentum"]["ma_gap"],
        (np.mean(c[-20:]) - np.mean(c[-100:])) / np.std(np.diff(c[-61:]), ddof=1) / math.sqrt(20),
        m + " MA",
    )
    eq(
        r["momentum"]["momentum_change"],
        ((v[-1] - v[-21]) - (v[-6] - v[-26])) / sd[-1] / math.sqrt(20),
        m + " momentum",
    )
    cc = r["cftc"]
    if cc["contract"]:
        s = cftc[m]
        eq(cc["contract"], s["contract"], m + " contract")
        if cc["position_date"] is not None:
            assert cc["position_date"] <= cc["release"] <= days[-1]
            assert int(s["rankable"]) > 0
            counts["CFTC_rankable"] += 1
        else:
            assert int(s["rankable"]) == 0 and cc["rank"] is None
        assert cc["rank"] is None or 0 <= cc["rank"] <= 100
        counts["CFTC_contracts"] += 1
    for margin, panel in ((0.5, r), (1, r["one_margin"])):
        spell = live(margin, m, days[-1])
        width = None
        if spell:
            a = days.index(spell["start"])
            if q - a >= 19:
                first = np.ptp(c[a : a + 10])
                if first > 0:
                    width = np.ptp(c[-10:]) / first
        eq(panel["volatility"]["width_ratio"], width, m + " width " + str(margin))
        related = panel["related"]
        eq(related["group"], meta[m]["group"], m + " group")
        at = priority[bars[-1]["clock"]]
        ids = {}
        eligible = []
        for p in meta:
            if p == m or meta[p]["group"] != meta[m]["group"]:
                continue
            known = [
                (day, k)
                for day, k in close_dates[p]
                if day < days[-1] or priority[k] < at or priority[k] == at == 3
            ]
            if not known:
                continue
            stamp = known[-1][0]
            if dates[-1] - date.fromisoformat(stamp).toordinal() > 4:
                continue
            eligible.append(p)
            live_peer = live(margin, p, stamp)
            if live_peer:
                ids[p] = (stamp, live_peer["side"])
        eq(related["observed"], len(eligible), m + " peer observability")
        actual = {s["market"]: (s["date"], s["side"]) for s in related["markets"]}
        eq(actual, ids, m + " peers")
        counts["peers"] += len(ids)
        counts["peer_windows"] += 1
    counts["cards"] += 1
print("Verified independent overlay", dict(counts))
