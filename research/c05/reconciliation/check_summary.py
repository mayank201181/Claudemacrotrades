"""Offline E1 replay against the assembled job and a fresh technicals comparison build.

Run with the integrated checkout on PYTHONPATH, after ../verify_pipeline.py.
Only check counts and instrument identifiers are emitted. No network calls.
"""
import argparse
import datetime as dt
import json
import tempfile
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace

import numpy as np
import pandas as pd

from scripts import freshness
from scripts.trendlabels import ta_sources, ta_summary, trendlabels as tl
from technicals import indicator_publish, indicators
from tl1_check import description


def read(path):
    return json.loads(path.read_bytes())


def panel(cache, data, demo):
    doc = read(data/"trend-data/labels.json")
    overlay = ta_sources.overlays(doc["generated_utc"], data)
    overlay["technical"] = read(demo/"technicals-data/ta_comparisons.json")
    raw, rows = {}, []
    for a in tl.ASSETS:
        name = a["id"]
        f = pd.read_csv(cache/"tl1"/(name+".csv"), parse_dates=["date"], index_col="date", float_precision="round_trip")
        bars = [(d.date(), c, h if pd.notna(h) else None, l if pd.notna(l) else None)
                for d, c, h, l in zip(f.index, f.close, f.high, f.low, strict=True)]
        raw[name] = bars
        meta = next(x for x in doc["rows"] if x["asset"] == name)
        rows.append(tl.make_row(a, bars, meta["source"], meta.get("note"), dt.datetime.fromisoformat(doc["generated_utc"])))
    doc = dict(doc, rows=rows, n_rows=len(rows), n_stale=sum(r["stale"] for r in rows), reversals=tl.reversals(rows))
    doc.pop("public", None)
    tech = ta_sources.histories(demo/"local", doc["generated_utc"], set(raw), live=False)
    return ta_summary.Panel.from_inputs(doc, raw, tech, overlay), tech


def rank(values, n=1260, minimum=252):
    if not len(values):
        return None, 0
    history = np.sort(np.array(values[-n-1:-1]))
    history = history[np.isfinite(history)]
    if len(history) < minimum or not np.isfinite(values[-1]):
        return None, len(history)
    left, right = [history.searchsorted(values[-1], side) for side in ("left", "right")]
    return round(float(50*(left+right)/len(history)), 4), len(history)


def metrics(f, bp):
    c, h, l = [f[k].to_numpy(dtype=float) for k in ("close", "high", "low")]
    h, l = np.where(np.isfinite(h), h, c), np.where(np.isfinite(l), l, c)
    delta = np.diff(c)
    tr = np.maximum(h[1:], c[:-1])-np.minimum(l[1:], c[:-1])
    returns = delta if bp else delta/np.where(c[:-1] != 0, abs(c[:-1]), np.nan)
    rsi = []
    if len(c) > 14:
        up = fmean(max(v, 0) for v in delta[:14])
        dn = fmean(max(-v, 0) for v in delta[:14])
        for i in range(14, len(c)):
            if i > 14:
                change = delta[i-1]
                up = up*(13/14) + max(0, change)/14
                dn = dn*(13/14) + max(0, -change)/14
            rsi.append(100*up/(up+dn) if up+dn else 0)  # A51's flat convention
    rv, ext = [], {k: [] for k in (20, 100, 200)}
    for i in range(max(20, len(c)-1262), len(c)):
        rv.append(np.std(returns[i-20:i], ddof=1))
        atr = fmean(tr[i-20:i])
        for size in ext:
            if i+1 >= size:
                ext[size].append((c[i]-fmean(c[i+1-size:i+1]))/atr if atr else np.nan)
    out = {"rsi14": rank(rsi), "rv20": rank(rv)}
    for size, values in ext.items():
        current = values[-1] if values and np.isfinite(values[-1]) else None
        out[str(size)] = rank(values)
        out[str(size)+"_atr"] = round(float(current), 3) if current is not None else None
        out[str(size)+"_prev"] = rank(values[:-1])[0]
    return out


def age(y):
    x = [v for v in y if v is not None]
    if not x:
        return None
    edges = [0]+[i for i in range(1, len(x)) if x[i] != x[i-1]]+[len(x)]
    prior = [b-a for a, b in zip(edges[1:-2], edges[2:-1]) if x[a] == x[-1]]
    days = edges[-1]-edges[-2]
    pct, n = rank(prior+[days], len(prior), 5)
    return dict(days=days, pct=pct, n=n, left_censored=len(edges) == 2)


def year_range(f):
    begin = f.index[-1]-pd.Timedelta(weeks=52)
    strip = f[f.index >= begin]
    if f.index[0] > begin or len(strip) < 2:
        return None
    basis = "close" if strip[["low", "high"]].isna().any().any() else "high_low"
    hx, lx = [strip[k if basis == "high_low" else "close"] for k in ("high", "low")]
    i = int(strip.index[0] == begin)
    hi, lo = float(hx.iloc[i:].max()), float(lx.iloc[i:].min())
    pct = round(float(100*(strip.iloc[-1].close-lo)/(hi-lo)), 2) if hi > lo else None
    return dict(pct=pct, basis=basis, days_high=list(hx.iloc[i:][::-1]).index(hi),
                days_low=list(lx.iloc[i:][::-1]).index(lo),
                new_high=bool(hx.iloc[-1] > max(hx.iloc[:-1])), new_low=bool(lx.iloc[-1] < min(lx.iloc[:-1])))


def horizon(frame, market, weekly):
    """Manual calendar grouping. Do not use the period builder or TL1 compute."""
    observations = {d.date(): (h, l, c) for d, h, l, c in zip(frame.index, frame.high, frame.low, frame.close)}
    start, end = min(observations), max(observations)
    days = (start + dt.timedelta(days=i) for i in range(-31, (end-start).days+33))
    periods, due = [], None
    key = (lambda d: d.isocalendar()[:2]) if weekly else (lambda d: (d.year, d.month))
    for _, dates in groupby(days, key):
        expected = [d for d in dates if freshness.is_session(market, d)]
        if not expected or expected[-1] > end:
            continue
        due = expected[-1]
        if any(d not in observations for d in expected):
            continue
        values = [observations[d] for d in expected]
        last = values[-1][-1]
        ranged = all(np.isfinite(h) and np.isfinite(l) and h >= c >= l for h, l, c in values)
        hi = max(h for h, l, c in values) if ranged else last
        lo = min(l for h, l, c in values) if ranged else last
        periods.append((due, hi, lo, last))
    if len(periods) < 35 or periods[-1][0] != due:
        return None
    c, tr, side = [], [], None
    for _, h, l, close in periods:
        if c:
            tr.append(max(h, c[-1])-min(l, c[-1]))
        c.append(close)
        if len(c) >= 35:
            difference = sum(c[-5:])/5-sum(c[-35:])/35
            band = sum(tr[-20:])/20*(0.5 if market == "FX" else 0.25)
            if not side or abs(difference) > band:
                side = 1 if difference >= 0 else -1
    return side


def votes(frame):
    # Re-evaluate a truncated A51 tape at each endpoint. This detects look-ahead
    # or stale carry in lagged votes calculated from one full tape.
    snap = indicators.latest(frame, "D")
    cells = {s["id"]: {"D": indicator_publish.pack_cell(s, snap[s["id"]])} for s in indicators.CATALOG}
    side = indicator_publish.confluence(cells, "D")
    return side["net"] if side["available"] else None, {k for k, v in cells.items() if v["D"][2]}


def run(cache, data, demo, out):
    p, tech = panel(cache, data, demo)
    doc = ta_summary.build(p)
    ta_summary.guard(doc)
    text = ta_summary.text(doc)
    assert len(text.encode()) < 12000
    with tempfile.TemporaryDirectory() as tmp:
        ta_summary.write(Path(tmp), p, doc, text)
        assert read(Path(tmp)/"ta_summary.json") == doc
    problems, attempts = defaultdict(list), defaultdict(int)

    def match(k, a, b):
        attempts[k] += 1
        if a != b:
            problems[k].append(name)

    byid = {r["asset"]: r for r in p.labels["rows"]}
    for r in doc["rows"]:
        name, key = r["asset"], r["technical_id"]
        if name in byid:
            for k in ("primary", "short", "momentum", "mom_state", "read"):
                match("label_"+k, r[k], byid[name][k])
            match("label_short_days", r["ages"]["short"]["days"], byid[name]["short_days"])
        if name not in p.frames or p.frames[name].empty:
            continue
        f = p.frames[name]
        target = metrics(f, r["cls"] == "rates")
        for k in ("20", "100", "200", "rsi14", "rv20"):
            m = r["extension"][k] if k.isdigit() else r[k]
            match(k+" rank", (m["pct"], m["n"]), target[k])
            if k.isdigit():
                match(k+" ATR", m["atr"], target[k+"_atr"])
                match(k+" prior rank", m["prior_pct"], target[k+"_prev"])
        match("year_range", r["range52"], year_range(f))
        market = "FX" if r["cls"].endswith("_fx") else freshness.symbol_calendar(key, "technicals")
        for field in ("weekly", "monthly"):
            match(field, r["agreement"][field], horizon(f, market, field == "weekly"))
        history = p.states[name]
        if history:
            for k, c in (("primary", "primary"), ("short", "short"), ("mom_state", "mom")):
                match(k+" age", r["ages"][k], age([x[c] for x in history]))
            turns, tags = [], []
            for x in history:
                s = SimpleNamespace(p=x["primary"], s=x["short"], m=x["mom"], benchmark=x["er_med"], er=x["er60"])
                momentum, tag = description(name, s)
                turns.append(momentum)
                tags.append(tag if x["primary"] is not None else None)
            match("momentum age", r["ages"]["momentum"], age(turns))
            match("read age", r["ages"]["read"], age(tags))
        if r.get("cftc"):
            pos = r["cftc"]
            flip = name.startswith("UST") or name.startswith("USD")
            match("CFTC sign", pos["quote_z3y"], pos["net_z3y"]*(-1 if flip else 1))
        if r.get("laggard"):
            pair = next(q for q in p.inputs["laggards"]["fx"] if q["key"] == name)
            z = pair["h"][r["laggard"]["horizon"]]["z"]
            match("laggard sign", r["laggard"]["quote_z"], z*(-1 if name.endswith("USD") else 1))
        if key in tech and len(tech[key]) > 6:
            h = tech[key]
            item = p.inputs["technical"]["rows"][key]["D"]
            net, flags = votes(h)
            match("net", net, item["net"])
            match("new", flags, set(item["new"]))
            for n in (1, 5):
                prev = votes(h.iloc[:-n])[0]
                change = net-prev if prev is not None and net is not None else None
                match("net change "+str(n), change, item["change_"+str(n)])
    report = dict(as_of=doc["as_of"], rows=len(doc["rows"]), input_frames=len(p.frames),
                  attempts=attempts, disagreements=problems)
    out.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    assert not problems, dict(problems)


if __name__ == "__main__":
    opts = argparse.ArgumentParser()
    for key in ("cache", "data", "demo", "out"):
        opts.add_argument("--"+key, required=True, type=Path)
    run(**vars(opts.parse_args()))
