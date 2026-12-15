"""Direct independent C05 E1 and E3 close-to-wire verification using local public histories.

Usage PYTHONPATH=<integrated> python wire.py CACHE/tl1-fixed-v2 REPLAY SNAPSHOTS
No network or private data. Receipts contain only checks, counts, field names and IDs.
"""

import datetime
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from scripts.freshness import is_session, symbol_calendar

tl, root, data = map(Path, sys.argv[1:])


def read(f):
    return json.loads(f.read_text())


doc = read(root / "trend-data/ta_summary.json")
lab = {r["asset"]: r for r in read(root / "trend-data/labels.json")["rows"]}
rows = {r["asset"]: r for r in doc["rows"]}
sums = Counter()
diff = defaultdict(list)


# Require a complete universe independent of the self-reported counts.
aliases = {
    "ASX200": "AS51",
    "N225": "NKY",
    "TAIEX": "TWSE",
    "GOLD_FUT": "GOLD",
    "SILVER_FUT": "SILVER",
    "EU10Y": "EUR10Y_AAA",
    "JP10Y": "JGB10Y",
    **{f"US{n}Y": f"UST{n}Y" for n in (2, 5, 10, 30)},
}
inventory = set(pd.read_csv(root / "local/coverage.csv").asset)
assert set(rows) == (set(lab) | {aliases.get(name, name) for name in inventory})
assert len(rows) == doc["n_rows"] == len(doc["rows"])
assert all(rows[aliases.get(name, name)]["technical_id"] == name for name in inventory)
assert set(doc["strength"]) == set("USD EUR JPY GBP AUD NZD CAD CHF NOK SEK CNH KRW SGD INR".split())
assert set(doc["breadth"]) == set("g10_fx asia_fx em_fx rates equities commodities".split())
assert all(set(r["windows"]) == {"5", "20", "60"} for r in doc["strength"].values())
assert all(
    r["as_of"] == doc["as_of"] for r in (*rows.values(), *doc["strength"].values(), *doc["breadth"].values())
)


def overlays():
    """Validate both quote signs and report clocks on the two separate data cuts."""
    cftc = read(data / "cftc-data/cftc.json")
    peers = read(data / "drivers-data/laggards.json")
    reports = {r["key"]: r for r in cftc["rows"]}
    compare = {r["key"]: r for r in peers["fx"]}
    direct = "BRENT COPPER DXY GOLD NATGAS NDX NKY RTY SILVER SPX VIX WTI".split()
    mapping = {a: (a, 1) for a in direct}
    mapping.update({a + "USD": (a, 1) for a in "AUD EUR GBP NZD".split()})
    mapping.update({"USD" + a: (a, -1) for a in "BRL CAD CHF JPY MXN ZAR".split()})
    mapping.update({f"UST{n}Y": (f"UST{n}", -1) for n in (2, 5, 10)})
    mapping.update(UST30Y=("ULTRA", -1), XAGUSD=("SILVER", 1), XAUUSD=("GOLD", 1))
    assert set(mapping) == {a for a, r in rows.items() if r["cftc"]}
    assert set(compare) == {a for a, r in rows.items() if r["laggard"]}
    for a, (contract, sign) in mapping.items():
        c = rows[a]["cftc"]
        raw = reports[contract]
        assert c["contract"] == contract and c["last_bar_date"] == c["report_date"] == raw["d"]
        assert c["as_of"] == cftc["meta"]["generated"]
        group = "lev" if raw["report"] == "tff" else "mm"
        assert c["group"] == group and c["net_z3y"] == raw["g"][group]["z3y"]
        assert c["quote_z3y"] == sign * c["net_z3y"]
    for a, raw in compare.items():
        peer = rows[a]["laggard"]
        obs = raw["h"][peer["horizon"]]
        assert peer["as_of"] == peers["built_at"]
        assert peer["quote_z"] == obs["z"] * (1 if a.startswith("USD") else -1)
        assert peer["last_bar_date"] == (obs.get("date") or raw["obs_date"])
        if peer["matched"]:
            assert peer["last_bar_date"] == rows[a]["last_bar_date"] and peer["sessions_behind"] == 0
    return dict(cftc=len(mapping), laggard=len(compare))


def ck(a, k, x, y):
    sums[k] += 1
    if x != y:
        diff[k].append(a)


def rank(x, minimum=252, window=1260):
    cur = x[-1] if len(x) else None
    pool = [i for i in x[-window - 1 : -1] if i is not None and math.isfinite(i)]
    size = len(pool)
    if size < minimum or cur is None or not math.isfinite(cur):
        return None, size
    return round(50 * sum(int(i < cur) + int(i <= cur) for i in pool) / size, 4), size


def age(x):
    groups = [(v, len(list(g))) for v, g in groupby(x) if v is not None]
    if not groups:
        return None
    tag, span = groups[-1]
    hist = [d for t, d in groups[1:-1] if t == tag] + [span]
    pct, n = rank(hist, 5, len(hist))
    return dict(days=span, pct=pct, n=n, left_censored=len(groups) == 1)


def load(k, r):
    """Read the two histories independently. Check the overlap, scale and splice date."""
    if r["origin"] is None:
        return
    base = root / "local/states" / (r["technical_id"] + ".csv")
    if r["origin"] != "tl1":
        tech = pd.read_csv(base, index_col="date", parse_dates=True)
        if r["origin"] == "technicals":
            return tech
    a = pd.read_csv(tl / (k + ".csv"), index_col="date", parse_dates=True, float_precision="round_trip")
    if r["origin"] == "technicals_then_tl1":
        i = tech.index.intersection(a.index)[:60]
        d = (tech.close.loc[i] / a.close.loc[i] - 1).abs()
        assert (
            len(i) >= 40
            and d.median() < 0.005
            and (a.index[0] - tech[tech.index < a.index[0]].index[-1]).days <= 7
        )
        a = pd.concat([tech[tech.index < a.index[0]], a])
    return a


def raw(f, cls):
    """Reconstruct the per-session state, coding labels by their distinct cases."""
    c = f.close.tolist()
    hi = f.high.astype(float).fillna(f.close).tolist()
    lo = f.low.astype(float).fillna(f.close).tolist()
    tn = [None] + [max(hi[i], c[i - 1]) - min(lo[i], c[i - 1]) for i in range(1, len(c))]
    tr = [None if i < 20 else sum(tn[i - 19 : i + 1]) / 20 for i in range(len(c))]
    er = []
    out = []
    prev = 0
    short = None

    def ma(t):
        return sum(c[i + 1 - t : i + 1]) / t

    for i in range(34, len(c)):
        cut = tr[i] * (0.5 if cls.endswith("_fx") else 0.25)
        spread = ma(5) - ma(35)
        if short is None:
            short = 1 if spread >= 0 else -1
        elif abs(spread) > cut:
            short = 1 if spread > 0 else -1
        if c[i] > max(hi[i - 5 : i]):
            prev = 2
        elif c[i] < min(lo[i - 5 : i]):
            prev = -2
        elif c[i] > ma(5) + cut:
            prev = 1
        elif c[i] < ma(5) - cut:
            prev = -1
        elif prev in (-2, 2) and (c[i] - ma(5)) * prev < 0:
            prev //= 2
        if i >= 60:
            denom = sum(abs(c[u] - c[u - 1]) for u in range(i - 59, i + 1))
            er.append(abs(c[i] - c[i - 60]) / denom if denom else 0)
        primary = None if i < 99 else (1 if ma(20) > ma(100) else -1 if ma(20) < ma(100) else 0)
        rel = prev * short
        momentum = prev > 0 if rel > 0 else str(rel)
        tag = None
        if primary is not None:
            if short == primary or not primary:
                tag = "trend" if rel >= 0 else "pullback"
                if rel < 0 and len(er) >= 120:
                    tag += str(er[-1] > statistics.median_high(er[-756:]))
            else:
                tag = "fade" if rel == -2 else "soft" if rel == -1 else "run"
        out.append((primary, short, prev, momentum, tag))
    return tr, out


def metrics(a, r, f, tr):
    c = f.close.tolist()
    delta = [v - u for u, v in zip(c, c[1:])]
    rsi = []
    if len(delta) >= 14:
        g = sum(max(0, x) for x in delta[:14]) / 14
        loss = sum(max(0, -x) for x in delta[:14]) / 14
        for i in range(13, len(delta)):
            if i != 13:
                g = (13 * g + max(0, delta[i])) / 14
                loss = (13 * loss + max(0, -delta[i])) / 14
            rsi.append(100 * g / (g + loss) if g + loss > 0 else 0.0)
    # Use exact integer moments for observations quoted in whole basis
    # points. The short-trend history above stays in native TL1 units.
    scale = 100 if r["origin"] == "tl1" else 1
    integer = [round(v * scale) for v in c]
    exact = (
        r["cls"] == "rates"
        and all(abs(i - q * scale) <= 1e-12 for i, q in zip(integer, c, strict=True))
        and f.high.isna().all()
        and f.low.isna().all()
    )
    steps = [x - y for x, y in zip(integer[1:], integer)] if exact else []
    rv = []
    deltas = delta if r["cls"] == "rates" else [v / abs(p) if p else math.nan for v, p in zip(delta, c)]
    for i in range(max(20, len(c) - 1261), len(c)):
        if exact:
            window = steps[i - 20 : i]
            total = sum(window)
            rv.append(sum((d * 20 - total) ** 2 for d in window))
        else:
            rv.append(float(np.std(deltas[i - 20 : i], ddof=1)))
    for typ, z in [("rv20", rv), ("rsi14", rsi)]:
        ck(a, typ, rank(z), (r[typ]["pct"], r[typ]["n"]))
    for period in [20, 100, 200]:
        ext = []
        for t in range(max(20, period - 1, len(c) - 1262), len(c)):
            if exact:
                trsum = sum(abs(v) for v in steps[t - 20 : t])
                total = sum(integer[t + 1 - period : t + 1])
                distance = integer[t] - Fraction(total, period)
                ext.append(float(20 * distance / trsum) if trsum else math.nan)
            else:
                mean = math.fsum(c[t + 1 - period : t + 1]) / period
                ext.append((c[t] - mean) / tr[t] if tr[t] else math.nan)
        fields = r["extension"][str(period)]
        ck(a, "ext" + str(period), rank(ext), (fields["pct"], fields["n"]))
        ck(a, "prior-ext" + str(period), rank(ext[:-1])[0], fields["prior_pct"])
        cur = round(ext[-1], 3) if len(ext) and math.isfinite(ext[-1]) else None
        ck(a, "ATR" + str(period), cur, fields["atr"])
    old = f.index[-1] - pd.Timedelta(weeks=52)
    expected = None
    if old >= f.index[0]:
        before = f.loc[old:].copy()
        using = not before.high.isna().any() and not before.low.isna().any()
        hi = before.high if using else before.close
        lo = before.low if using else before.close
        h = hi[hi.index > old].tolist()[::-1]
        lows = lo[lo.index > old].tolist()[::-1]
        scale = max(h) - min(lows)
        expected = dict(
            days_high=h.index(max(h)),
            days_low=lows.index(min(lows)),
            pct=round(100 * (c[-1] - min(lows)) / scale, 2) if scale else None,
            basis="high_low" if using else "close",
            new_high=bool(h[0] > hi.iloc[:-1].max()),
            new_low=bool(lows[0] < lo.iloc[:-1].min()),
        )
    ck(a, "range", expected, r["range52"])


def period(a, r, f, month):
    """Partition scheduled sessions in calendar order. Keep only complete periods."""
    cal = "FX" if r["cls"].endswith("_fx") else symbol_calendar(r["technical_id"], "technicals")
    idx = f.index[0].date()
    one = datetime.timedelta(days=1)
    anchor = idx.replace(day=1) if month else idx - datetime.timedelta(days=idx.weekday())
    prior = f.index[-1].date()
    groups = defaultdict(list)
    while anchor <= prior + datetime.timedelta(days=32):
        if is_session(cal, anchor):
            key = anchor.replace(day=1) if month else anchor - datetime.timedelta(days=anchor.weekday())
            groups[key].append(anchor)
        anchor += one
    obs = set(f.index.date)
    full = []
    due = None
    for _, dates in groups.items():
        if dates[-1] > prior:
            continue
        due = dates[-1]
        if not set(dates).issubset(obs):
            continue
        t = f.reindex(pd.to_datetime(dates))
        ranged = t.high.count() == len(t) and t.low.count() == len(t)
        full.append(
            [dates[-1], t.close.iloc[-1], t.high.max() if ranged else None, t.low.min() if ranged else None]
        )
    label = "monthly" if month else "weekly"
    expected = None
    if len(full) >= 35 and full[-1][0] == due:
        aux = pd.DataFrame(full, columns=["date", "close", "high", "low"])
        expected = raw(aux, r["cls"])[1][-1][1]
    ck(a, label, expected, r["agreement"][label])
    ck(a, label + "-periods", len(full), r["agreement"][label + "_coverage"]["periods"])


stats = {}
frames = {}
for a, r in rows.items():
    if r["cls"] == "ratio":
        continue
    f = load(a, r)
    if f is None:
        continue
    frames[a] = f
    assert not f.empty and f.index.is_monotonic_increasing and f.index.is_unique
    ck(a, "last", f.index[-1].date().isoformat(), r["last_bar_date"])
    ck(a, "size", len(f), r["bars"])
    if a in lab:
        for key in ["primary", "short", "mom_state", "momentum", "read", "sessions_behind"]:
            ck(a, "label-" + key, lab[a][key], r[key])
    tr, out = raw(f, r["cls"])
    metrics(a, r, f, tr)
    for monthly in [True, False]:
        period(a, r, f, monthly)
    if not out:
        continue
    ck(a, "short", out[-1][1], r["agreement"]["daily"])
    aliases = ["primary", "short", "mom_state", "momentum", "read"]
    for i, k in enumerate(aliases):
        ck(a, "age-" + k, age([z[i] for z in out]), r["ages"][k])
    stats[a] = dict(zip(f.index.date[34:], out))
totals_e1 = sum(sums.values())
# Strength windows with explicit bilateral direction, no pandas align().
startday = datetime.datetime.fromisoformat(doc["as_of"]).astimezone(ZoneInfo("America/New_York"))
day = startday.date() - datetime.timedelta(days=int(startday.hour < 17))
calendar = []
while len(calendar) < 1262:
    if day.weekday() < 5 and (day.month, day.day) not in [(1, 1), (12, 25)]:
        calendar.append(day)
    day -= datetime.timedelta(days=1)
closes = {
    a: dict(zip(f.index.date, f.close.tolist()))
    for a, f in frames.items()
    if rows[a]["cls"].endswith("_fx") and len(a) == 6
}
for c, record in doc["strength"].items():
    possible = sorted(
        a for a in rows if len(a) == 6 and rows[a]["cls"].endswith("_fx") and c in (a[:3], a[3:])
    )
    ck(c, "FX possible", len({a.replace(c, "") for a in possible}), record["n_pairs"])
    for h, window in record["windows"].items():
        u = int(h)
        peers = {}
        for a in possible:
            if a not in closes or rows[a]["sessions_behind"] != 0:
                continue
            if calendar[0] in closes[a] and calendar[u] in closes[a]:
                peers.setdefault(a.replace(c, ""), a)
        used = sorted(peers.values())
        assert len(used) == window["n"]
        ck(c + h, "FX used", used, window["pairs"])
        if not used:
            continue
        ret = []
        for lag in range(505):
            low, high = calendar[lag + u], calendar[lag]
            vals = [
                math.log(closes[a][high] / closes[a][low]) * (100 if a.startswith(c) else -100)
                for a in used
                if high in closes[a] and low in closes[a]
            ]
            if not lag:
                ck(
                    c + h,
                    "FX stronger",
                    round(100 * sum(v > 0 for v in vals) / len(vals), 2),
                    window["stronger_pct"],
                )
            if len(vals) == len(used):
                ret.append(statistics.mean(vals))
        ck(c + h, "FX aggregate", round(ret[0], 6), window["log_pct"])
        ck(c + h, "FX count", len(ret) - 1, window["n2y"])
        z = (ret[0] - statistics.mean(ret[1:])) / statistics.stdev(ret[1:]) if len(ret) > 126 else None
        ck(c + h, "FX z", round(z, 4) if z is not None else None, window["z2y"])
        ck(c + h, "FX start", calendar[u].isoformat(), window["start"])
# Breadth with an independent scalar denominator and prior calendar.
for cls, b in doc["breadth"].items():
    roster = [a for a, r in rows.items() if r["cls"] == cls and a != "US2Y30Y"]
    eligible = [a for a in roster if a in stats]
    fx = cls.endswith("_fx")
    endpoint = max(t for a in roster if a in frames for t in frames[a].index.date)
    origin = [
        a
        for a in eligible
        if rows[a]["last_bar_date"] == endpoint.isoformat() and rows[a]["sessions_behind"] == 0
    ]
    ck(cls, "n_members", len(roster), b["n_members"])
    ck(cls, "n_fresh", len(origin), b["n_fresh"])
    days = (
        calendar
        if fx
        else sorted(set(t for a in eligible for t in frames[a].index.date), reverse=True)[:1262]
    )
    ck(cls, "endpoint", endpoint.isoformat(), b["last_bar_date"])
    for gap, field in [(1, "prior_date"), (5, "date_1w"), (20, "date_1m")]:
        ck(cls, field, days[gap].isoformat(), b[field])
    hists = {}
    for a in eligible:
        cal = "FX" if fx else symbol_calendar(rows[a]["technical_id"], "technicals")
        original = stats[a]

        def prevday(dt):
            t = dt - datetime.timedelta(days=1)
            while not is_session(cal, t):
                t -= datetime.timedelta(days=1)
            return t

        dates = list(original)
        signals = {}
        for index, t in enumerate(dates):
            p, s, m, _, _ = original[t]
            count = None
            if index > 0 and dates[index - 1] == prevday(t) and is_session(cal, t):
                prev = dates[index - 1]
                begin = prev < t - datetime.timedelta(days=t.weekday())
                if begin or signals[prev][2] is not None:
                    count = int((not begin and signals[prev][2]) or (m != original[prev][2] and m == -2 * s))
            signals[t] = (int(p > 0) if p is not None else None, int(s > 0), count)
        hists[a] = signals
    for ix, f in enumerate(["primary_up", "short_up", "turned_week"]):
        field = b[f]

        def panel(j, allowed):
            return {
                a: hists[a][days[j]][ix]
                for a in allowed
                if days[j] in hists[a] and hists[a][days[j]][ix] is not None
            }

        today = panel(0, origin)
        ck(cls + f, "numerator", sum(today.values()), field["n_turned" if ix == 2 else "n_up"])
        ck(cls + f, "denominator", len(today), field["n"])
        assert field["share_pct"] == (round(100 * sum(today.values()) / len(today), 2) if today else None)
        assert field["partial"] == (len(today) < len(roster))
        for h, depth in [(5, "1w"), (20, "1m")]:
            older = panel(h, today)
            ck(cls + f, "matched n_" + depth, len(older), field["n_" + depth])
            change = 100 * sum(today[a] - older[a] for a in older) / len(older) if older else None
            ck(
                cls + f,
                "matched diff_" + depth,
                round(change, 2) if older else None,
                field["delta_" + depth + "_pp"],
            )
        for j, prefix in [(0, ""), (1, "prior_")]:
            ref = today if not j else panel(1, eligible)
            summ = []
            for histday in days[j + 1 : j + 1261]:
                if ix == 2 and histday.weekday() != days[j].weekday():
                    continue
                sample = [hists[a][histday][ix] for a in ref if histday in hists[a]]
                if len(sample) == len(ref) and None not in sample:
                    summ.append(sum(sample))
            rank_, n = rank(summ + [sum(ref.values())], 52 if ix == 2 else 252)
            ck(cls + f, prefix + "pct5y", rank_, field[prefix + "pct5y"])
            ck(cls + f, prefix + "n5y", n, field[prefix + "n5y"])
print(
    json.dumps(
        dict(
            checks=sums,
            overlay_rows=overlays(),
            technical_ids=len(inventory),
            errors=diff,
            total=sum(sums.values()),
            e1=totals_e1,
            e3=sum(sums.values()) - totals_e1,
            as_of=doc["as_of"],
        ),
        indent=2,
    ),
    flush=True,
)
assert not diff, "wire disagreement"
