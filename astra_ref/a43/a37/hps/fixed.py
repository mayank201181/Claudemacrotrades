"""Point-in-time calibration and serial-dependence-aware inference for hit indicators.

All rates are fractions. Calendar dates, instrument quote times and fixing eligibility
are supplied by the caller. Conditional inference treats the resulting sequence of
walk-forward decisions as the observed strategy path, conditional on its training.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

Float = NDArray[np.float64]
NAN = float("nan")
Z = 1.959963984540054


@dataclass(frozen=True)
class FixedOptions:
    calibration: Literal["walk_forward", "in_sample"] = "walk_forward"
    inference: Literal["block", "nonoverlap"] = "block"
    strike: Literal["forward", "spot"] = "forward"
    alignment: Literal["matched", "daily"] = "matched"
    draws: int = 500
    seed: int = 20261202


def rng_for(seed: int, *keys: object) -> np.random.Generator:
    key = "|".join(str(k) for k in (seed, *keys)).encode()
    return np.random.default_rng(int.from_bytes(hashlib.sha256(key).digest()[:8], "little"))


def bh(pvalues: ArrayLike) -> Float:
    """Benjamini–Hochberg adjusted p, ignoring unavailable tests."""
    p = np.asarray(pvalues, float)
    q = np.full(p.shape, np.nan)
    idx = np.flatnonzero(np.isfinite(p))
    if len(idx):
        rank = idx[np.argsort(p[idx], kind="stable")]
        scaled = p[rank] * len(rank) / np.arange(1, len(rank) + 1)
        q[rank] = np.minimum(1, np.minimum.accumulate(scaled[::-1])[::-1])
    return q


def terminal_moves(x: ArrayLike, tenor: int, rates: bool = False) -> Float:
    """Return signed bp or percent changes. A zero initial *yield* is valid."""
    v = np.asarray(x, float)
    start, end = v[:-tenor], v[tenor:]
    if rates:
        return (end - start) * 100
    return 100 * np.divide((end - start), np.abs(start),
                     out=np.full(len(start), np.nan), where=(start != 0))


def legacy_calibration(moves: Float, target: float, rates: bool) -> tuple[int, float]:
    """Snapshot calibration, including its post-bracket rounding and early exit."""
    if not len(moves) or not np.isfinite(target):
        return 1, NAN
    sign = 1 if np.sum(moves >= .01) >= np.sum(moves <= -.01) else -1
    v = sign * moves
    if (v >= .01).mean() <= target:
        return sign, .01
    lo, hi = 0., 200. if rates else 30.
    for _ in range(20):
        mid = (lo + hi) / 2
        hr = (v >= mid).mean()
        if hr > target:
            lo = mid
        else:
            hi = mid
        if abs(hr - target) < .01:
            break
    return sign, np.floor((lo + hi) * 5 + .5) / 10


def calibrated(moves: Float, target: float) -> tuple[int, float]:
    """Choose the more prevalent sign and the reachable positive strike nearest target."""
    v = moves[np.isfinite(moves)]
    if not len(v) or not np.isfinite(target) or not 0 <= target <= 1:
        return 1, NAN
    sign = 1 if (v >= .01).sum() >= (v <= -.01).sum() else -1
    v = np.sort(sign * v)
    if (v >= .01).mean() <= target:
        return sign, .01
    cut = np.clip(int(np.floor(len(v) * (1 - target))), 0, len(v) - 1)
    value = max(.01, float(v[cut]))
    choices = np.array([value, np.nextafter(value, np.inf)])
    counts = len(v) - np.searchsorted(v, choices, side="left")
    return sign, float(choices[np.argmin(np.abs(counts / len(v) - target))])


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return NAN, NAN
    p, denom = k / n, 1 + Z * Z / n
    mid = (p + Z * Z / (2 * n)) / denom
    half = Z / denom * np.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return float(max(0, mid - half)), float(min(1, mid + half))


def hac_se(influence: ArrayLike, lag: int) -> float:
    """Bartlett HAC on equally spaced starts, with 1/n autocovariance divisor."""
    v = np.asarray(influence, dtype=float)
    v = v - np.mean(v)
    n = len(v)
    lag = min(lag, n - 1)
    if n <= 1 or lag < 0:
        return NAN
    # Prefix sums of overlapping, zero-padded length-(lag+1) sums recover Bartlett HAC.
    width = lag + 1
    padded = np.pad(v, (width - 1, width - 1))
    cs = np.r_[0., np.cumsum(padded)]
    sums = cs[width:] - cs[:-width]
    return float(np.sqrt(np.dot(sums, sums) / width) / n)


@dataclass
class Blocks:
    size: int
    width: int
    starts: NDArray[np.int64]

    @classmethod
    def draw(cls, n: int, t: int, draws: int, rng: np.random.Generator) -> Blocks:
        width = max(1, min(t, n))
        return cls(n, width, rng.integers(n, size=(draws, (n + width - 1) // width)))

    def sums(self, values: ArrayLike) -> Float:
        """Circular moving blocks; truncate last block to exactly n observations."""
        v = np.asarray(values, dtype=float)
        cs = np.r_[0., np.cumsum(np.r_[v, v[:self.width]])]
        idx = self.starts
        width = self.width
        total = (cs[idx + width] - cs[idx]).sum(axis=1)
        tail = self.size - (idx.shape[1] - 1) * width
        return total + cs[idx[:, -1] + tail] - cs[idx[:, -1] + width]

    def tail_sums(self, values: ArrayLike, tail: int) -> Float:
        """Sum last tail positions of each identical full circular-bootstrap path."""
        v = np.asarray(values, dtype=float)
        cs = np.r_[0., np.cumsum(np.r_[v, v[:self.width]])]
        before = self.size - tail
        complete, partial = divmod(before,self.width)
        old = self.starts[:,:complete]
        prefix = (cs[old+self.width] - cs[old]).sum(axis=1)
        if partial:
            old = self.starts[:,complete]
            prefix += cs[old+partial] - cs[old]
        return self.sums(v) - prefix


def ratio(x: ArrayLike, y: ArrayLike) -> Float:
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return np.divide(x, y, out=np.full_like(x, np.nan), where=(y > 0))


def centered_p(samples: ArrayLike, observed: float) -> float:
    """Two-sided basic/centered bootstrap test against zero, plus-one finite-B correction."""
    x = np.asarray(samples, float)
    x = x[np.isfinite(x)]
    if len(x) < 20 or not np.isfinite(observed) or np.ptp(x) < 1e-12:
        return NAN
    return float((1 + (np.abs(x - observed) >= abs(observed) - 1e-12).sum()) / (len(x) + 1))


def block_inference(a: ArrayLike, c: ArrayLike, tenor: int, blocks: Blocks) -> dict[str, float]:
    """Paired ratio intervals and paired test of conditional minus unconditional HR."""
    a, c = np.asarray(a, float), np.asarray(c, float)
    j = a * c
    n, k, b = len(a), int(a.sum()), int(j.sum())
    cond = b / k if k else NAN
    ind = float(c.mean()) if n else NAN
    delta, joint = cond - ind, j.mean()
    wlo, whi = wilson(b, k)
    aj = blocks.sums(a)
    cb = blocks.sums(c) / n
    condboot = ratio(blocks.sums(j), aj)
    valid = condboot[np.isfinite(condboot)]
    # A percentile interval at the boundary is spuriously degenerate.
    estimable = 0 < b < k and n >= 2 * blocks.width and len(valid) >= len(aj) * .8
    clo, chi = np.quantile(valid, [.025, .975]) if estimable else (NAN, NAN)
    var = valid.var(ddof=1) if estimable else NAN
    neff = min(k, cond * (1 - cond) / var) if var > 0 else NAN
    z = (j - cond * a) / a.mean() if k else np.full(n, np.nan)
    se = hac_se(z, tenor - 1)
    delta_se = hac_se(z - (c - ind), tenor - 1)
    valid_test = n >= 2 * blocks.width and estimable
    return dict(n_windows=n, anchor_hits=k, both_hits=b, hr=cond, ind_hr=ind, joint_hr=joint,
                wilson_lo=wlo, wilson_hi=whi, hac_lo=max(0., cond - Z * se) if estimable else NAN,
                hac_hi=min(1., cond + Z * se) if estimable else NAN,
                block_lo=clo, block_hi=chi, n_eff=neff,
                block_p=centered_p(condboot - cb, delta) if valid_test else NAN,
                hac_difference_significant=float(abs(delta) > Z * delta_se) if valid_test else NAN)


def divergence_inference(a: Float, c: Float, recent: NDArray[np.bool_], tenor: int,
                         draws: int, rng: np.random.Generator) -> tuple[float, float]:
    """Pooled circular-block null for unchanged joint process: same nested recent/full windows.

    The real recent period is the suffix after filtering pair calendars. Simulated
    test windows inherit clustered hits from the full history under stationarity.
    """
    n0, n1 = int((~recent).sum()), int(recent.sum())
    if min(n0, n1) < 2 * tenor or a[recent].sum() < 5 or a[~recent].sum() < 5:
        return NAN, NAN
    blocks = Blocks.draw(len(a),tenor,draws,rng)
    j = a*c
    delta = j[recent].sum()/a[recent].sum() - j.sum()/a.sum()
    pooled = (ratio(blocks.tail_sums(j,n1), blocks.tail_sums(a,n1))
              - ratio(blocks.sums(j), blocks.sums(a)))
    good = pooled[np.isfinite(pooled)]
    if len(good)<.8*draws or np.ptp(good)<1e-12:
        return float(delta), NAN
    p = (1+np.sum(np.abs(good)>=abs(delta)-1e-12))/(1+len(good))
    return float(delta), float(p)


def shift_statistics(a: ArrayLike, c: ArrayLike, recent: NDArray[np.bool_], t: int,
                     uniforms: Float, weights: Float | None = None) -> tuple[Float, Float, Float, int]:
    """Exact circular cross-correlations evaluated at 500 sampled nonzero multiples of T.
    Uniform variates are shared across candidates, so dates with the same calendars move together.
    """
    a, c = np.asarray(a, float), np.asarray(c, float)
    n = len(a)
    nshift = (n - 1) // t
    if nshift < 1 or a.sum() == 0:
        empty = np.full(len(uniforms), np.nan)
        return empty, empty.copy(), empty.copy(), 0
    ix = (1 + (uniforms * nshift).astype(int)) * t
    # sum roll(a,k) * b = IFFT(FFT(b)*conj(FFT(a)))[k]
    fa = np.fft.rfft(a).conj()
    def cross(b: Float) -> Float:
        return np.fft.irfft(np.fft.rfft(b) * fa, n)[ix]
    full = np.rint(cross(c)) / a.sum()
    short = ratio(np.rint(cross(c * recent)), np.rint(cross(recent.astype(float))))
    weighted = cross(c * weights) / n if weights is not None else np.full(len(ix), np.nan)
    return full - c.mean(), short - full, weighted, nshift


def placebo_pass(observed: float, placebo: Float, absolute: bool = True) -> tuple[float, float]:
    v = placebo[np.isfinite(placebo)]
    if len(v) < 20 or not np.isfinite(observed):
        return NAN, NAN
    cutoff = float(np.quantile(np.abs(v) if absolute else v, .95))
    score = abs(observed) if absolute else observed
    return cutoff, float(score > cutoff + 1e-12)


def walk_forward(anchor_moves: Float, candidate_moves: Float, dates: NDArray,
                 expiries: NDArray, evaluation_start: np.datetime64, tenor: int,
                 years: int, anchor_sign: int, anchor_strike: float,
                 rates: bool, legacy_move: bool = False,
                 regimes: NDArray | None = None,
                 options: FixedOptions = FixedOptions(),
                 native_target: tuple[NDArray, NDArray, Float] | None = None) -> dict[str, Float]:
    """Each fold scores the next T common-calendar starts with parameters frozen at entry.

    Both training endpoints must have been observable. The past 'years' is measured
    in calendar years, and only complete paired windows are included in calibration.
    Optional regimes must already have been lagged to information available at entry.
    A training Brier forecast is frozen using only outcomes matured by the fold date.
    """
    import pandas as pd
    n = len(dates)
    valid = np.isfinite(anchor_moves) & np.isfinite(candidate_moves)
    ah = (anchor_sign * anchor_moves >= anchor_strike).astype(float)
    out = {key: np.full(n, np.nan) for key in
           ("anchor", "candidate", "move", "sign", "train_n", "joint_base", "joint_regime")}
    first = int(np.searchsorted(dates, evaluation_start))
    if not valid.any():
        return out
    if regimes is not None:
        powers = np.array([64,16,4,1])
        state_code = (regimes + 1) @ powers
        all_states = (np.arange(256)[:,None] // powers) % 4
        match = (((all_states[:,None,:] == all_states[None,:,:]) &
                  (all_states[:,None,:] > 0)).sum(axis=2) >= 3).astype(float)
    for start in range(first, n, tenor):
        timestamp = pd.Timestamp(dates[start])
        prior_start = (timestamp - pd.DateOffset(years=years)).to_datetime64()
        begin = int(np.searchsorted(dates, prior_start))
        stop = int(np.searchsorted(expiries, dates[start], side="right"))
        if options.calibration == "in_sample":
            begin, stop = first, n
        train = np.flatnonzero(valid[begin:stop]) + begin
        if len(train) < max(126, 2 * tenor):
            continue
        ix = np.arange(start, min(n, start + tenor))
        ix = ix[valid[ix]]
        if options.inference == "nonoverlap":
            ix = ix[ix == start]
        if not len(ix):
            continue
        target = float(ah[train].mean())
        if native_target is not None:
            native_entries, native_ends, native_hits = native_target
            native_lo = np.searchsorted(native_entries, prior_start)
            native_hi = np.searchsorted(native_ends, dates[start], side="right")
            if native_hi <= native_lo:
                continue
            target = float(native_hits[native_lo:native_hi].mean())
        if target <= 0 or target >= 1:
            continue
        if legacy_move:
            sign, strike = legacy_calibration(candidate_moves[train], target, rates)
        else:
            sign, strike = calibrated(candidate_moves[train], target)
        out["anchor"][ix] = ah[ix]
        out["candidate"][ix] = sign * candidate_moves[ix] >= strike
        out["sign"][ix] = sign
        out["move"][ix] = strike
        out["train_n"][ix] = len(train)
        if regimes is None:
            continue
        hist_joint = ah[train] * (sign * candidate_moves[train] >= strike)
        base = hist_joint.mean()
        out["joint_base"][ix] = base
        out["joint_regime"][ix] = base
        u, lookup = np.unique(state_code[ix], return_inverse=True)
        totals = np.bincount(state_code[train], minlength=256)
        hits = np.bincount(state_code[train], weights=hist_joint, minlength=256)
        eligible_n = (totals * match[u]).sum(axis=1)
        forecast = np.divide((hits * match[u]).sum(axis=1), eligible_n,
                             out=np.full(len(u), base), where=eligible_n > 10)
        out["joint_regime"][ix] = forecast[lookup]
    return out
