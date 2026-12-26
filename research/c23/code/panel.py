"""Market clocks, returns and comparable days. All intermediate data stay external."""
from __future__ import annotations

import os
from pathlib import Path
from itertools import product
from dataclasses import dataclass

import numpy as np
import pandas as pd

from stay import EPS, LENGTHS

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.getenv("C23_WORK", "/workspace/scratch/c23")).resolve()
if WORK.is_relative_to(ROOT.parents[1]):
    raise ValueError("Keep all inputs and scratch data outside the repository")
ASOF = "2026-12-24"
MARGIN = float(os.getenv("C23_MARGIN", "0.5"))
if MARGIN not in (0.5, 1.0):
    raise ValueError("C23_MARGIN is 0.5 for primary or 1 for the check")
OUT = ROOT if MARGIN == .5 else ROOT/"one_atr"
H = (2, 5, 10, 20, 60)
YEARS = ("all", "since_2000", "through_2015", "2016_2026")
SIDES = {1: "low", -1: "high"}
BUCKETS = ("1-5", "6-10", "11-20", "21-40", "41+")
D_BUCKETS = ("1-2", "3-5", "6-10", "11+")
MAIN = (252, 10, "grace")
K = (1, 5, 10, 20, 45)
FUTURES = {"SILVER_FUT","GOLD_FUT","WTI","BRENT","NATGAS","COPPER"}
GRID = tuple(product(LENGTHS, (10, 5), ("grace", "zero", "buffer", "strict")))
ORDER = {"ASIA": 0, "EUROPE": 1, "US": 2, "FX": 3}


def write(frame, filename):
    """Stable order and precision, no raw session tapes."""
    compression = dict(method="gzip", compresslevel=6, mtime=0) if filename.endswith(".gz") else None
    OUT.mkdir(exist_ok=True)
    frame = provenance(frame)
    frame.to_csv(OUT / filename, index=False, float_format="%.8g", compression=compression)


def load(market, meta):
    frame = pd.read_csv(WORK / "bars" / (market+".csv"), parse_dates=["date"])
    frame = frame.loc[frame.date <= ASOF].reset_index(drop=True)
    for col in ("close", "high", "low", "value"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce").astype(float)
    if (not frame.date.is_monotonic_increasing or frame.date.duplicated().any() or
            not np.isfinite(frame.close).all() or len(frame) >= 100000 or
            frame.date.iat[0] + pd.DateOffset(years=8) > frame.date.iat[-1]):
        raise ValueError(f"Bad, duplicate or short series {market}")
    if meta.status == "range_only":
        frame["value"] = np.nan
    if "clock" not in frame:
        frame["clock"] = meta.session
    frame["clock"] = frame.clock.fillna(meta.session)
    if frame.segment.isna().any():
        raise ValueError(f"Missing source segment for {market}")
    frame["block"] = (frame.segment.ne(frame.segment.shift()) | frame.date.diff().dt.days.gt(30)).cumsum()
    frame["vol"] = frame.value.groupby(frame.block).diff().rolling(60).std()
    frame.loc[frame.vol <= 0, "vol"] = np.nan
    return frame


def range_arrays(frame, length):
    """Synchronous source changes can warm a range, long suspensions cannot."""
    close = frame.close
    win = close.rolling(length)
    lo = win.min()
    width = win.max()-lo
    roll = frame.date.diff().dt.days.gt(30).cumsum()
    valid = (width > 0) & (roll == roll.shift(length-1))
    width = width.where(valid)
    return ((close-lo)/width).to_numpy(), (frame.atr/width).to_numpy()


def first(index, groups):
    """Indices already in time order. Groups are chronological spell ids."""
    a = groups[index]
    return index[np.r_[True, a[1:] != a[:-1]]] if len(index) else index


@dataclass
class Runs:
    start: np.ndarray   # at every session, -1 if no observable live stay
    age: np.ndarray
    zone: np.ndarray    # only in-zone observations with a known entry
    starts: np.ndarray
    stops: np.ndarray   # exclusive, len(tape) for still open
    complete: np.ndarray
    confirmed: np.ndarray
    known: np.ndarray

    def entries(self, a, b=None, condition=True, inside=True):
        accept = self.zone if inside else self.age > 0
        ok = accept & (self.age >= a) & condition
        if b is not None:
            ok &= self.age <= b
        return first(np.flatnonzero(ok), self.start)

    def buckets(self):
        return {b: self.entries(a, z) for b, a, z in zip(
            BUCKETS, (1, 6, 11, 21, 41), (5, 10, 20, 40, None))}


def runs(pos, side=1, pct=10, mode="grace", segments=None, atr=None, margin=MARGIN):
    """State is online, but grace-mode ends are dated at the last inside close.

    The last two provisional off-days are never observations in the zone.
    A new spell requires known prior clearance. A flat window resets history.
    """
    if segments is not None:
        edges = np.r_[0, np.flatnonzero(segments[1:] != segments[:-1])+1, len(pos)]
        if len(edges) > 2:
            parts = []
            for i, j in zip(edges[:-1], edges[1:]):
                sub = runs(pos[i:j], side, pct, mode, atr=None if atr is None else atr[i:j], margin=margin)
                sub.start = np.where(sub.start < 0, -1, sub.start+i)
                sub.starts += i
                sub.stops += i
                sub.confirmed += i
                parts.append(sub)
            return Runs(**{key: np.concatenate([getattr(q, key) for q in parts])
                           for key in Runs.__dataclass_fields__})
    dist = pos if side == 1 else 1-pos
    threshold = pct/100
    if mode not in ("grace", "zero", "buffer", "strict"):
        raise ValueError("Unknown episode rule")
    t = np.arange(len(dist))
    clear = dist > (.25 if mode == "buffer" else threshold) + EPS
    missing = ~np.isfinite(dist)
    if mode == "grace" and margin > 0:
        if atr is None:
            raise ValueError("Margin rule requires ATR as a fraction of rolling width")
        clear = dist > threshold + margin*atr + EPS
    if mode in ("grace", "zero"):
        clear = np.r_[False, False, clear[:-2] & clear[1:-1] & clear[2:]][:len(t)]
    last_clear = np.maximum.accumulate(np.where(clear, t, -1))
    last_gap = np.maximum.accumulate(np.where(missing, t, -1))
    known = last_clear > last_gap
    zone = (dist <= threshold + EPS) & known
    inside = np.flatnonzero(zone)
    starts = first(inside, last_clear)
    fences = np.r_[np.flatnonzero(clear | missing), len(t)]
    confirmed = fences[np.searchsorted(fences, starts)]
    complete = np.r_[clear, False][confirmed]
    lookup = np.searchsorted(starts, t, side="right")-1
    valid = (lookup >= 0) & (t < np.r_[confirmed, 0][lookup])
    active = np.where(valid, np.r_[starts, -1][lookup], -1)
    # Exclusive end for durations. For a buffered stay it is the exit itself.
    stops = (inside[np.searchsorted(inside, confirmed)-1]+1
             if mode in ("grace", "zero") else confirmed)
    return Runs(active, np.where(valid, t-active+1, 0), zone, starts,
                stops, complete, confirmed, known)


def primary(frame):
    p, a = range_arrays(frame, 252)
    pair = {s: runs(p, s, segments=frame.block.to_numpy(), atr=a) for s in SIDES}
    frame["side"] = pair[1].zone.astype(int) - pair[-1].zone
    # An opposite-side gap may start a second spell during the two pending days.
    # Prefer the currently eligible side, then the most recent live start.
    latest = np.maximum(pair[1].start, pair[-1].start)
    start = np.where(pair[1].zone, pair[1].start, np.where(pair[-1].zone, pair[-1].start, latest))
    frame["start"] = start
    frame["age"] = np.where(start >= 0, np.arange(len(frame))-start+1, 0)
    frame["live"] = np.where(start < 0, 0, np.where(pair[1].start == start, 1, -1))
    frame["known"] = pair[1].known & pair[-1].known


def peer_clock(frame):
    d = frame.date.to_numpy("datetime64[D]").astype(np.int64)
    c = frame.clock.map(ORDER)
    if c.isna().any():
        raise ValueError(f"Unknown clock {frame.clock[c.isna()].iloc[0]}")
    return d, 4*d+c.to_numpy(dtype=int)


def add_peers(frames, meta):
    """Clip to the latest observable bar. No same-block peers except common NY FX."""
    clocks = {m: peer_clock(x) for m, x in frames.items()}
    last = {}
    for m, frame in frames.items():
        d, k = clocks[m]
        n, observed = np.zeros(len(d)), np.zeros(len(d))
        ids = []
        for peer, other in frames.items():
            if peer == m or meta.loc[peer, "group"] != meta.loc[m, "group"]:
                continue
            pdays, pk = clocks[peer]
            q = np.searchsorted(pk, k+(k % 4 == 3), side="left")-1
            ok = (q >= 0) & (d-pdays[q] <= 4) & other.known.to_numpy()[q]
            active = other.live.to_numpy()[q]
            n += ok & (active != 0)
            observed += ok
            if ok[-1] and active[-1]:
                ids.append(dict(market=peer, side=SIDES[active[-1]],
                                date=str(other.date.iat[q[-1]].date())))
        frame["peers"] = np.where(observed > 0, n, np.nan)
        frame["observed"] = observed
        last[m] = ids
    return last


def tercile(x):
    prev = x.shift(1).expanding(min_periods=100)
    lo, hi = prev.quantile(1/3), prev.quantile(2/3)
    return np.where(x.notna() & lo.notna(), (x > lo).astype(int) + (x > hi).astype(int), -1)


def match_bins(frame):
    c, v = frame.close, frame.value
    a = tercile(v.groupby(frame.block).diff(20) / frame.vol)
    ready = frame.block.eq(frame.block.shift(99))
    b = tercile(((c - c.rolling(100).mean()) / c.diff().rolling(60).std().replace(0, np.nan)).where(ready))
    return np.where((a < 0) | (b < 0), -1, a*3+b)


def forward(frame, market, unit):
    """Unconditional population and close excursions. No wrap at the sample end."""
    v, sd = frame.value.to_numpy(), frame.vol.to_numpy()
    out = {}
    block = frame.block.to_numpy()
    denom = np.abs(frame.close.to_numpy() if market in FUTURES else v)
    multiplier = np.ones(len(v)) if unit == "bp" else 100/np.where(denom > 0, denom, np.nan)
    for h in H:
        w = np.lib.stride_tricks.sliding_window_view(v, h+1)
        scale = sd[:-h]*np.sqrt(h)
        within = (block[h:] == block[:-h]) & np.isfinite(w).all(axis=1)
        ok = within & (scale > 0)
        for key, x in (("r", w[:, -1]), ("best", w.max(axis=1)), ("worst", w.min(axis=1))):
            z = np.full(len(v), np.nan)
            z[:-h][ok] = (x[ok] - w[ok, 0]) / scale[ok]
            out[key+str(h)] = z
        out["native"+str(h)] = np.r_[np.where(within, (v[h:]-v[:-h])*multiplier[:-h], np.nan), np.full(h, np.nan)]
    # First symmetric 1-sigma10 barrier in closing prices, censor at 60.
    hit = np.zeros(len(v), dtype=int)
    for j in range(1, 61):
        change = v[j:]-v[:-j]
        crossed = np.abs(change) >= sd[:-j]*np.sqrt(10)
        take = (hit[:-j] == 0) & crossed & (block[j:] == block[:-j])
        hit[:-j][take] = j*np.sign(change[take])
    out["hit"] = hit
    return out


def controls(returns, bins, outside, year, horizons=H):
    """Means and both shares. Each case has its own market and own matched cell."""
    out = {}
    for h in horizons:
        r = returns["r"+str(h)]
        good = np.isfinite(r)
        same_era = (year <= 2015) == (np.roll(year, -h) <= 2015)
        for prefix, eligible, era in [("", good, np.zeros(len(year), dtype=int)),
                                      ("era_", good & same_era, (year > 2015).astype(int)),
                                      ("recent_", good & (year >= 2000), np.zeros(len(year), dtype=int))]:
            for source, group, valid in (("base", era, eligible),
                                         ("match", era*9+bins, eligible & outside & (bins >= 0))):
                n = np.bincount(group[valid], minlength=18)
                denom = np.where(n, n, np.nan)
                take = np.where((bins < 0) & (source == "match"), -1, group)
                for label, x in (("up", r > 0), ("down", r < 0), ("mean", r)):
                    sums = np.bincount(group[valid], weights=x[valid], minlength=18)
                    out[prefix+source+"_"+label+str(h)] = np.where(take >= 0, (sums/denom)[take], np.nan)
                out[prefix+source+"_n"+str(h)] = np.where(take >= 0, n[take], 0)
        out["same"+str(h)] = same_era & good
    return out


def triggers(frame, side):
    c = frame.close
    gap = side * (c-c.rolling(5).mean())
    cross = ((gap > EPS) & (gap.shift() <= EPS) & frame.block.eq(frame.block.shift(5))).to_numpy()
    prev = (frame.high if side == 1 else frame.low).shift().where(frame.block.eq(frame.block.shift()))
    beyond = (side*(c-prev) > EPS).to_numpy()
    return cross, beyond, prev.notna().to_numpy()


def trigger_rows(frame, run, side, threshold, inside=True):
    cross, beyond, known = triggers(frame, side)

    def choose(ok):
        return run.entries(threshold, condition=ok, inside=inside)

    ma, bar, both, neither, base = map(choose, [cross, beyond, cross & beyond,
                                                known & ~cross & ~beyond, True])
    entries = dict(ma5=ma, bar=bar, both=both, neither=neither, no_wait=base)
    common = np.intersect1d(run.start[ma], run.start[bar])
    for label, vals in (("paired_ma5", ma), ("paired_bar", bar), ("paired_no_wait", base)):
        entries[label] = vals[np.isin(run.start[vals], common)]
    # A four-way complete panel also fixes availability of both / neither.
    full = np.intersect1d(run.start[both], run.start[neither])
    for label, vals in (("ma5", ma), ("bar", bar), ("both", both),
                        ("neither", neither), ("no_wait", base)):
        entries["common_"+label] = vals[np.isin(run.start[vals], full)]
    return entries


def failure(frame, run, side):
    c = frame.close.to_numpy()*side
    record = np.full(len(c), np.nan)
    for a, b in zip(run.starts, run.confirmed):
        record[a:b] = np.minimum.accumulate(c[a:b])
    future = np.lib.stride_tricks.sliding_window_view(c[1:], 10).min(axis=1)
    result = np.full(len(c), np.nan)
    same = frame.block.to_numpy()[10:] == frame.block.to_numpy()[:-10]
    result[:-10] = np.where(np.isfinite(record[:-10]) & same, future < record[:-10], np.nan)
    return result


def provenance(table):
    """Counts carry a compact source key and window. The manifest resolves each key."""
    meta = pd.read_csv(ROOT/"data_sources.csv")
    meta = meta[meta.status.isin(["use", "range_only"])].copy()
    meta["from_year"] = meta.start.str[:4].astype(int)
    meta["abbr"] = meta.segments.map(lambda a: "/".join(part.split()[0] for part in a.split("|")))
    single = meta.set_index("market")
    year = single.from_year.to_dict()
    src = single.abbr.to_dict()
    for key, f in [("All", meta), *meta.groupby("asset_class"),
                   ("FX_pairs", meta[(meta.asset_class == "FX") & (meta.market != "DXY")]),
                   ("USD_pairs", meta[(meta.group == "dollar") & (meta.market != "DXY")]),
                   ("FX_crosses", meta[meta.cross == 1])]:
        if len(f):
            year[key] = f.from_year.min()
            src[key] = "/".join(sorted({label.strip() for tags in f.abbr.astype(str)
                                         for label in tags.replace("+", "/").replace("|", "/").split("/")}))
    scope = next((k for k in ["market", "population", "asset_class"] if k in table), None)
    col = table[scope] if scope else pd.Series("All", index=table.index)
    minimum = col.map(year).fillna(year["All"]).astype(int)
    if "period" in table:
        minimum = np.maximum(minimum, table.period.map({"since_2000": 2000, "2016_2026": 2016}).fillna(0).astype(int))
    extra = {"margin": np.where(table.rule == "grace", MARGIN, 0) if "rule" in table else MARGIN,
             "start_year": minimum,
             "source": table.segment if "segment" in table else col.map(src).fillna(src["All"])}
    added = {k: v for k, v in extra.items() if k not in table}
    return pd.concat([pd.DataFrame(added, index=table.index), table], axis=1)
