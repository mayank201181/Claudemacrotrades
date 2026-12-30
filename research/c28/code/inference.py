"""Synchronized whole-path timing placebos and date-clustered calibration."""
from __future__ import annotations

import ctypes
from functools import lru_cache
from pathlib import Path
import subprocess

import numpy as np
from scipy.fft import irfft, rfft
from scipy.stats import binomtest

from inputs import WORK, YEAR0, YEARS, SLOTS, N, SPLIT

SEED = 20261227
DRAWS = 2000
_rng = np.random.default_rng(SEED)
# Row 0 is identity. Each draw uses a common calendar lag in each year for
# *all* markets, dates, maturities, directions, controls and features.
LAGS = np.vstack((np.zeros(YEARS, np.int32),
                  _rng.integers(1, SLOTS, size=(DRAWS, YEARS), dtype=np.int32)))
SIGNS = _rng.choice(np.array([-1., 1.]), (DRAWS, YEARS*2))
YEAR_IDX = np.arange(YEARS)


def divide(num, den):
    a, b = np.broadcast_arrays(num, den)
    return np.divide(a, b, out=np.full(a.shape, np.nan), where=b > 1.e-10)


@lru_cache(None)
def mapping():
    slots = np.arange(SLOTS, dtype=np.int32)
    starts = (SLOTS * YEAR_IDX).astype(np.int32)
    return (((LAGS[:, :, None] + slots) % SLOTS) +
            starts[None, :, None]).reshape(DRAWS+1, N)


def compile_engine():
    src = Path(__file__).with_name("rotate.cpp")
    dst = WORK / "rotation.so"
    WORK.mkdir(parents=True, exist_ok=True)
    subprocess.run(["g++", "-std=c++17", "-O3", "-fPIC", "-shared",
                    str(src), "-o", str(dst)], check=True)
    return dst


@lru_cache(None)
def library():
    lib = ctypes.CDLL(str(WORK / "rotation.so"))
    integer, ptr = ctypes.c_int, ctypes.c_void_p
    lib.barrier_counts.argtypes = [integer, integer, ptr, ptr, ptr, ptr, ptr]
    lib.level_counts.argtypes = [integer, integer, ptr, ptr, integer, ptr, ptr, ptr]
    lib.barrier_counts.restype = lib.level_counts.restype = None
    return lib


def panel(slots, values, fill=np.nan, dtype=float):
    z = np.full((N,) + values.shape[1:], fill, dtype=dtype)
    z[slots] = values
    return z


def rotate_grid(slots, paths, valid, sigma_h, nonoverlap, fitted, carry):
    hist = panel(slots, np.where(valid[:, None], paths, np.nan))
    width = panel(slots, np.where(valid, sigma_h, np.nan))
    groups = (1 + 2*nonoverlap.astype(int) + 4*fitted.astype(int) +
              8*(np.abs(carry) >= .03) + 16*(carry < 0))
    bits = panel(slots, groups, 0, np.int32)
    assert hist.shape == (N, 3) and bits.shape == width.shape == (N,)
    dst = np.zeros((DRAWS+1, 4, 5, 6))
    library().barrier_counts(N, len(dst), mapping().ctypes.data, hist.ctypes.data,
                             width.ctypes.data, bits.ctypes.data, dst.ctypes.data)
    return dst


def rotate_levels(slots, paths, target, control, distance):
    hist = panel(slots, paths)
    pair = np.ascontiguousarray(np.stack((slots[target], slots[control]), axis=1), np.int32)
    gap = np.ascontiguousarray(distance, np.float64)
    assert hist.shape == (N, 15) and pair.shape == (len(gap), 2)
    dst = np.zeros((DRAWS+1, 2, 5))
    library().level_counts(N, len(dst), mapping().ctypes.data, hist.ctypes.data, len(pair),
                           pair.ctypes.data, gap.ctypes.data, dst.ctypes.data)
    return dst


def weighted_rotations(slots, weights, outcomes):
    """For each weight and outcome, exact per-year circular correlation.

    Use a separate observation indicator to renormalize shifted weights.
    Both arrays have time on axis 0. Output [weight, outcome, draw].
    """
    def freq(a):
        return rfft(panel(slots, a, 0.).T.reshape(a.shape[1], YEARS, SLOTS), axis=2)
    u, v = freq(weights), freq(outcomes)
    parts = []
    for start in range(0, len(u), 8):
        z = irfft(np.conj(u[start:start+8, None]) * v[None], n=SLOTS, axis=-1)
        parts.append(z[:, :, YEAR_IDX, LAGS].sum(axis=-1))
    return np.concatenate(parts, axis=0)


def timing(draws, observed=None):
    """Two-sided, centred on the shifted distribution. Missing draws count against."""
    if draws is None:
        return 1., np.nan, 0
    a = np.asarray(draws)
    if observed is not None:
        np.testing.assert_allclose(a[0], observed, atol=1.e-8, equal_nan=True)
    if a.shape != (DRAWS + 1,) or not np.isfinite(a[0]):
        return 1., np.nan, 0
    good = np.isfinite(a[1:])
    if not good.any():
        return 1., np.nan, 0
    mid = np.nanmean(a)
    extreme = np.abs(a[1:] - mid) >= abs(a[0] - mid) - 1.e-11
    return (1 + int((extreme | ~good).sum())) / (DRAWS+1), mid, int(good.sum())


def score_test(block, score, weight=None):
    """Null-imposed wild signs on common calendar half-years, all dates together.

    Sum within a date first for pooled data. Scores can be influences of a
    paired difference. The interval uses the recentered wild distribution.
    """
    if not len(block):
        return 1., np.nan, 0
    weight = np.ones(len(block)) if weight is None else weight
    score = np.asarray(score)
    if not np.isfinite(score).all():
        raise ValueError("Nonfinite score")
    y = np.bincount(block, score, minlength=YEARS*2)
    w = np.bincount(block, weight, minlength=YEARS*2)
    total = w.sum()
    if total <= 0:
        return 1., np.nan, 0
    active = np.flatnonzero((w > 0) | (np.abs(y) > 0))
    m = len(active)
    signs = SIGNS if m == len(y) else SIGNS[:, active]
    mu = y.sum() / total
    z = signs @ y[active] / total
    p = (1 + np.count_nonzero(np.abs(z) >= abs(mu)-1.e-12)) / (1 + DRAWS)
    err = z - (signs @ w[active]) * mu / total
    half = np.quantile(np.abs(err), .95) * np.sqrt(m/(m-1)) if m > 1 else np.nan
    return float(p), float(half), m


def bh(p):
    p = np.asarray(p, float)
    if not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("Invalid probability")
    j = p.argsort(kind="stable")
    res = np.empty(len(p))
    res[j] = np.minimum.accumulate((p[j] * len(p) / np.arange(1, len(p)+1))[::-1])[::-1]
    return res.clip(0., 1.)


def best_years(year, score, weight, effect, endyear=None):
    """Drop two largest entry-year contributions in the observed direction."""
    years = np.unique(year)
    if len(years) <= 2:
        return "", np.nan
    annual = np.bincount(year - YEAR0, score, minlength=YEARS)
    j = np.argsort(-np.sign(effect) * annual[years - YEAR0], kind="stable")[:2]
    chosen = years[j]
    use = ~np.isin(year, chosen)
    if endyear is not None:
        use &= ~np.isin(endyear, chosen)
    stress = score[use].sum() / weight[use].sum() if weight[use].sum() > 0 else np.nan
    return "/".join(map(str, chosen)), stress


@lru_cache(maxsize=50000)
def binomial(k, n, p):
    if not (0 <= k <= n and n and 0 <= p <= 1):
        return np.nan
    return float(binomtest(k, n, p).pvalue)


def stable(a, b, n0, n1):
    return n0 >= 20 and n1 >= 20 and a*b > 0


def grade(q, early, late, ne, nl, effect, match, matched_n, n):
    """Reversal overrides a gate tally. Thin evidence cannot be promoted."""
    holds = stable(early, late, ne, nl) and effect * early > 0
    beats = (matched_n >= 20 and matched_n >= .5 * n and
             np.isfinite(match) and match*effect > 0)
    luck = q <= .10
    count = int(luck) + int(holds) + int(beats)
    if np.isfinite(early) and np.isfinite(late) and early * late < 0:
        letter = "D"
    elif n < 20:
        letter = "C"
    else:
        letter = "A" if count == 3 else "B" if count == 2 else "C"
    return letter, bool(luck), bool(holds), bool(beats)


def num_text(value):
    return f"{100*value:+.2f}" if np.isfinite(value) else "unavailable"


def explain(row):
    if row["grade"] in ("A", "B"):
        return ""
    if not row["n"]:
        return "No eligible observations. No direction or matched evidence to assess."
    if row["grade"] == "D":
        return (f"Early gap {num_text(row['early_effect'])} pt reversed to "
                f"{num_text(row['late_effect'])} pt. Matched gap {num_text(row['match'])} pt. "
                f"Only the period pattern is descriptive (q={row['q']:.3f}).")
    fails = []
    if not row["cut"]:
        fails.append(f"q={row['q']:.3f} exceeds 0.10")
    if not row["holds"]:
        fails.append(f"split {num_text(row['early_effect'])}/{num_text(row['late_effect'])} pt "
                     f"on {row['early_n']}/{row['late_n']} cases")
    if not row["beats"]:
        fails.append(f"matched gap {num_text(row['match'])} pt on {row['matched_n']} cases")
    keep = ("both periods agree" if row["holds"] else
            "matches support it" if row["beats"] else
            "the cut passes" if row["cut"] else "only the raw frequency remains")
    return (f"Full gap {num_text(row['effect'])} pt. " + ", ".join(fails) +
            f". At most, {keep}.")


def split_mask(x):
    return x.yr.to_numpy() < SPLIT
