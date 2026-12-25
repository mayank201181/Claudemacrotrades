"""Calendar-time inference and the exact law of the matched random-day placebo."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm, t as student_t

LAGS = 20
SEED = 20261216
SIDES = {1: "up", -1: "down", 0: "neither"}


def wilson(k, n):
    if not n:
        return [None, None]
    z = norm.ppf(.975)
    p = k / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n**2))
    scale = 1 + z * z / n
    return [max(0., (center - margin) / scale), min(1., (center + margin) / scale)]


def proportions(codes):
    n = len(codes)
    out = {"n": n}
    for key, label in SIDES.items():
        k = int(np.sum(codes == key))
        out[label] = dict(count=k, share=k / n if n else None, wilson95=wilson(k, n))
    assert sum(out[s]["count"] for s in SIDES.values()) == n
    return out


def nw(influence):
    """SE of an estimator whose already-normalised influence vector sums to zero."""
    if not np.isclose(influence.sum(), 0., atol=1e-10):
        raise ValueError("Uncentred influence scores")
    var = influence @ influence
    for lag in range(1, min(len(influence), LAGS + 1)):
        var += 2 * (1 - lag / (LAGS + 1)) * (influence[lag:] @ influence[:-lag])
    return math.sqrt(max(0., var))


def test(mean, influence, n):
    out = dict(se=None, t=None, p=None, ci95=[None, None])
    if n < 2 or mean is None:
        return out
    se = nw(influence)
    if se <= 1e-14:
        return out
    critical = student_t.ppf(.975, n - 1)
    return dict(se=se, t=mean / se, p=2 * student_t.sf(abs(mean / se), n - 1),
                ci95=[mean - critical * se, mean + critical * se])


def unweighted(y, mask):
    values = y[mask]
    n = len(values)
    mu = values.mean() if n else None
    u = np.zeros(len(y))
    if n:
        assert np.isfinite(values).all()
        u[mask] = (values - mu) / n
    return dict(n=n, mean=mu, median=np.median(values) if n else None,
                hit=(values < 0).mean() if n else None, **test(mu, u, n)), u


@dataclass
class Match:
    event: np.ndarray
    weights: np.ndarray
    pools: dict
    strata: np.ndarray
    summary: list

    def draw(self):
        """One PCG64 draw per event in calendar order, reset at each sample half."""
        selected = []
        rng = None
        previous_half = None
        for j in np.flatnonzero(self.event):
            group = self.strata[j]
            half = (group - 1) // 10
            if half != previous_half:
                previous_half = half
                rng = np.random.default_rng(SEED)
            selected.append(rng.choice(self.pools[group]))
        return np.asarray(selected, dtype=int)


def match(eligible, raw, kept, strata):
    event = eligible & kept
    weights = np.zeros(len(event))
    pools, summary = {}, []
    for g in np.unique(strata[event]):
        assert 1 <= g <= 20
        pool = np.flatnonzero(eligible & ~raw & (strata == g))
        selected = event & (strata == g)
        count = int(selected.sum())
        summary.append(dict(half="development" if g <= 10 else "holdout",
                            decile=int((g - 1) % 10 + 1), events=count, controls=len(pool)))
        if len(pool):
            pools[g] = pool
            weights[pool] = count / len(pool)
        else:
            event[selected] = False
    if event.any():
        weights /= event.sum()
        assert np.isclose(weights.sum(), 1.) and not (event & (weights > 0)).any()
    return Match(event, weights, pools, strata, summary)


def inverse_median(y, w):
    order = np.argsort(y)
    cdf = np.cumsum(w[order])
    # Exact half-weight ties use the lower value, even with accumulated FP noise.
    return y[order[np.flatnonzero(cdf >= .5 - 1e-12)[0]]]


def compare(y, eligible, kept, m):
    sig, _ = unweighted(y, eligible & kept)
    base, _ = unweighted(y, eligible)
    paired, u_event = unweighted(y, m.event)
    n = paired["n"]
    on = m.weights > 0
    mu = y[on] @ m.weights[on] if n else None
    u_ctrl = np.zeros(len(y))
    for g, pool in m.pools.items():
        center = y[pool].mean()
        u_ctrl[pool] = (y[pool] - center) * m.weights[pool]
        u_ctrl[m.event & (m.strata == g)] = (center - mu) / n
    ctl = dict(n=int(on.sum()), draws=n, mean=mu, **test(mu, u_ctrl, n),
               median=inverse_median(y[on], m.weights[on]) if n else None,
               hit=m.weights[on & (y < 0)].sum() if n else None)
    delta = paired["mean"] - mu if n else None
    excess = dict(n=n, unmatched=sig["n"] - n, paired_signal_mean=paired["mean"],
                  mean=delta, **test(delta, u_event - u_ctrl, n))
    return dict(signal=sig, all_days=base, matched=ctl, excess=excess, strata=m.summary)


def benjamini_hochberg(ps):
    """Keep missing hypotheses in the correction, but never print a test for them."""
    p = np.array([1. if x is None else x for x in ps])
    assert np.isfinite(p).all() and ((p >= 0) & (p <= 1)).all()
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    out = np.empty_like(p)
    out[order] = np.minimum.accumulate(ranked[::-1])[::-1]
    return [float(q) if raw is not None else None for q, raw in zip(out, ps)]


def adjust(cells, key="q18"):
    for target in ("signal", "excess"):
        corrected = benjamini_hochberg([c[target]["p"] for c in cells])
        for c, q in zip(cells, corrected):
            c[target][key] = q
