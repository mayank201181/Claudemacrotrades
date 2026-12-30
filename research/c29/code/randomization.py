"""The null calendar, cluster averaging and multiple testing. No market IO."""

from __future__ import annotations

import numpy as np
from numba import njit

from panel import DRAWS, DATESHIFT, GRID_START, MONTH
from scaling import days, iso

SPLIT = int(days("2019-01-01"))
BREAK = int(days("2015-01-01"))


@njit(cache=True)
def average(a, group, n):
    """Average within a cluster independently for each pseudo rotation."""
    out = np.zeros((n, a.shape[1]), np.float64)
    count = np.zeros((n, a.shape[1]), np.int32)
    for i in range(len(group)):
        g = group[i]
        for j in range(a.shape[1]):
            if np.isfinite(a[i, j]):
                out[g, j] += a[i, j]
                count[g, j] += 1
    for i in range(n):
        for j in range(a.shape[1]):
            out[i, j] = out[i, j] / count[i, j] if count[i, j] else np.nan
    return out


@njit(cache=True)
def random_draws(a, month, shifts, prior, subsequent, early, logsize):
    """For each rotation compute mean, expected-sign share and slope per real date.

    Adjacent holidays may be missing. Require at least 60% of original calendar
    clusters in the relevant split. The draw ID *and* offsets are common to all
    families, asset classes, markets, signs and windows.
    """
    k = shifts.shape[1]
    tot = np.zeros((5, k))
    amt = np.zeros((5, k), np.int32)
    hits = np.zeros((3, k), np.int32)
    sx = np.zeros((3, k))
    xx = np.zeros((3, k))
    xy = np.zeros((3, k))
    for i in range(len(a)):
        t = 3 if early[i] else 4
        j = 1 if prior[i] else 2 if subsequent[i] else -1
        for r in range(k):
            v = a[i, shifts[month[i], r]]
            if not np.isfinite(v):
                continue
            amt[0, r] += 1
            tot[0, r] += v
            amt[t, r] += 1
            tot[t, r] += v
            hits[0, r] += v > 0
            if j > 0:
                tot[j, r] += v
                amt[j, r] += 1
                hits[j, r] += v > 0
            if len(logsize):
                for tsize in (0, j):
                    if tsize >= 0:
                        sx[tsize, r] += logsize[i]
                        xx[tsize, r] += logsize[i] ** 2
                        xy[tsize, r] += v * logsize[i]
    sizes = np.array([len(a), prior.sum(), subsequent.sum(), early.sum(), len(a) - early.sum()])
    out = np.full((10, k), np.nan)
    for r in range(k):
        for j in range(3):
            if len(logsize) and amt[j, r] >= max(3, 0.60 * sizes[j]):
                num = amt[j, r] * xy[j, r] - sx[j, r] * tot[j, r]
                den = amt[j, r] * xx[j, r] - sx[j, r] ** 2
                if den > 1e-8:
                    out[7 + j, r] = num / den
            if amt[j, r] >= max(1, 0.60 * sizes[j]):
                out[j, r] = tot[j, r] / amt[j, r]
                out[4 + j, r] = hits[j, r] / amt[j, r]
        if amt[3, r] >= max(1, 0.60 * sizes[3]) and amt[4, r] >= max(1, 0.60 * sizes[4]):
            out[3, r] = tot[3, r] / amt[3, r] - tot[4, r] / amt[4, r]
        else:
            out[3, r] = np.nan
    return out


def pvalue(value, draws):
    vals = draws[np.isfinite(draws)]
    if not np.isfinite(value) or len(vals) < 0.9 * DRAWS:
        return np.nan
    # Include ties in each tail and the observed statistic in the reference set.
    hi = ((vals >= value - 1e-11).sum() + 1) / (len(vals) + 1)
    lo = ((vals <= value + 1e-11).sum() + 1) / (len(vals) + 1)
    return min(1.0, 2 * min(hi, lo))


def bh(p):
    """Benjamini–Hochberg step-up q values. Undefined hypotheses are never discoveries."""
    valid = np.flatnonzero(np.isfinite(p))
    loc = valid[np.argsort(p[valid], kind="stable")]
    q = np.full(len(p), np.nan)
    x = p[loc] * len(loc) / np.arange(1, len(loc) + 1)
    q[loc] = np.minimum(1, np.minimum.accumulate(x[::-1])[::-1])
    return q


def correct(table):
    fields = [
        "p",
        "fit_p",
        "hold_p",
        "hit_p",
        "fit_hit_p",
        "hold_hit_p",
        "fade_p",
        "slope_p",
        "fit_slope_p",
        "hold_slope_p",
    ]
    # One family includes all testing windows, event groups, sizes and views.
    values = table[fields].to_numpy(float)
    q = bh(values.ravel()).reshape(values.shape)
    for j, k in enumerate(fields):
        table[k[:-1] + "q"] = q[:, j]
    # This train-only adjustment is recorded for readers reproducing the freeze.
    # Neither full-sample p nor q enters window selection.
    table["fit_only_q"] = bh(values[:, 1])
    return int(np.isfinite(values).sum())


def mean(x):
    return float(np.mean(x)) if len(x) else np.nan


def slope(x, y):
    if len(x) < 3 or np.ptp(x) < 1e-8:
        return np.nan
    centered = x - x.mean()
    return (centered @ y) / (centered @ centered)


def statistics(calendar, samples, fee, start, end, logsize=None, directional=True):
    """One observation per session. Values in matching bp or z units."""
    n = len(calendar)
    assert len(np.unique(calendar)) == n and np.all(np.isfinite(samples[:, 0]))
    month = MONTH[calendar - GRID_START]
    assert np.all(month >= 0)
    prior = (calendar < SPLIT) & (end < SPLIT)
    later = (calendar >= SPLIT) & (start >= SPLIT)
    early = calendar < BREAK
    xx = logsize if logsize is not None else np.empty(0)
    obs = samples[:, 0]
    net = obs - fee
    years = calendar.astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970
    unq, inv = np.unique(years, return_inverse=True)
    annual = np.bincount(inv, weights=net) / np.bincount(inv)
    best = unq[np.argsort(-annual, kind="stable")[:2]]
    drop2 = ~np.isin(years, best)
    crisis = ~np.isin(years, [2008, 2020])
    sim = random_draws(samples, month, DATESHIFT, prior, later, early, xx)
    out = dict(
        first_date=str(iso(calendar.min())),
        last_date=str(iso(calendar.max())),
        n=n,
        median=np.median(obs),
        worst_net=np.min(net),
        worst_date=str(iso(calendar[np.argmin(net)])),
        best_years="|".join(map(str, best)),
        ex_best2=mean(net[drop2]),
        n_ex_best2=int(drop2.sum()),
        ex_2008_2020=mean(net[crisis]),
        n_ex_2008_2020=int(crisis.sum()),
        before_2015=mean(obs[early]),
        since_2015=mean(obs[~early]),
        n_before_2015=int(early.sum()),
        n_since_2015=int((~early).sum()),
        rotations=int(np.isfinite(sim[0]).sum()),
    )
    for j, (prefix, take) in enumerate(
        [("", np.ones(n, dtype=bool)), ("fit_", prior), ("hold_", later)]
    ):
        a = obs[take]
        v = mean(a)
        h = mean(a > 0) if directional else np.nan
        ok = len(a) >= 3
        out.update(
            {
                prefix + "n": len(a),
                prefix + "gross": v,
                prefix + "cost": mean(fee[take]),
                prefix + "net": mean(net[take]),
                prefix + "hit": h,
                prefix + "matched": mean(sim[j, np.isfinite(sim[j])]) if ok else np.nan,
                prefix + "matched_hit": mean(sim[j + 4, np.isfinite(sim[j + 4])])
                if ok and directional
                else np.nan,
                prefix + "p": pvalue(v, sim[j]) if ok else np.nan,
                prefix + "hit_p": pvalue(h, sim[j + 4]) if ok and directional else np.nan,
            }
        )
    out["fade"] = out["before_2015"] - out["since_2015"]
    out["fade_p"] = pvalue(out["fade"], sim[3]) if min(early.sum(), (~early).sum()) >= 10 else np.nan
    for j, (prefix, take) in enumerate(
        [("", np.ones(n, dtype=bool)), ("fit_", prior), ("hold_", later)]
    ):
        b = slope(xx[take], obs[take]) if len(xx) else np.nan
        out[prefix + "slope"] = b
        out[prefix + "slope_p"] = pvalue(b, sim[7 + j]) if len(xx) and take.sum() >= 10 else np.nan
        out[prefix + "slope_matched"] = mean(sim[7 + j, np.isfinite(sim[7 + j])]) if len(xx) else np.nan
    if len(xx):
        out["slope_ex_best2"] = slope(xx[drop2], obs[drop2])
        out["slope_ex_2008_2020"] = slope(xx[crisis], obs[crisis])
    return out
