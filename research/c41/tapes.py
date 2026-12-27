"""Local clocks, point-in-time scaling, move decomposition and historical matches."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from config import ASOF, BREAK, CLASS, CLOCKS, DAYS, HS, MARKET, NY, read

NS = 60_000_000_000
GRID = DAYS.append(DAYS)
CLIP = ASOF.value // NS
SPLIT = pd.Timestamp(BREAK, tz=NY).value // NS


def utc_minutes(local, zone):
    return pd.DatetimeIndex(local).tz_localize(zone).tz_convert("UTC").as_unit("ns").asi8 // NS


TIMES = np.concatenate([utc_minutes(DAYS + pd.to_timedelta(t + ":00"), NY) for t in CLOCKS])
CLOSE_NY = utc_minutes(GRID + pd.Timedelta(hours=17), NY)


def grid_indices(ledger):
    pos = DAYS.get_indexer(ledger.date)
    assert (pos >= 0).all()
    return pos + (ledger.clock >= "09:00").to_numpy().astype(int) * len(DAYS)


def clocks(data):
    b = np.zeros(len(data), dtype="int64")
    p = b.copy()
    for zone, d in data.groupby("zone"):
        idx = data.index.get_indexer(d.index)
        b[idx] = utc_minutes(d.index + pd.to_timedelta(d.cut + ":00"), zone)
        p[idx] = utc_minutes(d.index + pd.to_timedelta(d.lag, unit="D") + pd.to_timedelta(d.pub_cut + ":00"), zone)
    if (np.diff(b) <= 0).any() or (p < b).any():
        raise ValueError("Non-causal close or release")
    return b, np.maximum.accumulate(p)


def rolling_scale(change, published, bell, floor):
    """21 eligible prior daily increments, never including today's jump."""
    good = np.flatnonzero(np.isfinite(change))
    if len(good) < 21:
        return np.full(len(change), np.nan)
    stop = np.searchsorted(published[good], np.r_[bell[0], bell[:-1]], side="right")
    start = np.maximum(stop - 21, 0)
    total = np.r_[0., np.cumsum(np.abs(change[good]))]
    age = bell - published[good[start]]
    raw = 1.2533 * (total[stop] - total[start]) / 21.
    return np.where((stop >= 21) & (age <= 63 * 1440), np.maximum(raw, floor), np.nan)


def nonzero(a):
    return np.where(np.isfinite(a) & (a != 0), a, np.nan)


@lru_cache
def cost_grid():
    return read("c33", "markets.csv").set_index("market", verify_integrity=True)


@dataclass
class Tape:
    name: str
    data: pd.DataFrame
    bell: np.ndarray
    published: np.ndarray
    active: np.ndarray
    linear: np.ndarray
    unit: np.ndarray
    increment: np.ndarray
    scale: np.ndarray
    fee: np.ndarray
    segment: np.ndarray

    @classmethod
    def load(cls, name):
        data = pd.read_csv(MARKET / "bars" / (name + ".csv"), index_col="date", parse_dates=True)
        b, p = clocks(data)
        active = data.age_hours.eq(0).to_numpy()
        if CLASS[name] == "FX":
            assert data.zone.eq(NY).all() and data.cut.eq("17:00").all()
            assert np.array_equal(active, data.fx_ny.to_numpy(dtype=bool))
        # Prior paired settlement moves the old close into the incoming contract.
        # Unpaired rolls and changes of feed break the segment, including at +h.
        prior = data.close.shift().to_numpy() + data.prev_adjust.to_numpy()
        unit = np.ones(len(data)) if CLASS[name] == "rates" else np.abs(prior) / 1e4
        unit = nonzero(unit)
        raw = data.close.to_numpy() - prior
        valid = (data.segment.eq(data.segment.shift()) & data.index.to_series().diff().dt.days.le(7)).to_numpy()
        seg = np.cumsum(~valid)
        change = np.where(valid & active & np.roll(active, 1), raw / unit, np.nan)
        # Cumulative roll correction for exact multi-day differences, including WTI below zero.
        linear = data.close.to_numpy() - data.prev_adjust.cumsum().to_numpy()
        spec = cost_grid().loc[name]
        scale = rolling_scale(change, p, b, spec.floor)
        return cls(name, data, b, p, active, linear, unit, change, scale, spec.round_trip / scale, seg)

    def locate(self):
        pos = np.searchsorted(self.bell, TIMES, side="right")
        i = pos.clip(1, len(self.bell) - 1)
        ok = ((i == pos) & (self.bell[i - 1] < TIMES) & (self.bell[i] - TIMES <= 7 * 1440)
              & (self.published[i] <= CLIP) & np.isfinite(self.increment[i]) & np.isfinite(self.scale[i]))
        if CLASS[self.name] == "FX":
            ok &= self.bell[i] == CLOSE_NY
        return i, ok

    def after(self, h):
        i = np.arange(len(self.data))
        j = np.minimum(i + h, len(i) - 1)
        ok = ((j == i + h) & (self.segment[j] == self.segment[i]) & self.active[j]
              & (self.published[j] <= CLIP) & ~((self.bell[i] < SPLIT) & (self.published[j] >= SPLIT)))
        diff = self.linear[j] - self.linear[i]
        # Avoid round-off signs for genuinely unchanged marks.
        diff[np.abs(diff) < 1e-11] = 0
        return np.where(ok, diff / (self.unit * self.scale), np.nan), j


def matching(first, scale, ordinary, weekday, eligible=None, offset=21, history=504):
    """Up to three nearest older same-direction moves. No outcome in selection."""
    n = len(first)
    store = np.full((n, 3), -1, dtype=np.int32)
    buckets = np.digitize(np.abs(first), [.5, 1., 2.])
    allowed = ordinary & np.isfinite(first) & np.isfinite(scale) & (first != 0)
    if eligible is not None:
        allowed &= eligible
    for start in range(0, n, 384):
        a = np.arange(start, min(n, start + 384))[:, None]
        b = a - np.arange(offset, history + 1)
        j = np.maximum(0, b)
        vol = np.abs(np.log(scale[a] / scale[j]))
        ok = ((b >= 0) & allowed[j] & (first[a] * first[j] > 0) & (buckets[a] == buckets[j])
              & (vol <= np.log(2.)))
        dist = np.abs(first[a] - first[j]) + .25 * vol + .15 * (weekday[a] != weekday[j])
        dist = np.where(ok, dist, np.inf)
        for k in range(3):
            c = dist.argmin(axis=1)
            row = np.arange(len(c))
            store[a.ravel(), k] = np.where(np.isfinite(dist[row, c]), b[row, c], -1)
            dist[row, c] = np.inf
    return store


def matched_mean(x, ctrl, mask):
    values = np.where(mask, x[ctrl], 0.)
    return values.sum(axis=1) / nonzero(mask.sum(axis=1))


def control_dates(dates, ctrl, mask):
    date = dates.strftime("%Y-%m-%d").to_numpy()
    return np.array(["|".join(date[row[yes]]) for row, yes in zip(ctrl, mask)], dtype=object)


def view(dates, first, after, fee, ctrl, extra=None, keep_dates=True):
    """Pair only where the same controls have the end and the start."""
    valid = np.isfinite(after) & np.isfinite(first) & (first != 0)
    mask = (ctrl >= 0) & valid[ctrl]
    out = {"first": first, "after": np.where(valid, after, np.nan), "cost": fee,
           "controls": mask.sum(axis=1)}
    quantities = {"first": first, "after": after, "cost": fee,
                  "up": (after > 0).astype(float), "down": (after < 0).astype(float)}
    if extra:
        out.update(extra)
        quantities.update({k: extra[k] for k in ("touch", "walk", "hour_close") if k in extra})
    for key, arr in quantities.items():
        out["base_" + key] = matched_mean(arr, ctrl, mask)
    if keep_dates:
        out["donors"] = control_dates(dates, ctrl, mask)
    return pd.DataFrame(out)


def donor_mask(tape, states):
    """Exclude blocked dates, their grid closes and first closes after actual news.

    A Sunday announcement can be reflected in Monday's close. Weekday
    grid membership alone cannot establish an ordinary date.
    """
    ordinary = states.ordinary.reindex(tape.data.index, fill_value=False).to_numpy(copy=True)
    blocked = np.tile(~states.ordinary.to_numpy(), 2)
    stamps = np.concatenate((TIMES[blocked], states.attrs["excluded_utc_minutes"]))
    ix = np.searchsorted(tape.bell, stamps, side="right")
    ordinary[ix[ix < len(ordinary)]] = False
    return ordinary


def daily_panel(tape, states):
    """Create a common US release grid with two fixed intraday clocks."""
    i, ok = tape.locate()
    ordinary = donor_mask(tape, states)
    z = tape.increment / tape.scale
    ctrl = matching(z, tape.scale, ordinary, tape.data.index.weekday.to_numpy())
    panels = {}
    for h in HS:
        after, j = tape.after(h)
        d = view(tape.data.index, z, after, tape.fee, ctrl).iloc[i].reset_index(drop=True)
        valid = ok & ~((TIMES < SPLIT) & (tape.published[j[i]] >= SPLIT))
        d.loc[~valid, ["first", "after"]] = np.nan
        d["bell"] = tape.bell[i]
        d["available"] = tape.published[i]
        d["end"] = tape.bell[j[i]]
        d["end_available"] = tape.published[j[i]]
        d["same_date"] = (tape.data.index[i] == GRID) & (tape.bell[i] <= CLOSE_NY)
        d["announced"] = tape.published[i] <= CLOSE_NY
        d["prior"] = tape.bell[i - 1]
        panels[h] = d
    return panels


def yen_features(tape):
    """Trend and realised volatility end at the preceding 17:00 NY close."""
    dx = pd.Series(tape.increment, index=tape.data.index)
    trend = dx.rolling(21).sum().shift()
    vol = (dx.pow(2).rolling(21).mean() ** .5).shift()
    med = vol.shift().rolling(252, min_periods=126).median()
    return pd.DataFrame({"trend": trend, "vol_ratio": vol / med}).reindex(DAYS)


def timing_table(frame):
    result = {}
    for key in ("prior", "bell", "available", "end", "end_available"):
        result[key + "_utc"] = pd.to_datetime(frame[key], unit="m", utc=True).dt.strftime("%Y-%m-%dT%H:%MZ")
    return pd.DataFrame(result)
