"""Calendar-clustered contrasts, joint timing falsifications, multiplicity and grades."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.fft import rfft, irfft
from scipy.stats import binomtest

from design import BREAK, CLASSES, DRAWS, END, FDR, PERIODS, SEED, START

DATES = pd.bdate_range(START, END)
N = len(DATES)
YEARS = np.unique(DATES.year)
YEAR = DATES.year.to_numpy() - YEARS[0]
rng = np.random.default_rng(SEED)
# Common calendar shift for the entire panel. Annual randomisations preserve
# annual regimes, and work even for a series alive in just the last few years.
GLOBAL = rng.choice(np.arange(1, N), DRAWS, replace=False)
BLOCKS = []
for length in np.unique(np.bincount(YEAR)):
    ys = np.flatnonzero(np.bincount(YEAR) == length)
    grid = np.stack([np.flatnonzero(YEAR == y) for y in ys])
    shifts = rng.integers(0, length, size=(len(ys), DRAWS))
    BLOCKS.append((grid, shifts))


def cross(weights, values):
    """At k, return sum_i weights[i] * values[(i+k) modulo length]."""
    return irfft(rfft(weights, axis=-1).conj() * rfft(values, axis=-1),
                 n=values.shape[-1], axis=-1)


def rotations(days, years, y, on, weights):
    """Two full sets of 2,000 draws. NaNs are absent from both numerator and mass.

    One market per call. The optional second row of weights is the market's
    share of its entry-date vote across the full panel. Aggregate contributions
    across markets BEFORE dividing to preserve calendar clusters.
    """
    count = np.bincount(years, minlength=len(YEARS))
    baseline = np.bincount(years, y, minlength=len(YEARS)) / np.maximum(count, 1)
    w = np.zeros((len(weights), 1, N))
    w[:, 0, days[on]] = weights
    # Constant observed date votes. Null contributions with a missing target
    # contribute neither a win nor a loss. An empty rotation counts against us.
    r = np.zeros((2, N))
    r[:, days] = (y - y.mean(), np.ones(len(y)))
    entire = cross(w, r)
    full = entire[:, :, np.r_[0, GLOBAL]]
    r[0, days] = y - baseline[years]
    annual = np.zeros_like(full)
    for grid, shifts in BLOCKS:
        a = cross(w[:, :, grid], r[:, grid])
        annual[:, :, 0] += a[:, :, :, 0].sum(axis=2)
        annual[:, :, 1:] += a[:, :, np.arange(len(grid))[:, None], shifts].sum(axis=2)
    return np.stack([annual, full], axis=1)


def prob(data):
    out = {}
    for k, name in enumerate(("annual", "global")):
        num, mass = data[k]
        ok = mass > 1e-7
        if not ok[0]:
            raise AssertionError("The unshifted labels cannot be empty")
        effect = np.divide(num, mass, out=np.zeros_like(num), where=ok)
        exceed = (~ok[1:]) | (np.abs(effect[1:]) >= abs(effect[0]) - 1e-10)
        out["p_" + name] = (1. + exceed.sum()) / (DRAWS + 1.)
        out[name + "_paired_draws"] = int(ok[1:].sum())
        out[name + "_shift0"] = effect[0]
    return out


def fdr(p):
    """Benjamini–Hochberg across the entire predeclared family, including ties."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    q = p[order] * len(order) / np.arange(1, len(order) + 1)
    answer = np.empty_like(q)
    answer[order] = np.minimum(1., np.minimum.accumulate(q[::-1])[::-1])
    return answer


def hac(values, lags=10):
    """Newey-West SE for a mean over populated date clusters on a weekday grid."""
    valid = np.isfinite(values)
    n = int(valid.sum())
    if n < 2:
        return np.nan
    z = np.where(valid, values - values[valid].mean(), 0.)
    var = z @ z
    for j in range(1, lags + 1):
        var += 2 * (1 - j / (lags + 1)) * (z[j:] @ z[:-j])
    return np.sqrt(max(var, 0.) * n / (n - 1)) / n


def day_means(d, v):
    good = np.isfinite(v)
    n = np.bincount(d[good], minlength=N)
    totals = np.bincount(d[good], v[good], minlength=N)
    return np.divide(totals, n, out=np.full(N, np.nan), where=n > 0)


def datemean(d, v):
    a = day_means(d, v)
    return np.nanmean(a) if np.isfinite(a).any() else np.nan


def by_market_mean(m, v):
    n = np.bincount(m)
    return np.bincount(m, v) / np.maximum(1, n)


def matched(target, group, on):
    """Mean of all other eligible *unexposed* starts in each matched stratum."""
    off = ~on
    n = np.bincount(group[off], minlength=group.max() + 1)
    s = np.bincount(group[off], target[off], minlength=len(n))
    return np.divide(s, n, out=np.full(len(n), np.nan), where=n > 0)[group[on]]


def details(d, m, y, on, ref, window):
    use = window[on]
    if not use.any():
        return {"n": 0, "cases": 0, "normal": np.nan, "raised": np.nan, "lift": np.nan,
                "matched": np.nan, "matched_n": 0, "matched_lift": np.nan, "n_base": len(y[window])}
    a = d[on][use]
    normal = by_market_mean(m[window], y[window])[m[on][use]]
    z = y[on][use]
    model = ref[use]
    excess = day_means(a, z - normal)
    days = int(np.isfinite(excess).sum())
    return dict(n=days, cases=len(z), markets=len(np.unique(m[on][use])), n_base=int(window.sum()),
                normal=datemean(a, normal), raised=datemean(a, z),
                lift=np.nanmean(excess), raw_sum=float(z.sum()), hac_se=hac(excess),
                matched_n=int(np.isfinite(day_means(a, model)).sum()),
                matched=datemean(a, model), matched_exposed=datemean(a, np.where(
                    np.isfinite(model), z, np.nan)), matched_lift=datemean(a, z - model))


def restricted(d, m, y, on, keep):
    if not (keep & on).any():
        return np.nan
    ix = keep & on
    means = by_market_mean(m[keep], y[keep])
    return datemean(d[ix], y[ix] - means[m[ix]])


def describe(d, m, y, on, match, classes, ny, exact, no_roll, pooled):
    result = {}
    yr = YEAR[d] + YEARS[0]
    ref = matched(y, match, on)
    for period in PERIODS:
        keep = (yr < BREAK if period == "early" else yr >= BREAK if period == "late"
                else np.ones(len(d), bool))
        stats = details(d, m, y, on, ref, keep)
        result.update({("" if period == "all" else period + "_") + k: v for k, v in stats.items()})
    # Match groups are nested in calendar year. Dropping a whole year never
    # changes a remaining observation's controls.
    mu = by_market_mean(m, y)
    contrast = day_means(d[on], y[on] - mu[m[on]])
    good = np.isfinite(contrast)
    scores = np.bincount(YEAR[good], contrast[good], minlength=len(YEARS))
    eligible = np.unique(YEAR[good])
    best = YEARS[eligible[np.argsort(-scores[eligible], kind="stable")[:2]]]
    result["best_two"] = "/".join(map(str, best))
    checks = {"drop_best": ~np.isin(yr, best), "drop_crises": ~np.isin(yr, [2008, 2020]),
              "ny_only": ny, "calendar_exact": exact, "no_roll": no_roll}
    if pooled:
        for c in CLASSES:
            checks["no_" + c] = classes != c
    for tag, keep in checks.items():
        result[tag] = result["lift"] if keep.all() else restricted(d, m, y, on, keep)
        result[tag + "_n"] = (result["n"] if keep.all()
                               else len(np.unique(d[keep & on])))
    return result


def chance(y, base):
    if not len(y) or not np.isfinite(base):
        return np.nan
    return binomtest(int(sum(y)), len(y), float(np.clip(base, 0, 1))).pvalue


def grade(r):
    rev = r.lift < 0
    a = r.q <= FDR and r.lift > 0 and r.annual_shift0 > 0
    b = (r.early_n >= 10 and r.late_n >= 10 and
         r.early_lift > 0 and r.late_lift > 0)
    c = (r.matched_n >= max(10, r.n / 2) and r.matched_lift > 0)
    points = int(a) + int(b) + int(c)
    g = ("D" if rev else "C" if r.n < 10 or r.lift <= 0 else
         {3: "A", 2: "B", 1: "C", 0: "C"}[points])
    return g, a, b, c


def reasons(r):
    """Readable numerical postmortem for EVERY description or reversal."""
    if r.grade in ("A", "B"):
        return "", "", ""
    odds = r.metric == "odds"
    def fmt(x):
        if pd.isna(x):
            return "unavailable"
        return f"{100*x:+.2f} pp" if odds else f"{x:+.2f} bp"
    what = ("Higher tail frequency" if odds else "Less expensive insurance ex post")
    positives = [(k, v) for k, v in [("before 2019", r.early_lift),
                                      ("from 2019", r.late_lift),
                                      ("against matches", r.matched_lift)] if v > 0]
    if positives:
        best, val = max(positives, key=lambda pair: pair[1])
        what = f"{fmt(val)} {best}"
    else:
        what = f"{what} was plausible. No positive split or matched comparison."
    if r.grade == "D":
        failed = f"Reversed by {fmt(r.lift)} over {r.n} dates."
    elif r.n < 10:
        failed = f"Only {r.n} dates. No proof."
    else:
        issues = []
        if not r.pass_cut:
            issues.append(f"q={r.q:.3f}, within-year contrast {fmt(r.annual_shift0)}")
        if not r.both:
            issues.append(f"period lifts {fmt(r.early_lift)} and {fmt(r.late_lift)} on {r.early_n}/{r.late_n} dates")
        if not r.beats_matches:
            issues.append(f"matched {fmt(r.matched_lift)} on {r.matched_n}/{r.n} dates")
        failed = ", ".join(issues) + "."
    support = [(k, v) for k, v in [("after removing the best years", r.drop_best),
                                   ("without 2008 and 2020", r.drop_crises),
                                   ("on calendar-aligned dates", r.calendar_exact)] if v > 0]
    if support:
        k, v = support[0]
        remains = f"Still {fmt(v)} {k}."
    elif positives:
        remains = "Only a partial comparison supports it. The stress checks do not."
    else:
        remains = "No positive comparison survives these checks."
    return what, failed, remains


def complete(rows):
    df = pd.DataFrame(rows)
    # Every estimable predeclared comparison enters, however small. Dates with
    # no exposed observations appear in the separate support inventory.
    df["q"] = fdr(df.p_annual)
    df["q_global"] = fdr(df.p_global)
    gates = pd.DataFrame([grade(r) for r in df.itertuples()], columns=[
        "grade", "pass_cut", "both", "beats_matches"])
    df = pd.concat([df, gates], axis=1)
    df[["what_looked_good", "what_broke", "what_remains"]] = [reasons(r) for r in df.itertuples()]
    return df
