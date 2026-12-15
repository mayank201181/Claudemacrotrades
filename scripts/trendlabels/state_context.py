"""E6 descriptive history. The protocol was locked in research/c05/definitions.md.

Inputs are *private*, complete daily sessions as used by TL1. Only aggregate
statistics and dates leave this module. No change to the TL1 public schema.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from . import trendlabels as tl

DEFINITIONS_SHA256 = "9a6d1e9c6bbf164d90635d944967f75377cb2acb1863a57a0950f7edc6c4ccdb"
SEED, DRAWS, BLOCK, MIN_DATES = 20261215, 1000, 5, 40
LABEL = "CONTEXT ONLY"
VERDICT = "A58/C01: no tradable edge"
TERCILES = ("low", "middle", "high")
GRID = tuple(itertools.product((-1, 1), TERCILES, (5, 20)))
_EVENT = np.dtype([("start", "i8"), ("end", "i8"), ("member", "i4"), ("move", "f8")])


def _check_grid():
    # The research and live code ship in separate PRs. Pin the same hash in
    # both, and fail closed if the research file is present but has drifted.
    path = Path(__file__).resolve().parents[2] / "research/c05/definitions.md"
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != DEFINITIONS_SHA256:
        raise ValueError("E6 definitions changed after freeze")


def _terciles(extension):
    """Midrank vs the preceding 1,260 sessions. -1 means unavailable."""
    # Average rank of x including itself is 1 + #lower + 0.5 * #prior ties.
    window = pd.Series(extension).rolling(1261, min_periods=253)
    mass = window.rank(method="average").to_numpy() - 1
    prior = window.count().to_numpy() - 1
    return np.select([~np.isfinite(mass), 3 * mass < prior, 3 * mass > 2 * prior],
                     [-1, 0, 2], default=1)


def _states(asset, cls, frame, cached):
    """Use unrounded TL1 history, never the truncated public 30-day history."""
    c = frame["close"].to_numpy(dtype=float)
    high = frame.get("high", frame["close"]).fillna(frame["close"]).to_numpy(dtype=float)
    low = frame.get("low", frame["close"]).fillna(frame["close"]).to_numpy(dtype=float)
    if not (np.isfinite(c).all() and np.isfinite(high).all() and np.isfinite(low).all()):
        raise ValueError(f"{asset}: non-finite bar")
    if (low > high).any():
        raise ValueError(f"{asset}: reversed extremes")
    if (high < c).any() or (low > c).any():
        raise ValueError(f"{asset}: close outside extremes")
    dates = frame.index.date
    if cached is None:
        fx = cls == "fx" or cls.endswith("_fx") or asset == "DXY"
        # Non-FX asset types all use TL1's 0.25 band.
        profile = dict(id=asset, cls="fx" if fx else "equities")
        bars = list(zip(dates, c.tolist(), high.tolist(), low.tolist(), strict=True))
        cached = tl.compute(profile, bars)[0]
    if len(cached) != max(len(frame) - 34, 0):
        raise ValueError(f"{asset}: incomplete TL1 history")
    short = np.zeros(len(c), dtype=np.int8)
    atr = np.full(len(c), np.nan)
    extension = np.full(len(c), np.nan)
    # TL1 emits rows only from SMA35 onwards. The first 14 valid extensions
    # are still part of the reference distribution for subsequent dates.
    tr = [None] + [max(hi - lo, abs(hi - prev), abs(lo - prev))
                   for hi, lo, prev in zip(high[1:34].tolist(), low[1:34].tolist(), c[:33].tolist())]
    for i in range(20, min(34, len(c))):
        atr[i] = sum(tr[i-19:i+1]) / 20
        if atr[i] > 0:
            extension[i] = (c[i] - sum(c[i-19:i+1].tolist()) / 20) / atr[i]
    for i, row in enumerate(cached, 34):
        if (row["date"] != dates[i] or row["level"] != c[i] or row["short"] not in (-1, 1)
                or not np.isfinite(row["atr"]) or row["atr"] < 0 or not np.isfinite(row["ma20"])):
            raise ValueError(f"{asset}: TL1 rows do not match supplied sessions")
        short[i], atr[i] = row["short"], row["atr"]
        if atr[i] > 0:
            extension[i] = (c[i] - row["ma20"]) / atr[i]
    return c, atr, short, _terciles(extension)


def _candidates(asset, cls, member, frame, cached):
    c, atr, short, tercile = _states(asset, cls, frame, cached)
    days = frame.index.to_numpy(dtype="datetime64[D]").astype(np.int64)
    events = {}
    for key in GRID:
        direction, bucket, h = key
        starts = np.flatnonzero((short[:-h] == direction) & (tercile[:-h] == TERCILES.index(bucket)))
        rows = np.empty(len(starts), dtype=_EVENT)
        rows["start"], rows["end"], rows["member"] = days[starts], days[starts+h], member
        rows["move"] = (c[starts+h] - c[starts]) / atr[starts]
        if not np.isfinite(rows["move"]).all():
            raise ValueError(f"{asset}: non-finite normalized move")
        events[key] = rows
    return events, int(short[-1]) or None, TERCILES[tercile[-1]] if tercile[-1] >= 0 else None


def _select(events, cutoff):
    """Input sorted by start. Group all moves on a date into a single trial."""
    rows = events[events["end"] <= cutoff]
    dates, indices, counts = np.unique(rows["start"], return_index=True, return_counts=True)
    ends = np.maximum.reduceat(rows["end"], indices)
    keep = np.zeros(len(dates), dtype=bool)
    i = 0
    while i < len(dates):
        keep[i] = True
        i = dates.searchsorted(ends[i])
    selected = rows[np.repeat(keep, counts)]
    group = np.repeat(np.arange(keep.sum()), counts[keep])
    return selected, group


def _quantile(sorted_moves, cumulative, target):
    """Midpoint at exact quantile knots, skipping any zero-mass draws."""
    # Splitting a date's unit weight among peers introduces summation noise.
    tol = 1e-11 * target
    left = np.argmax(cumulative >= target - tol, axis=-1)
    right = np.argmax(cumulative > target + tol, axis=-1)
    return (sorted_moves[left] + sorted_moves[right]) / 2


def _estimates(moves, group, direction):
    """Equal weight per date. Resample entire contemporaneous clusters."""
    sizes = np.bincount(group)
    n = len(sizes)
    hits = np.bincount(group, weights=direction * moves > 0) / sizes
    order = moves.argsort(kind="stable")
    x, ids = moves[order], group[order]
    weight = 1.0 / sizes[ids]
    cdf = weight.cumsum()
    quartiles = [_quantile(x, cdf, q * n) for q in (0.25, 0.5, 0.75)]
    rng = np.random.Generator(np.random.PCG64(SEED))
    boot = np.empty((DRAWS, 2))
    # Limit peak memory for long, wide class pools. The draw order is fixed.
    chunk = max(1, 500_000 // len(x))
    for first in range(0, DRAWS, chunk):
        b = min(chunk, DRAWS - first)
        starts = rng.integers(n, size=(b, (n + BLOCK - 1) // BLOCK))
        draw = (starts[:, :, None] + np.arange(BLOCK)).reshape(b, -1)[:, :n] % n
        boot[first:first+b, 1] = 100 * hits[draw].mean(axis=1)
        if len(x) == n:
            boot[first:first+b, 0] = np.median(moves[draw], axis=1)
        else:
            indices = draw + n * np.arange(b)[:, None]
            freq = np.bincount(indices.ravel(), minlength=b*n).reshape(b, n)
            cumulative = np.cumsum(freq[:, ids] * weight, axis=1)
            boot[first:first+b, 0] = _quantile(x, cumulative, n / 2)
    ci = np.quantile(boot, [0.05, 0.95], axis=0, method="linear").round(6)
    p25, median, p75 = [round(float(q), 6) for q in quartiles]
    return dict(p25_atr=p25, median_atr=median, p75_atr=p75, hit_pct=round(float(100*hits.mean()), 6),
                median_ci90_atr=ci[:, 0].tolist(), hit_ci90_pct=ci[:, 1].tolist())


def _cells(events, cutoff, clock):
    out = []
    for key in GRID:
        direction, bucket, h = key
        selected, group = _select(events[key], cutoff)
        n = int(group[-1]) + 1 if len(group) else 0
        cell = dict(**clock, short=direction, tercile=bucket, horizon=h, n=n, n_moves=len(selected),
                    n_assets=len(np.unique(selected["member"])), label=LABEL, verdict=VERDICT,
                    status="too few" if n < MIN_DATES else "ok")
        if n >= MIN_DATES:
            cell.update(_estimates(selected["move"], group, direction))
        out.append(cell)
    return out


def build_context(frames, classes, as_of, *, sessions_behind=None, states=None):
    """Build a level-free sidecar. Call with validated completed daily frames.

    classes maps every canonical asset to its desk class. The caller supplies
    the same lag counts, cutoffs and optional internal TL1.compute()[0] lists
    used in the summary. The common date is a ceiling, never a freshness claim.
    """
    _check_grid()
    now = dt.datetime.fromisoformat(as_of)
    if now.tzinfo is None:
        raise ValueError("as_of must have a timezone")
    today = now.astimezone(dt.UTC).date()
    ny = now.astimezone(tl.NY)
    fx_cutoff = ny.date() - dt.timedelta(days=int(ny.hour < 17))
    if set(frames) - set(classes):
        raise ValueError("Missing context class")
    rows, pools = [], {}
    for cls in sorted(set(classes.values())):
        members = sorted(a for a in classes if classes[a] == cls)
        histories = []
        targets = {}
        for i, asset in enumerate(members):
            frame = frames.get(asset)
            last, short, tercile, pool_key = None, None, None, None
            lag = (sessions_behind or {}).get(asset)
            events = {key: np.empty(0, dtype=_EVENT) for key in GRID}
            cutoff = 0
            if frame is not None and len(frame):
                idx = frame.index
                if (not isinstance(idx, pd.DatetimeIndex) or idx.tz is not None or idx.hasnans
                        or not idx.is_unique or not idx.is_monotonic_increasing or not idx.equals(idx.normalize())
                        or idx[-1].date() > today):
                    raise ValueError(f"{asset}: invalid completed session index")
                if (cls == "fx" or cls.endswith("_fx") or asset == "DXY") and idx[-1].date() > fx_cutoff:
                    raise ValueError(f"{asset}: unfinished FX roll")
                last = idx[-1].date().isoformat()
                cutoff = int(np.datetime64(last, "D").astype(np.int64))
                pool_key = f"{cls}@{last}"
                events, short, tercile = _candidates(asset, cls, i, frame, (states or {}).get(asset))
                histories.append(events)
                targets.setdefault((last, cutoff), []).append(lag)
            clock = dict(as_of=as_of, last_bar_date=last, sessions_behind=lag)
            rows.append(dict(asset=asset, cls=cls, **clock, short=short, tercile=tercile,
                             n_bars=0 if frame is None else len(frame), pool_key=pool_key,
                             cells=_cells(events, cutoff, clock)))
        if not histories:
            continue
        merged = {}
        for key in GRID:
            pooled = np.concatenate([events[key] for events in histories])
            merged[key] = pooled[pooled["start"].argsort(kind="stable")]
        for (last, cutoff), lags in targets.items():
            lag = max(lags) if None not in lags else None
            clock = dict(as_of=as_of, last_bar_date=last, sessions_behind=lag)
            pools[f"{cls}@{last}"] = dict(cls=cls, **clock, n_members=len(members),
                                          cells=_cells(merged, cutoff, clock))
    return dict(as_of=as_of, definitions_sha256=DEFINITIONS_SHA256, label=LABEL, verdict=VERDICT,
                seed=SEED, bootstrap_draws=DRAWS, block_dates=BLOCK, min_dates=MIN_DATES,
                rows=rows, pools=pools)
