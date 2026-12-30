"""Equal-risk marks, excursions, competing touches and analytic zero-drift controls."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
from numba import njit
from scipy.special import erfc

from config import DIR_H, VOL_H, SEED

# Location in a tape. All movements and extrema relative to the event close, in N.
GAP, VOL, PRICE_SD, GRID = 4, 5, 8, 9
PRIOR, IMPLIED = 39, 40
WIDTH = 41
PRIMARY = ([f"mean_{h}" for h in DIR_H] + [f"same_{h}" for h in DIR_H] +
           [f"fade_{h}" for h in DIR_H] + ["full", "half", "one", "race_full", "race_half"] +
           [f"rv_prior_{h}" for h in VOL_H] + [f"rv_iv_{h}" for h in VOL_H] +
           ["t_full", "t_half", "t_one"] + [f"median_{h}" for h in DIR_H])
K = len(PRIMARY)
P = {key: i for i, key in enumerate(PRIMARY)}
NAMES = PRIMARY + ["mae_follow", "mae_fade", "from_entry",
                   "ambiguous_full", "ambiguous_half", "neither_full", "neither_half"]
UNITS = {name: ("N" if name.startswith(("mean_", "median_")) else "sessions" if name.startswith("t_") else "ratio minus one" if name.startswith("rv_")
                else "net share" if name.startswith("race_") else "share") for name in PRIMARY}


def tape(x, entry):
    """Forward sessions 1..h for both clocks. Never straddle a segment or the split."""
    # Last row is the all-missing sentinel for market holidays and absent controls.
    a = np.full((len(x) + 1, WIDTH), np.nan)
    cc, nn, op = x.close, x.normal, x.open.shift(-1)
    valid = lambda h: x.segment.eq(x.segment.shift(-h)) & x.era.eq(x.era.shift(-h))
    gap = (op - cc) / nn
    start = cc if entry == "close" else op
    a[:-1, GAP] = gap.where(valid(1))
    a[:-1, PRIOR] = x.rv_prior
    a[:-1, IMPLIED] = x.iv
    for j, h in enumerate(DIR_H):
        a[:-1, j] = ((cc.shift(-h) - start) / nn).where(valid(h))
    # Work with the new contract's own opening price on an incoming session.
    first_d = cc.shift(-1) - start
    native_start = x.native_close.shift(-1) - first_d
    first_pct = (100 * first_d / native_start).where(
        native_start.gt(0) & x.native_close.shift(-1).gt(0))
    first_r = first_pct.where(x.asset.ne("Rates"), first_d)
    sq = x["return"].pow(2)
    # Includes session h, excludes event t. For open omit only the initial overnight.
    for j, h in enumerate(VOL_H):
        later = sq.rolling(h - 1).sum().shift(-h)
        a[:-1, VOL+j] = np.sqrt((first_r.pow(2) + later) * (252 / h)).where(valid(h))
    later_d2 = cc.diff().pow(2).rolling(9).sum().shift(-10)
    a[:-1, PRICE_SD] = (np.sqrt((first_d.pow(2) + later_d2) / 10) / nn).where(valid(10))
    good_path = valid(10) & start.notna()
    for k in range(10):
        for j, v in enumerate((x.open, x.high, x.low)):
            f = v.shift(-k-1)
            good_path &= f.notna()
            a[:-1, GRID + 3*k + j] = ((f - cc) / nn).to_numpy()
    a[np.flatnonzero(~good_path), GRID:PRIOR] = np.nan
    return a


@njit(inline="always")
def hit_step(opening, extreme, barrier, day, is_open):
    """A gap comes first. We never infer an intraday order from a closing price."""
    if opening >= barrier:
        return 0 if is_open and day == 1 else 2*day
    if extreme >= barrier:
        return 2*day + 1
    return 99


@njit
def fill(row, s, z, is_open, out):
    """A common primitive used for original, matched and rotated dates."""
    for j in range(4):
        a = row[j] * s
        out[j] = a
        out[26+j] = a
        if np.isfinite(a):
            out[4+j] = 1. if a > 0 else 0.
            out[8+j] = 1. if a < 0 else 0.
    for j in range(3):
        if row[PRIOR] > 0:
            out[17+j] = row[VOL+j] / row[PRIOR] - 1
        if row[IMPLIED] > 0:
            out[20+j] = row[VOL+j] / row[IMPLIED] - 1
    if not np.isfinite(row[GRID]):
        return
    f, h, e = 99, 99, 99
    hi, lo = -np.inf, np.inf
    for k in range(10):
        start = GRID + k * 3
        op = row[start] * s
        mx = row[start + (1 if s > 0 else 2)] * s
        mn = row[start + (2 if s > 0 else 1)] * s
        hi = max(hi, mx)
        lo = min(lo, mn)
        if f == 99:
            f = hit_step(-op, -mn, z, k+1, is_open)
        if h == 99:
            h = hit_step(-op, -mn, z/2, k+1, is_open)
        if e == 99:
            e = hit_step(op, mx, 1., k+1, is_open)
    out[12], out[13], out[14] = 1. * (f < 99), 1. * (h < 99), 1. * (e < 99)
    out[15] = 1. if e < f else -1. if f < e else 0.
    out[16] = 1. if e < h else -1. if h < e else 0.
    out[23] = f // 2 if f < 99 else np.nan
    out[24] = h // 2 if h < 99 else np.nan
    out[25] = e // 2 if e < 99 else np.nan
    if len(out) > K:
        entry = row[GAP] * s if is_open else 0.
        out[30], out[31] = max(0., entry - lo), max(0., hi - entry)
        out[32] = 1. * (hi >= entry + 1.)
        out[33] = 1. * (e == f and f < 99)
        out[34] = 1. * (e == h and h < 99)
        out[35] = 1. * (e == f and f == 99)
        out[36] = 1. * (e == h and h == 99)


@njit
def measure(a, ids, sign, size, is_open, width):
    out = np.full((len(ids), width), np.nan)
    for i in range(len(ids)):
        fill(a[ids[i]], sign[i], size[i], is_open, out[i])
    return out


def walk(distance, variance):
    """P(max W >= d) with variance time, including an already reached level."""
    d, t = np.broadcast_arrays(np.asarray(distance, float), np.asarray(variance, float))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(d <= 0, 1., erfc(d / np.sqrt(2*t)))


def exit_upper(lower, upper, variance):
    """Probability of the upper exit first, by the horizon, from the heat equation."""
    a, b, t = np.broadcast_arrays(lower, upper, variance)
    width = np.where(a + b > 0, a + b, 1.)
    r = a / width
    # Fourier series is used on the interior. If the interval is extremely
    # wide, reflection at the far side has negligible mass within the horizon.
    result = r.copy()
    for j in range(1, 49):
        jp = j * np.pi
        result += (2 * (-1.)**j / jp) * np.sin(jp * r) * np.exp(-.5 * t * (jp/width)**2)
    result = np.where(width > 15*np.sqrt(t), walk(b, t), result)
    return np.where(a <= 0, 0., np.where(b <= 0, 1., np.clip(result, 0., 1.)))


def path_controls(x, ids, a, entry):
    z = np.abs(x.z.to_numpy()[ids])
    offset, clock = np.zeros(len(z)), np.ones(len(z))
    if entry == "open":
        offset = x.sign.to_numpy()[ids] * a[ids, GAP]
        clock = x.first_fraction.to_numpy()[ids]
    var = 9 + clock
    realized_var = 10 * a[ids, PRICE_SD] ** 2
    d = {"full": z + offset, "half": z/2 + offset, "one": 1 - offset}
    result = {}
    for key, dist in d.items():
        result["rw_" + key] = walk(dist, var)
        result["rvwalk_" + key] = walk(dist, realized_var)
        result["gap_" + key] = (dist <= 0).astype(float)
        result["rw_days_" + key] = np.stack(
            [np.asarray(dist <= 0, float)] + [walk(dist, k + clock) for k in range(10)], axis=1)
        if key != "one":
            up = exit_upper(dist, d["one"], var)
            down = exit_upper(d["one"], dist, var)
            result["rw_one_before_" + key] = up
            result["rw_" + key + "_before"] = down
            result["rw_race_" + key] = up - down
    return result


@dataclass
class Outcomes:
    entry: str
    data: np.ndarray
    raw: np.ndarray
    control: np.ndarray
    ref: dict
    cost: np.ndarray
    other_cost: np.ndarray
    iv_cost: np.ndarray

    def matched(self, j):
        return np.isfinite(self.raw[:, j]) & np.isfinite(self.control[:, j])


def avg(data, axis=0):
    n = np.isfinite(data).sum(axis=axis)
    return np.divide(np.nansum(data, axis=axis), n, out=np.full(n.shape, np.nan), where=n > 0)


def evaluate(x, events, matches, entry):
    data = tape(x, entry)
    side = x.sign.to_numpy()[events]
    amp = np.abs(x.z.to_numpy()[events])
    raw = measure(data, events, side, amp, entry == "open", len(NAMES))
    other = np.stack([measure(data, m, side, amp, entry == "open", K) for m in matches.T])
    ctrl = avg(other)
    cost = np.r_[x.cost.to_numpy(), np.nan]
    cc = np.where(np.isfinite(other), cost[matches.T, None], np.nan)
    iv_hurdle = np.r_[x.iv_cost.to_numpy() / x.iv.to_numpy(), np.nan]
    cc[:, :, 20:23] = np.where(np.isfinite(other[:, :, 20:23]),
                                iv_hurdle[matches.T, None], np.nan)
    ref = path_controls(x, events, data, entry)
    iv = x.iv.iloc[events].to_numpy()
    iv_cost = x.iv_cost.iloc[events].to_numpy() / iv
    return Outcomes(entry, data, raw, ctrl, ref, cost[events], avg(cc), iv_cost)


@lru_cache(None)
def discrete_maxima():
    """A close-grid comparison for fixing histories, never mixed with OHLC."""
    rng = np.random.default_rng(SEED)
    moves = rng.standard_normal((131072, 10)).cumsum(axis=1)
    return np.sort(moves.max(axis=1))


def discrete_walk(distance):
    m = discrete_maxima()
    return 1. - np.searchsorted(m, distance) / len(m)
