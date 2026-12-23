"""Daily Trend attention from this build's completed TL1 observations.

The stored TM1 board runs separately. Replay its state rules on the public
TL1 inputs at this cutoff, always identifying the basis, including futures
instead of ETF proxies. Rates in TL1 point up with yields. In TM1 they point
up with bonds. Never substitute this replay for a stored TM1 observation.
"""
from collections import Counter
from datetime import date, datetime, timedelta
import math

import numpy as np
import pandas as pd

from attention.score import expires_at, percentile, place, report, score
from scripts.freshness import is_session, lag, prior_close
from . import ratio_rows, ta_metrics, ta_summary, trendlabels as tl

NATIVE = {a["id"]: a for a in tl.ASSETS}
TM1 = NATIVE.keys() - {"DXY", "USDMXN", "USDBRL", "USDZAR"}
DIR = {-1: "down", 0: "flat", 1: "up"}


def tm1_ensemble(bars, rates=False):
    """C05 public replay of _shared/trend.ts. Equal weight by family, ties carry channels."""
    c = pd.Series([b[1] for b in bars], index=[b[0] for b in bars], dtype=float)
    if not rates and (c <= 0).any():
        return {}
    z = -100 * c if rates else np.log(c)
    ma = 0
    for fast, slow in ((10, 50), (20, 100), (50, 200)):
        gap = z.rolling(fast).mean() - z.rolling(slow).mean()
        ma += np.sign(gap.mask(gap.abs() <= 1e-9, 0))
    mom = sum(np.sign(z.diff(n)) for n in (21, 63, 126, 252))
    channel = 0
    for n in (20, 55, 120, 250):
        prior = z.shift().rolling(n)
        side = np.select([z > prior.max(), z < prior.min()], [1., -1.], np.nan)
        channel += pd.Series(side, index=c.index).ffill().fillna(0)
    # Integer votes put mathematical ties at the same midrank.
    return ((4 * ma + 3 * mom + 3 * channel) / 36).dropna().to_dict()


def _state(x):
    return ("STRONG_UP" if x >= .67 else "UP" if x >= .33 else "NEUTRAL" if x > -.33
            else "DOWN" if x > -.67 else "STRONG_DOWN")


def _strength(h):
    return h["short"] * abs(h["spread_atr"]) if h["spread_atr"] is not None else None


# C13 screens these same native distances before replaying the measurement.
DISTANCES = {
    "short": _strength,
    "primary": lambda h: (h["ma20"] - h["ma100"]) / h["atr"] if h["atr"] and h["ma100"] is not None else None,
    "momentum": lambda h: (h["level"] - h["ma5"]) / h["atr"] if h["atr"] else None,
    "vix": lambda h: h["level"],
}


def _turn(a, b):
    return a is not None and b is not None and b["mom"] == -2 * b["short"] and a["mom"] != b["mom"]


def _rare_turn(slots):
    """Fresh turn against aligned trends with top-decile absolute strength."""
    prev, last = slots[-2:]
    if not _turn(prev, last) or last["short"] != last["primary"] or _strength(last) is None:
        return None
    strength = abs(_strength(last))
    prior = [abs(_strength(h)) for h in slots[:-1] if h and _strength(h) is not None]
    if len(prior) < 252 or percentile(prior, strength) < 90:
        return None
    pairs = [(a, b) for a, b in zip(slots, slots[1:-1])
             if a and b and b["primary"] is not None and _strength(b) is not None]
    hits = sum(_turn(a, b) and b["short"] == b["primary"] and abs(_strength(b)) >= strength
               for a, b in pairs)
    if pairs and hits / len(pairs) <= .02:
        return dict(hits=hits, n=len(pairs))


def _expected(asset, stamp):
    if asset in ratio_rows.SPECS:
        return ratio_rows._due(ratio_rows.SPECS[asset], stamp)
    return tl.expected_session(NATIVE[asset], stamp)


def _expiry(asset, cutoff):
    """First second the expected session advances, including venue holidays and DST."""
    stamp = cutoff.replace(second=0, microsecond=0)
    due = _expected(asset, stamp)
    return expires_at(stamp, stamp + timedelta(days=32), lambda t: _expected(asset, t) == due).isoformat()


def _scan(row, bars, cutoff):
    asset, cls = row["asset"], row["cls"]
    day = date.fromisoformat(row["last_date"])
    cal = ratio_rows.SPECS[asset].calendar if cls == "ratio" else ta_metrics.calendar_for(asset)
    due = _expected(asset, cutoff)
    # TL1 permits a thin-market fallback before the FX cut. Keep its label
    # intact, but never rank a partial close against NY 17:00 observations.
    if (day > due or not is_session(cal, day) or datetime.fromisoformat(row["as_of"]) != cutoff
            or (row.get("note") or "").startswith("thin FX,")):
        return None

    bars = [b for b in bars if b[0] <= day]
    if (not bars or bars[-1][0] != day or any(a[0] >= b[0] for a, b in zip(bars, bars[1:]))
            or not all(math.isfinite(b[1]) for b in bars)):
        return None
    hist = {h["date"]: h for h in tl.compute(row, bars)[0]}
    if len(hist) < 61:
        return None
    # Retain empty exchange sessions. Yesterday's state and the 5/21-session
    # changes must never bridge a missing endpoint.
    dates = [day]
    while len(dates) <= 1260 and dates[-1] > bars[0][0]:
        dates.append(prior_close(dates[-1], cal, "daily"))
    dates.reverse()
    slots = [hist.get(d) for d in dates]
    prev, last = slots[-2:]
    if (last["primary"] is None or last["mom"] != row["mom_state"]
            or tl.mom_label(last["short"], last["mom"]) != row["momentum"]
            or DIR[last["primary"]].title() != row["primary"] or "Trend " + DIR[last["short"]] != row["short"]):
        return None
    age = max(row["sessions_behind"], lag(cal, day, due))
    tm = tm1_ensemble(bars, cls == "rates") if asset in TM1 and prev else {}
    return _measurements(row, dates, slots, tm, cutoff.date(), age, due)


def _measurements(row, dates, slots, tm, as_of, age, due, eligible=None):
    """Score a completed TL1 prefix. Explicit transitions always qualify for scoring."""
    asset, cls = row["asset"], row["cls"]
    day = dates[-1]
    prev, last = slots[-2:]
    extra = dict(instrument=asset, cls=cls, expected=due.isoformat())
    events, candidates = [], []

    def measure(metric, label, event=""):
        if not event and eligible is not None and metric not in eligible:
            return
        function = DISTANCES[metric] if metric != "tm1" else lambda h: tm.get(h["date"])
        name = asset + (" yield" if cls == "rates" and metric != "tm1" else "")
        series = [(d, function(h) if h else None) for d, h in zip(dates, slots)]
        value = series[-1][1]
        candidate = score(value, series[:-1], tab="trend", item_id=asset, label=f"{name} · {label}",
                          obs_date=day, as_of=as_of, age=age, stale=bool(age or row["stale"]),
                          x={"metric": metric}, min_n=60 if event and metric != "vix" else 252, flip=bool(event))
        if candidate and candidate["signal"]:
            if metric in {"primary", "short", "momentum"}:
                candidate["x"]["atr_units"] = round(value, 3)
                candidate["reason"] = f'{value:+.2f} ATR, {candidate["reason"]}'
            candidates.append(candidate)
            if event:
                events.append(event)

    flips = {}
    if prev:
        for field, title in (("short", "5/35"), ("primary", "20/100")):
            a, b = prev[field], last[field]
            if a is not None and a != b:
                flips[field] = f"{title} {DIR[a]} → {DIR[b]}"
        if _turn(prev, last):
            flips["mom"] = f'Momentum turned {DIR[-last["short"]]} against the short trend'
        elif prev["mom"] * last["mom"] < 0:
            flips["mom"] = f'Momentum flipped {DIR[tl.sign(last["mom"])]}'
        elif prev["mom"] != last["mom"] and tl.mom_label(prev["short"], prev["mom"]) != row["momentum"]:
            flips["mom"] = row["momentum"]

    if asset == "VIX":  # This row is percentile only. No VIX level or ATR distance.
        measure("vix", "close rank", ", ".join(flips.values()))
    else:
        measure("short", "5/35 strength", flips.get("short"))
        measure("primary", "MA20−MA100", flips.get("primary"))
        measure("momentum", "momentum vs MA5", flips.get("mom"))
        combo = _rare_turn(slots)
        if combo:
            extra["rare_turn"] = combo
            events.append(f'{combo["hits"]}/{combo["n"]} prior sessions with a turn against trends this strong')

    if asset in TM1 and prev:
        if dates[-2] in tm and day in tm:
            old, new = _state(tm[dates[-2]]), _state(tm[day])
            basis = {"commodities": "futures", "rates": "yields, bond direction", "fx": "NY roll"}.get(cls, "index")
            extra["tm1"] = dict(previous=old, state=new, basis="TL1 " + basis)
            if old != new:
                measure("tm1", "TM1 ensemble",
                        f"TM1 replay (TL1 {basis}) {old} → {new}")
    if not candidates:
        return None
    best = max(candidates, key=lambda r: r["score"])
    if best["signal"] == "FLIP":
        # Sign the transition in the outcome quote. A TM1 bond upgrade
        # points to a lower yield. VIX bundles potentially conflicting flips.
        metric = best["x"]["metric"]
        if metric == "tm1":
            extra["direction"] = tl.sign(tm[day] - tm[dates[-2]]) * (-1 if cls == "rates" else 1)
        elif metric == "vix":
            extra["direction"] = 0
        else:
            field = "mom" if metric == "momentum" else metric
            extra["direction"] = tl.sign(last[field] - prev[field])
    if row.get("note") == tl.PROVISIONAL:
        events.append("Provisional hourly close")
    best["reason"] = ". ".join([*events, best["reason"]])
    best["x"].update(extra)
    return best


def build(labels, native, panel=None):
    """One strongest measurement per asset. Count qualifying markets before truncation."""
    cutoff = datetime.fromisoformat(labels["generated_utc"])
    rows = []
    for row in labels["rows"]:
        asset = row["asset"]
        bars = native.get(asset)
        if row["cls"] == "ratio" and panel and asset in panel.frames:
            bars = ta_metrics.tl_bars(panel.frames[asset])
        if bars:
            result = _scan(row, bars, cutoff)
            if result:
                # The desk list needs the side of the ratios, which no other tab carries.
                result["x"]["place"] = place((b[0], b[1]) for b in bars if str(b[0]) <= row["last_date"])
                rows.append(result)
    classes = Counter(r["x"]["cls"] for r in rows)
    doc = report(rows, labels["run_date"], built_at=labels["generated_utc"],
                 class_counts=dict(classes), n_stale=sum(r["stale"] for r in rows))
    for row in doc["rows"] + doc.get("extra_changes", []):
        row["x"]["stale_after"] = _expiry(row["id"], cutoff)
    ta_summary.guard(doc)
    return doc
