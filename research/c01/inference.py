"""Seeded conditional nulls, paired stationary bootstrap and simultaneous inference."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri

from design import BLOCK, BUCKETS, DRAWS, SPLITS, rng

TOL = 1.e-12
LAYOUT = [(g, b) for g, buckets in BUCKETS.items() for b in buckets]
N_BUCKETS = len(LAYOUT)


def stationary(split):
    """Common index process. Keep calendar holes and cross-market dependence."""
    days = pd.bdate_range(*SPLITS[split])
    n = len(days)
    g = rng("SB", split)
    indices = g.integers(0, n, size=(DRAWS, n))
    restart = g.random((DRAWS, n)) < 1 / BLOCK
    for k in range(1, n):
        indices[:, k] = np.where(restart[:, k], indices[:, k], (indices[:, k-1] + 1) % n)
    w = np.stack([np.bincount(i, minlength=n) for i in indices]).astype(np.int32) - 1
    assert not w.sum(axis=1).any()
    return days, w


def shuffled_labels(labels, generator):
    """Keep the short block intact wherever the permutation places it."""
    n = len(labels)
    blocks = (n + BLOCK - 1) // BLOCK
    indices = np.broadcast_to(np.arange(blocks), (DRAWS, blocks))
    order = generator.permuted(indices, axis=1)
    padded = np.full(blocks * BLOCK, -1, dtype=np.int8)
    padded[:n] = labels
    result = padded.reshape(blocks, BLOCK)[order].reshape(DRAWS, -1)
    if n % BLOCK:
        result = result[result != -1].reshape(DRAWS, n)
    return result


def placebo_a(split, asset, h, active, moves, membership):
    """Each draw replaces only the partition, never the signal or price path."""
    k = active.shape[1]
    result = np.full((k, N_BUCKETS, DRAWS), np.nan)
    totals = active.sum(axis=0)
    mean = moves.sum(axis=0) / np.where(totals, totals, np.nan)
    result[totals > 0, 0] = 0.
    moments = np.column_stack([moves, active])
    offset = 1
    for regime, names in list(BUCKETS.items())[1:]:
        group = membership[:, offset:offset+len(names)]
        use = group.any(axis=1)
        if use.any():
            block = shuffled_labels(group[use].argmax(axis=1), rng("A", split, asset, h, regime))
            valid_moments = moments[use]
            for j, _ in enumerate(names):
                if not group[:, j].any():
                    continue
                sums = (block == j).astype(np.float64) @ valid_moments
                numer, denom = sums[:, :k], sums[:, k:]
                values = np.divide(numer, denom, out=np.full_like(numer, np.inf), where=denom > 0)
                result[:, offset+j] = (values - mean).T
        offset += len(names)
    return result


def placebo_b(split, asset, h, sides, terciles, payoffs, membership):
    """Common random date orders. Prefix sums implement exact disjoint side sampling."""
    k = sides.shape[1]
    result = np.full((k, N_BUCKETS, DRAWS), np.nan)
    for j, (regime, bucket) in enumerate(LAYOUT):
        eligible = membership[:, j]
        if not eligible.any():
            continue
        total = np.zeros((DRAWS, k))
        n = np.zeros(k, dtype=int)
        for third in (1, 2, 3):
            dates = np.flatnonzero(eligible & (terciles == third))
            if not len(dates):
                continue
            plus = (sides[dates] == 1).sum(axis=0)
            minus = (sides[dates] == -1).sum(axis=0)
            n += plus + minus
            assert np.all(plus + minus <= len(dates))
            if not (plus + minus).any():
                continue
            order = rng("B", split, asset, h, regime, bucket, third).permuted(
                np.broadcast_to(dates, (DRAWS, len(dates))), axis=1)
            for count, column, idx in [(plus, 0, order), (minus, 1, order[:, ::-1])]:
                hit = count > 0
                if hit.any():
                    prefix = payoffs[:, column][idx[:, :count.max()]]
                    np.cumsum(prefix, axis=1, out=prefix)
                    total[:, hit] += prefix[:, count[hit] - 1]
        result[:, j] = (total / np.where(n, n, np.nan)).T
    return result


def influence(active, x, net, membership):
    """Centered influence for all/all EV and paired conditional-minus-unconditional ATR."""
    n, k = active.shape
    out = np.zeros((n, k, N_BUCKETS))
    total = active.sum(axis=0)
    denom = np.maximum(total, 1)
    mu = x.sum(axis=0) / denom
    base = (x - active * mu) / denom
    out[:, :, 0] = (net - active * (net.sum(axis=0) / denom)) / denom
    for j in range(1, N_BUCKETS):
        sel = membership[:, j:j+1] & active
        count = sel.sum(axis=0)
        d = np.maximum(count, 1)
        m = (sel * x).sum(axis=0) / d
        out[:, :, j] = (sel * (x-m) / d - base) * (count > 0)
    return out.reshape(n, -1)


def distribution(df, draws, name, benchmark):
    stats = np.full((len(df), 3), np.nan)
    measured = np.flatnonzero(df.n.to_numpy() > 0)
    observed = df[benchmark].to_numpy()
    for start in range(0, len(measured), 512):
        select = measured[start:start+512]
        block = draws[select]
        if np.isnan(block).any():
            raise ValueError(f"Missing Monte Carlo draws for {name}")
        diff = observed[select, None] - block
        rank = (np.count_nonzero(diff > TOL, axis=1) +
                .5*np.count_nonzero(np.abs(diff) <= TOL, axis=1)) * 100 / DRAWS
        # The inverse empirical CDF is well-defined if a permutation is empty (+inf).
        qs = np.quantile(block, [.50,.95], method="inverted_cdf", axis=1)
        stats[select] = np.column_stack([rank, qs.T])
    for j, col in enumerate(["pct_" + name, name + "_null50", name + "_null95"]):
        df[col] = stats[:,j]


def raw_p(numer, denom):
    return (1 + np.count_nonzero(numer >= denom - TOL, axis=-1)) / (DRAWS + 1)


def stepdown(observed, boot):
    """Work from weakest to strongest to reuse the remaining-set maximum."""
    order = np.argsort(-observed, kind="stable")
    sorted_t = observed[order]
    p = np.zeros(len(order))
    maxima = np.full(DRAWS, -np.inf)
    edges = np.r_[0, np.where(np.diff(sorted_t) != 0)[0] + 1, len(order)]
    for j in range(len(edges)-2, -1, -1):
        start, end = edges[j:j+2]
        if end == start + 1:
            other = boot[order[start]]
        else:
            other = boot[order[start:end]].max(axis=0)
        np.maximum(maxima, other, out=maxima)
        p[start:end] = raw_p(maxima, sorted_t[start])
    out = np.empty_like(p)
    out[order] = np.maximum.accumulate(p)
    return out


def correct_bh(p):
    order = np.argsort(p, kind="stable")
    ranks = np.arange(1, len(p)+1)
    uncapped = len(p) * p[order] / ranks
    q = np.empty_like(p)
    q[order] = np.minimum(1., np.minimum.accumulate(uncapped[::-1])[::-1])
    return q


def joint(df, shifts, T):
    beta = np.where(df.regime.eq("all"), df.ev_net, df.delta_atr)
    se = shifts.std(axis=1, ddof=1)
    valid = (se > TOL) & (df.n.to_numpy() > 0)
    t = np.divide(beta, se, out=np.zeros(len(df)), where=valid)
    z = np.divide(shifts, se[:,None], out=np.zeros_like(shifts), where=valid[:,None])
    raw = np.where(valid, raw_p(z, t[:, None]), 1.)
    df["se"], df["t_stat"] = se, t
    df["p_raw"], df["q"] = raw, correct_bh(raw)
    df["rw_p"] = np.where(valid, stepdown(t, z), 1.)
    cutoff = -np.sqrt(2 * np.log(np.log(T)))
    rows = []
    df["spa_p"] = 1.
    for (asset_class, family), loc in df.groupby(["asset_class","family"]).indices.items():
        null = np.zeros(DRAWS)
        for chunk in range(0, len(loc), 512):
            ii = loc[chunk:chunk+512]
            mu = np.where(t[ii] < cutoff, t[ii], 0)
            null = np.maximum(null, (z[ii] + mu[:,None]).max(axis=0))
        value = max(0., t[loc].max())
        p = raw_p(null, value)
        df.loc[loc,"spa_p"] = p
        rows.append(dict(asset_class=asset_class, family=family, trials=len(loc),
                         testable=int(valid[loc].sum()), spa_t=value, spa_p=p))
    return pd.DataFrame(rows)


def deflation(df):
    N = len(df)
    sr = df.sr.where(df.n_eff >= 2).replace([np.inf, -np.inf], np.nan)
    scale = sr.std(ddof=1)
    threshold = scale*((1-np.euler_gamma)*ndtri(1-1/N) + np.euler_gamma*ndtri(1-1/(N*np.e)))
    variance = 1 - df["skew"]*sr + (df.kurtosis_values - 1)*sr**2/4
    df["dsr_threshold"] = threshold
    df["dsr_z"] = (sr - threshold) * np.sqrt((df.n_eff - 1) / variance.where(variance>0))
    df["dsr_prob"] = ndtr(df.dsr_z)
    df.rename(columns={"kurtosis_values": "kurtosis"}, inplace=True)
