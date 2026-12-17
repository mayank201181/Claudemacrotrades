"""DESCRIPTIVE C08 v2. Dated activity releases and terminal moves by event window.

Keep the original tail row number for a lossless join. No raw series leave
the ignored cache. Only the guarded entry point loads the observation panels.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import sys

import numpy as np
import pandas as pd

from panel import lead_frame, macro, wide
from snapshots import CACHE, END, REPO, ROOT, STUDY, sha
from tails import FAMILIES, windows

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from hybrid import scanner
from joint_market import coverage

TENORS = (21, 63)
SIGNS = (-1, 1)
TAILS = {"lo10": (.1, -1), "lo20": (.2, -1), "hi80": (.8, 1), "hi90": (.9, 1)}
OUTER = {-1: "lo20", 1: "hi80"}
BANDS = tuple(sorted(f"{family}_{radius}" for family in FAMILIES for radius in (3, 6)))
ID = ["series", "economy", "kind", "target", "freq"]
KEY = ["rho_id", "tenor", "event_window", "dir_a", "dir_b"]


@dataclass(frozen=True)
class Span:
    start: np.ndarray
    end: np.ndarray
    hits: dict[int, np.ndarray]


@dataclass(frozen=True)
class Release:
    """One row per actual public assessment, with no repeated backcast dates."""
    day: np.ndarray
    strict: np.ndarray
    events: dict[str | int, np.ndarray]


def release_panel(frame, lead, inverse=False):
    """Create signed hit flags BEFORE any rolling-window selection."""
    x = frame.sort_values(["available", "month" if lead else "date"], kind="stable")
    if lead:
        x = x.loc[x.usable.eq(True)]
        if x.available.duplicated().any():
            raise ValueError("A usable lead has more than one assessment per release")
    else:
        x = x.drop_duplicates("available", keep="last")
    day = x.available.to_numpy(dtype="datetime64[D]")
    values = x.value.to_numpy(dtype=float)
    if np.isnat(day).any() or not np.isfinite(values).all() or x.eligible.isna().any():
        raise ValueError("Incomplete dated release")
    if inverse:
        values = -values
    events = {}
    if lead:
        for side in SIGNS:
            events[side] = (x.direction.to_numpy() == side)
    # Linear quantiles of the original unsmoothed signed transform. A tie
    # exactly at a boundary is outside the extreme, as in the rho grid.
    for label, (p, side) in TAILS.items():
        bound = np.quantile(values, p, method="linear") if len(values) else np.nan
        events[label] = side * values > side * bound
    return Release(day, x.eligible.to_numpy(dtype=bool), events)


def released_in(panel, start, end, minimum):
    """Use actual announcements in (start,end], counted by release day."""
    left = panel.day.searchsorted(start, side="right")
    right = panel.day.searchsorted(end, side="right")
    ok = right - left >= minimum

    def any_in(flags):
        prefix = np.r_[0, np.cumsum(flags, dtype=np.int32)]
        return prefix[right] > prefix[left]

    strict = ok & ~any_in(~panel.strict)
    return ok, strict, {key: any_in(flags) for key, flags in panel.events.items()}


def windows_for(dates, tenor, prices=None, rate=False):
    """Find supported T-session intervals, maintaining actual weekend observations."""
    d = np.asarray(dates, dtype="datetime64[D]")
    if np.isnat(d).any() or np.any(d[1:] <= d[:-1]) or tenor not in TENORS:
        raise ValueError("Invalid market calendar or tenor")
    start, end = d[:-tenor], d[tenor:]
    _, support = coverage(pd.DatetimeIndex(d), tenor)
    hits = {}
    if prices is not None:
        px = np.asarray(prices, dtype=float)
        if len(px) != len(d) or not np.isfinite(px).all():
            raise ValueError("Only observed prices can define sessions")
        support &= (px[:-tenor] != 0) & (px[tenor:] != 0)
        delta = scanner._changes(px, tenor, rate)[support]
        # The market leg is the Evolving anchor. The release leg has no quote.
        k = scanner._sizes(rate)[0 if rate else 1] / (100 if rate else 1)
        hits = {direction: direction * delta >= k for direction in SIGNS}
    return Span(start[support], end[support], hits)


@lru_cache(None)
def observed(market, tenor):
    """For an official comparison take SPX dates only, never SPX returns."""
    symbol = "SPX" if market is None else market
    for source in ("markets", "fx", "fx_other"):
        if symbol in wide(source):
            q = wide(source)[symbol].dropna()
            break
    else:
        if symbol != "unavailable":
            raise KeyError(symbol)
        q = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    levels = None if market is None else q.to_numpy()
    return windows_for(q.index, tenor, prices=levels, rate=symbol.endswith("2Y"))


def official_panels():
    """Follow the same target lookup order and unemployment orientation as tails.py."""
    def file(name):
        return pd.read_csv(CACHE / (name + ".csv"), parse_dates=["date", "available"])

    out = {}
    for frame in (file("official"), macro(), file("china_orders")):
        for symbol, group in frame.groupby("series"):
            q = group.loc[(group.available <= END) & (group.date.dt.to_period("M") < END.to_period("M"))]
            if group.freq.nunique() != 1:
                raise ValueError(f"Mixed target frequencies for {symbol}")
            inv = symbol.endswith(("_UNE", "_UNRATE"))
            out[symbol] = (group.freq.iloc[0], release_panel(q, False, inverse=inv))
    return out


def contracts(lead, span, tenor, bands, official=None, freq="M"):
    """Partition only supported entry dates. No event multiplies a window."""
    minimum = 1 if tenor == 21 else 2
    ok, strict, a = released_in(lead, span.start, span.end, minimum)
    if official is None:
        b = span.hits
    else:
        ok_b, strict_b, b = released_in(official, span.start, span.end, 1 if freq == "Q" else minimum)
        ok = ok & ok_b
        strict = strict & strict_b
    strict = strict[ok]
    month = span.start[ok].astype("datetime64[M]").astype("int64")
    labels = {band: np.isin(month, bands[band]) for band in BANDS}
    eligible = {band: (int((inside & strict).sum()), int((~inside & strict).sum()))
                for band, inside in labels.items()}
    a = {k: flags[ok] for k, flags in a.items()}
    b = {k: flags[ok] for k, flags in b.items()}
    for tail, (_, side) in TAILS.items():
        target = b[tail if official is not None else side]
        for band, inside in labels.items():
            yield tail, band, side, side, eligible[band], a[tail], target, inside
    for band, inside in labels.items():
        for da, db in product(SIGNS, repeat=2):
            target = b[OUTER[db] if official is not None else db]
            yield band, band, da, db, eligible[band], a[da], target, inside


def compute(index, leads, official, compare):
    if index.duplicated(ID + ["window"]).any():
        raise ValueError("Duplicate rho label")
    for key, cells in index.groupby(ID, sort=False, dropna=False):
        series, economy, kind, target, freq = key
        ids = dict(zip(cells.window, cells.index))
        if set(ids) != set(BANDS).union(TAILS):
            raise ValueError(f"Missing v1 tail row for {key}")
        panel_b = None
        if kind == "official":
            actual, panel_b = official[target]
            if actual != freq:
                raise ValueError(f"Wrong target clock for {target}")
        bands = windows(economy, series)
        for tenor in TENORS:
            span = observed(None if panel_b is not None else target, tenor)
            samples = contracts(leads[series], span, tenor, bands, panel_b, freq)
            for identity, band, da, db, strict_n, a, b, mask in samples:
                stats = compare(a, b, mask, tenor, mode="outside")
                assert int(stats["n_windows"]) == int(mask.sum())
                assert int(stats["n_ref"]) == len(mask) - int(mask.sum())
                yield dict(status=STUDY, rho_id=ids[identity], tenor=tenor, dir_a=da, dir_b=db,
                           event_window=band, n_eligible_cond=strict_n[0], n_eligible_ref=strict_n[1]) | stats


def run(replay=False):
    from joint_freeze import verify_v2
    verify_v2()
    from joint_common import compare
    index = pd.read_csv(ROOT / "tail_corr.csv", usecols=ID + ["window"], keep_default_na=False)
    leads = {s: release_panel(g, True) for s, g in lead_frame().groupby("series")}
    df = pd.DataFrame(compute(index, leads, official_panels(), compare))
    df = df.sort_values(KEY, kind="stable")
    assert not df.duplicated(KEY).any()
    expected = np.where(index.window.isin(TAILS), len(BANDS), len(SIGNS)**2) * len(TENORS)
    np.testing.assert_array_equal(df.groupby("rho_id").size().reindex(index.index), expected)
    assert (df.n_eligible_cond <= df.n_windows).all() and (df.n_eligible_ref <= df.n_ref).all()
    output = CACHE / "joint" / "tail.csv"
    output.parent.mkdir(exist_ok=True, parents=True)
    stage = output.with_name("tail.replay.csv" if replay else "tail.next.csv")
    df.to_csv(stage, index=False, lineterminator="\n")
    if replay:
        assert sha(stage) == sha(output), "Joint tail replay differs"
    else:
        stage.replace(output)
    print(STUDY, len(df), "joint comparisons across", len(index), "rho rows", sha(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", action="store_true")
    run(p.parse_args().replay)
