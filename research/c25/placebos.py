"""Shared circular calendar rotations for the complete family, clustered by event date.

The only prices read here are normalised outcome tapes. All markets, their
controls and both entry clocks receive exactly the same year-by-draw offsets.
"""
from __future__ import annotations

from hashlib import sha256
import time

import numpy as np
import pandas as pd
from numba import njit, prange

from config import CACHE, DRAWS, SEED, OUT
from panel import MASTER
from outcomes import K, fill


def rotations(dates=MASTER, n=DRAWS, seed=SEED):
    rng = np.random.default_rng(seed)
    rotated = np.empty((n, len(dates)), np.int32)
    offsets = {}
    for yr in np.unique(dates.year):
        loc = np.flatnonzero(dates.year == yr)
        # Exclude an unchanged or overlapping 21-session block at either end.
        off = rng.integers(25, len(loc) - 24, size=n, dtype=np.int32)
        offsets[int(yr)] = off
        rotated[:, loc] = loc[(off[:, None] + np.arange(len(loc))) % len(loc)]
    if np.unique(rotated[:, [i for i in range(0, len(dates), 257)]], axis=0).shape[0] != n:
        raise ValueError("Duplicate schedule")
    return rotated, pd.DataFrame(offsets)


def lookup(x):
    market = pd.factorize(pd.MultiIndex.from_frame(x[["market", "basis"]]))[0].astype("int32")
    day = x.day.to_numpy(np.int32)
    grid = np.full((market.max() + 1, len(MASTER)), -1, np.int32)
    grid[market, day] = np.arange(len(x), dtype=np.int32)
    return market, day, grid


def flatten(groups):
    lengths = np.array([len(c.ids) for c in groups], np.int32)
    return np.r_[0, np.cumsum(lengths)].astype(np.int32), np.concatenate([c.ids for c in groups])


@njit
def rotated_delta(data, code, day, grid, source, side, amp, opening, rotate, eligible):
    """Hold signal sign, geometry and ex-ante matched dates fixed. Move both outcome legs."""
    delta = np.full((len(source), K), np.nan)
    row = np.empty(K)
    total = np.empty(K)
    count = np.empty(K)
    for i in range(len(source)):
        base = source[i, 0]
        r = grid[code[base], rotate[day[base]]]
        if r < 0:
            continue
        fill(data[r], side[i], amp[i], opening, delta[i])
        total[:] = 0.
        count[:] = 0.
        for j in range(1, source.shape[1]):
            other = source[i, j]
            if other < 0:
                break
            u = grid[code[other], rotate[day[other]]]
            if u < 0:
                continue
            row[:] = np.nan
            fill(data[u], side[i], amp[i], opening, row)
            for k in range(K):
                if np.isfinite(row[k]):
                    total[k] += row[k]
                    count[k] += 1
        for k in range(K):
            if eligible[i, k] and count[k]:
                delta[i, k] -= total[k] / count[k]
            else:
                delta[i, k] = np.nan
    return delta



@njit
def middle(values, weights, lo, hi, total):
    """In-place weighted selection. Midpoint if exactly half the dates lie on either side."""
    goal = total / 2.
    tol = 2e-11 * max(1., total)
    while hi > lo:
        first, mid, last = values[lo], values[(lo+hi)//2], values[hi-1]
        pivot = min(max(first, mid), max(min(first, mid), last))
        i, left, right = lo, lo, hi
        below, at = 0., 0.
        while i < right:
            if values[i] < pivot:
                below += weights[i]
                values[left], values[i] = values[i], values[left]
                weights[left], weights[i] = weights[i], weights[left]
                left += 1
                i += 1
            elif values[i] > pivot:
                right -= 1
                values[right], values[i] = values[i], values[right]
                weights[right], weights[i] = weights[i], weights[right]
            else:
                at += weights[i]
                i += 1
        if below > goal + tol:
            hi = left
        elif below + at < goal - tol:
            lo = right
            goal -= below + at
        elif abs(below - goal) <= tol and left > lo:
            return .5 * (pivot + values[lo:left].max())
        elif abs(below + at - goal) <= tol and right < hi:
            return .5 * (pivot + values[right:hi].min())
        else:
            return pivot
    return np.nan


@njit
def gather(v, w, data, k, days, era, ids, start, stop, years, skip0, skip1):
    """Give each date one unit of weight after metric-specific censoring."""
    n, old, split, dates = 0, 0, 0, 0
    p = start
    while p < stop:
        j = ids[p]
        d, is_early = days[j], era[j] == 0
        skip = years[j] == skip0 or years[j] == skip1
        while p < stop and days[ids[p]] == d:
            z = data[ids[p], k]
            if not skip and np.isfinite(z):
                v[n] = z
                n += 1
            p += 1
        if n > old:
            dates += 1
            unit = 1. / (n-old)
            for j in range(old, n):
                w[j] = unit
            old = n
            if is_early:
                split = n
    return n, split, dates


@njit
def set_medians(delta, days, era, ptr, ids, sums, counts):
    # Keys 23..25 conditional first-touch session, 26..29 terminal return.
    v, w = np.empty(len(days)), np.empty(len(days))
    for g in range(len(ptr)-1):
        for k in range(23, K):
            if counts[0, g, k] == 0:
                continue
            n, split, _ = gather(v, w, delta, k, days, era, ids, ptr[g], ptr[g+1], era, -1, -1)
            if split > 0:
                c = counts[1, g, k]
                sums[1, g, k] = c * middle(v, w, 0, split, c)
            if n > split:
                c = counts[2, g, k]
                sums[2, g, k] = c * middle(v, w, split, n, c)
            c = counts[0, g, k]
            if n == split or split == 0:
                sums[0, g, k] = sums[1, g, k] + sums[2, g, k]
            else:
                sums[0, g, k] = c * middle(v, w, 0, n, c)


@njit
def deletion_medians(data, days, era, ptr, ids, years, exclude):
    """One pair of omitted years per hypothesis, including its own contrast selection."""
    v, w = np.empty(len(days)), np.empty(len(days))
    out = np.full((len(ptr)-1, K), np.nan)
    for g in range(len(ptr)-1):
        for k in range(23, K):
            n, _, count = gather(v, w, data, k, days, era, ids, ptr[g], ptr[g+1], years,
                                 exclude[0, g, k], exclude[1, g, k])
            if count:
                out[g, k] = middle(v, w, 0, n, count)
    return out



@njit
def date_reduce(delta, days, era, ptr, ids, medians=True):
    """Market mean within each date, then equal dates. Counts are dates, not assets."""
    groups = len(ptr) - 1
    sums = np.zeros((3, groups, K))
    counts = np.zeros((3, groups, K), np.int32)
    a = np.empty(K)
    n = np.empty(K)
    for g in range(groups):
        p = ptr[g]
        while p < ptr[g+1]:
            date = days[ids[p]]
            regime = 1 + era[ids[p]]
            a[:] = 0.
            n[:] = 0.
            while p < ptr[g+1] and days[ids[p]] == date:
                event = ids[p]
                for k in range(K):
                    v = delta[event, k]
                    if np.isfinite(v):
                        a[k] += v
                        n[k] += 1
                p += 1
            for k in range(K):
                if n[k] > 0:
                    sums[regime, g, k] += a[k] / n[k]
                    counts[regime, g, k] += 1
        for k in range(K):
            sums[0, g, k] = sums[1, g, k] + sums[2, g, k]
            counts[0, g, k] = counts[1, g, k] + counts[2, g, k]
    if medians:
        set_medians(delta, days, era, ptr, ids, sums, counts)
    return sums, counts


@njit(parallel=True)
def batch(data, code, day, grid, source, side, amp, opening, shifts, eligible,
          days, era, ptr, ids, original):
    result = np.full((len(shifts), 3, len(ptr)-1, K), np.nan, np.float32)
    for b in prange(len(shifts)):
        delta = rotated_delta(data, code, day, grid, source, side, amp, opening, shifts[b], eligible)
        sums, count = date_reduce(delta, days, era, ptr, ids)
        for t in range(3):
            for g in range(len(ptr)-1):
                for j in range(K):
                    n = count[t, g, j]
                    if n > 0 and 2*n >= original[t, g, j]:
                        result[b, t, g, j] = sums[t, g, j] / n
    return result


def paired(x, pairs):
    """Append each predeclared A-minus-B contrast on the same rotation."""
    return np.concatenate((x, x[..., pairs[:, 0], :] - x[..., pairs[:, 1], :]), axis=-2)


def randomisation(null, actual):
    """Two-sided rank about the placebo median. Unusable draws count against the claim."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        center = np.nanmedian(null, axis=0)
        lo, hi = np.nanquantile(null, [.05, .95], axis=0)
    valid = np.isfinite(null)
    greater = (np.abs(null - center) + 1e-7 >= np.abs(actual - center)) | ~valid
    p = (1. + greater.sum(axis=0)) / (1 + len(null))
    p[~np.isfinite(actual)] = np.nan
    return p, valid.sum(axis=0), lo, hi


def bh(values):
    """Benjamini-Hochberg adjusted p values. Missing is outside the declared family."""
    p = np.asarray(values, float)
    ok = np.flatnonzero(np.isfinite(p))
    order = ok[np.argsort(p[ok], kind="stable")]
    m = len(ok)
    q = np.full_like(p, np.nan)
    q[order] = np.minimum(1., np.minimum.accumulate(
        (p[order] * m / np.arange(1, m+1))[::-1])[::-1])
    return q


def inference(x, events, matches, result, cells, nbase, pairs, *, reuse=False, n=DRAWS):
    start = time.monotonic()
    code, day, grid = lookup(x)
    days, era = day[events], x.era.to_numpy(np.int32)[events]
    if np.any(np.diff(days) < 0):
        raise ValueError("Sort events by date before clustering")
    source = np.column_stack([events, matches]).astype(np.int32)
    side, amp = x.sign.to_numpy()[events], np.abs(x.z.to_numpy()[events])
    ptr, ids = flatten(cells[:nbase])
    delta = result.raw[:, :K] - result.control
    eligible = np.isfinite(delta)
    observed, count = date_reduce(delta, days, era, ptr, ids)
    obs = paired(np.divide(observed, count, out=np.full_like(observed, np.nan), where=count > 0), pairs)
    support = np.concatenate([count, np.minimum(count[:, pairs[:, 0]], count[:, pairs[:, 1]])], axis=1)
    shifts, offsets = rotations(n=n)
    offsets.to_csv(OUT / "rotations.csv.gz", index_label="draw", compression={"method": "gzip", "mtime": 0})
    digest = sha256()
    for z in (result.data, source, side, amp, code, day, shifts, ptr, ids, pairs, eligible):
        digest.update(np.ascontiguousarray(z).view(np.uint8))
    cache = CACHE / f"null-{result.entry}-{digest.hexdigest()}.npz"
    if reuse and cache.exists():
        with np.load(cache, allow_pickle=False) as z:
            return {k: z[k] for k in z}
    # Verify every actual test via the same transformation at shift zero.
    original = rotated_delta(result.data, code, day, grid, source, side, amp,
                             result.entry == "open", np.arange(len(MASTER), dtype=np.int32), eligible)
    np.testing.assert_allclose(delta, original, atol=1e-10, equal_nan=True)
    null = np.empty((n, 3, nbase, K), dtype=np.float32)
    for left in range(0, n, 100):
        right = min(n, left + 100)
        null[left:right] = batch(result.data, code, day, grid, source, side, amp,
                                 result.entry == "open", shifts[left:right], eligible,
                                 days, era, ptr, ids, count)
        print(f"{result.entry} · {right}/{n} common calendar rotations · "
              f"{time.monotonic()-start:.1f}s", flush=True)
    outputs = dict(effect=obs, n_match=support)
    for key in ("p", "draws", "null05", "null95"):
        outputs[key] = np.full_like(obs, np.nan)
    # Avoid a second full copy when appending paired contrasts.
    for t in range(3):
        values = paired(null[:, t], pairs)
        for i in range(0, len(cells), 64):
            ix = slice(i, i + 64)
            stats = randomisation(values[:, ix], obs[t, ix])
            for k, val in zip(("p", "draws", "null05", "null95"), stats):
                outputs[k][t, ix] = val
    np.savez_compressed(cache, **outputs)
    return outputs

@njit(parallel=True)
def few_draws(data, code, day, grid, sign, amp, opening, specs, shifts):
    """Unpaired supplementary reference for single-market rows, even without a match."""
    out = np.full((len(shifts), len(specs)), np.nan, np.float32)
    for t in prange(len(specs)):
        k, required = specs[t, 0], specs[t, 1]
        row, buf = np.empty(K), np.empty(9)
        for draw in range(len(shifts)):
            n = 0
            for pos in range(2, required+2):
                b = specs[t, pos]
                r = grid[code[b], shifts[draw, day[b]]]
                if r >= 0:
                    row[:] = np.nan
                    fill(data[r], sign[b], amp[b], opening, row)
                    if np.isfinite(row[k]):
                        buf[n] = row[k]
                        n += 1
            if 2*n >= required:
                out[draw, t] = np.median(buf[:n]) if k >= 23 else np.mean(buf[:n])
    return out


def sparse_reference(x, result, specs, actual):
    code, day, grid = lookup(x)
    shifts = rotations()[0]
    null = few_draws(result.data, code, day, grid, x.sign.to_numpy(), x.z.abs().to_numpy(),
                     result.entry == "open", np.array(specs, np.int32), shifts)
    return randomisation(null, np.asarray(actual))[:2]
