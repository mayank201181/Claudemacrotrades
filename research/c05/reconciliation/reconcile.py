"""Reconcile TL1, TM1, A51 daily studies and the A58 headline formula.
No outcomes, positions or private rows. CSVs contain derived statistics only.
"""
import argparse
import datetime as dt
import json
import sys
from decimal import Decimal
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from collect_tl1 import load_publisher
from collect_tm1 import ETFS
from tl1_check import SIDE, expected, read_bars, states
from tm1_check import ensemble, prepare, window

ALIASES = dict(AS51="ASX200", NKY="N225", TWSE="TAIEX", GOLD="GOLD_FUT", SILVER="SILVER_FUT",
               EUR10Y_AAA="EU10Y", JGB10Y="JP10Y", **{f"UST{n}Y": f"US{n}Y" for n in (2,5,10,30)})
TREND = dict(STRONG_DOWN=-1, DOWN=-1, NEUTRAL=0, UP=1, STRONG_UP=1)
A51 = {"bull":"up", "bear":"down", "neutral":"flat", None:None}
A58 = set(("SPX NDX RTY SX5E DAX N225 HSI HSCEI KOSPI TAIEX ASX200 NIFTY STI "
           "US2Y US5Y US10Y US30Y DE2Y DE10Y JP10Y UK10Y AU10Y US2Y10Y "
           "WTI BRENT NATGAS COPPER GOLD_FUT SILVER_FUT").split())
KEYS = ["M", "P", "S", "F", "L", "A"]


def a58(x):
    """A58 T(5,35,SMA) computed by disjoint sums, with exact decimal checks for potential ties."""
    windows = np.lib.stride_tricks.sliding_window_view(x.close.to_numpy(), 35)
    gap = 6*windows[:, -5:].sum(axis=1) - windows[:, :30].sum(axis=1)
    for i in np.where(abs(gap) <= 1e-11*np.maximum(1, abs(windows).max(axis=1)))[0]:
        v = [Decimal(str(n)) for n in windows[i]]
        gap[i] = float(6*sum(v[-5:])-sum(v[:30]))
    return pd.Series(np.sign(gap), index=x.index[34:])


def table(a, histories, start, end):
    if not histories:
        return {"asset": a}, {"available": ""}
    data = pd.DataFrame(histories)
    data = data[(data.index > start) & (data.index <= end)]
    result = {"asset": a}
    for i, j in combinations(KEYS, 2):
        tag = i + j
        if i in data and j in data:
            pair = data[[i, j]].dropna()
            n = len(pair)
            if n:
                k = int(pair[i].ne(pair[j]).sum())
                result.update({tag + "_n": n, tag+"_diff": k, tag+"_pct": 100*k/n})
    matched = data.dropna()
    wide = dict(available="".join(k for k in KEYS if k in data))
    if matched.shape[0] and matched.shape[1] >= 2:
        wide.update(matched_from=matched.index.min(), matched_to=matched.index.max(), matched_n=len(matched),
                    any_diff_pct=100*(matched.max(axis=1) != matched.min(axis=1)).mean())
    return result, wide


def attribution(a, panel, start, end, rates):
    y = pd.DataFrame(panel)
    y = y[(y.index > start) & (y.index <= end)]
    result = dict(asset=a)
    if {"S","F","raw"}.issubset(y):
        q = y[["S","F","raw"]].dropna()
        diff, band, bars = q.S != q.F, q.S != q.raw, q.F != q.raw
        result.update(fast_n=len(q), fast_diff=int(diff.sum()), fast_last=q.index[-1],
                      short_aligned=direction(q.S), fast_aligned=direction(q.F),
                      hysteresis_only=int((band & ~bars).sum()), bars_only=int((bars & ~band).sum()),
                      both=int((diff & band & bars).sum()), offset=int((~diff & band & bars).sum()))
    if {"M","sameM","P","middle"}.issubset(y):
        z = y[["M","sameM","P","middle"]].dropna()
        result.update(slow_n=len(z), tm_vs_primary=int((z.M!=z.P).sum()), slow_last=z.index[-1],
                      TM1_aligned=direction(z.M), primary_aligned=direction(z.P),
                      source_sensitivity=int((z.M!=z.sameM).sum()),
                      same_input_ensemble_vs_primary=int((z.sameM!=z.P).sum()),
                      same_input_middle_vs_primary=int((z.middle!=z.P).sum()),
                      wrong_rate_sign_diff=int((-z.M!=z.P).sum()) if rates else None)
    return result


def read(path):
    return json.loads(path.read_text())


def direction(series):
    return SIDE[series.iloc[-1]] if pd.notna(series.iloc[-1]) else None


def compare(repo, data, cache, out):
    sys.path.insert(0, str(repo))
    from scripts import freshness

    ta = data/"technicals-data"
    doc = read(data/"trend-data"/"labels.json")
    start, end = window(doc)
    cutoff = dt.datetime.fromisoformat(doc["generated_utc"])
    labels = {ALIASES.get(r["asset"], r["asset"]):r for r in doc["rows"]}
    cfg = {a["id"]:a for a in load_publisher(repo).ASSETS}
    index = read(ta/"indicators.json")
    dates = {r["id"]:r for r in read(ta/"freshness.json")["series"]}
    tm, sources = prepare(doc, cache)
    alternatives = read(cache/"supplemental/manifest.json")
    pd.DataFrame(alternatives).T.rename_axis("asset").sort_index().to_csv(out/"supplemental.csv")
    etf_links = {v:k for k,v in ETFS.items()}
    assert len(labels) == len(doc["rows"]) and set(labels) <= {r["id"] for r in index["assets"]}
    current, pairs, drivers = [], [], []
    for item in index["assets"]:
        a = item["id"]
        r, lag = labels.get(a), dates[a]
        name = r["asset"] if r else None
        m = name if name in tm else etf_links.get(a)
        rates = r is not None and r["cls"] == "rates"
        c = read(ta/"indicator-assets"/(a+".json"))
        assert c["build_id"] == index["build_id"] and c["asset"] == a
        assert item["daily"] == lag["last"]
        row = dict(asset=a, group=item["group"], as_of=index["snapshot_utc"], last_bar_date=item["daily"],
                   sessions_behind=lag["lag_sessions"], A51_status=lag["reason"],
                   A51_fast=A51[c["rows"]["sma535"]["D"][1]], A51_slow=A51[c["rows"]["sma50200"]["D"][1]],
                   A58_scope="prompt" if a in A58 or (item["group"].startswith("FX") and a != "DXY") else "extension")
        panel, effects = {}, {}
        if m:
            signed = -1 if rates else 1
            values = ensemble(tm[m], rates)
            panel["M"] = values.state.astype(object).map(TREND) * signed
            last = panel["M"].index[-1]
            row.update(TM1_id=m, TM1_status="public_replay_only", TM1_as_of=doc["generated_utc"],
                       TM1_source=sources[m], TM1_last=last,
                       TM1_lag=expected(cfg[m], cutoff, last)[1], TM1_raw=values.state.iloc[-1],
                       TM1_direction=direction(panel["M"]))
        if r:
            x = read_bars(cache/"tl1"/(name+".csv"))
            assert x.index.max() == r["last_date"]
            y = states(x, r["cls"]=="fx")
            panel.update(P=y.p, S=y.s)
            effects["raw"] = y.raw
            row.update(TL1_id=name, TL1_as_of=doc["generated_utc"], TL1_last=r["last_date"],
                       TL1_lag=r["sessions_behind"], TL1_primary=r["primary"].lower(),
                       TL1_short=r["short"].split()[-1], TL1_raw_fast=direction(y.raw))
            assert direction(y.p) == row["TL1_primary"] and direction(y.s) == row["TL1_short"]
            if m:
                same = ensemble(x.close, rates)
                effects.update(sameM=same.state.astype(object).map(TREND)*signed, middle=same.middle*signed)
        path = cache/"tech"/(a+".csv")
        source = "official yield" if (cache/"official/states"/path.name).exists() else "A49 adapter"
        if alternatives.get(a, {}).get("accepted"):
            path = cache/"supplemental"/path.name
            source = alternatives[a]["source"]
        # This is a mathematical identity on the same A49 bars. It is
        # explicitly separate from an independently recovered formula state.
        row["A58_implied_at_A51"] = row["A51_fast"]
        native = read_bars(path).loc[:item["daily"]] if path.exists() and item["daily"] else pd.DataFrame()
        if len(native) >= 35:
            close = native.close
            panel["F"] = np.sign(close.rolling(5).mean() - close.rolling(35).mean())
            if len(close) >= 200:
                panel["L"] = np.sign(close.rolling(50).mean() - close.rolling(200).mean())
            panel["A"] = a58(native)
            last = native.index[-1]
            behind = freshness.lag(lag["calendar"], dt.date.fromisoformat(last), dt.date.fromisoformat(lag["expected"]))
            row.update(A58_fast=direction(panel["A"]), A58_last=last, A58_lag=behind,
                       A58_as_of=index["snapshot_utc"], A58_source=source,
                       A51_replay="date_gap" if last != item["daily"] else
                       "diff" if direction(panel["F"]) != row["A51_fast"] or
                       ("L" in panel and direction(panel["L"]) != row["A51_slow"]) else "agrees")
        else:
            row.update(A51_replay="short_or_missing", A58_source="source_blocked")
        stats, wide = table(a, panel, start, end)
        if r:
            drivers.append(attribution(a, panel | effects, start, end, rates))
        current.append(row|wide)
        pairs.append(stats)
    for name, items in [("states",current), ("disagreement",pairs), ("attribution",drivers)]:
        frame = pd.DataFrame(items).set_index("asset").sort_index()
        if name == "disagreement":
            frame = frame.reindex(columns=[a+b+suffix for a,b in combinations(KEYS,2) for suffix in ("_n","_diff","_pct")])
        frame.to_csv(out/(name+".csv"), float_format="%.8g")
    print(pd.DataFrame(current).A51_replay.value_counts())
    print(pd.DataFrame(drivers).sum(numeric_only=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "data", "out"]:
        p.add_argument("--" + key, required=True, type=Path)
    compare(**vars(p.parse_args()))
