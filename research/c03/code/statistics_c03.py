"""Pure functions for the frozen HAC, asymmetry, drift and multiplicity rules."""
from __future__ import annotations

from math import isfinite
import numpy as np
from scipy.special import stdtr

from design import DRAWS

NAN = float("nan")


def hac_t(day, influence, estimate, k):
    """Influence contains the OLS bread term. Gaps are calendar days, not row numbers."""
    n = len(day)
    if n <= k or not isfinite(estimate):
        return NAN
    delta = np.abs(day[:, None] - day[None, :])
    weight = np.maximum(0., 1. - delta / 63.)
    var = (influence @ weight @ influence) * (n / (n-k))
    if var <= 1e-26 * max(1., estimate**2):
        return NAN
    return float(estimate / np.sqrt(var))


def p_two(t, df):
    return float(2*stdtr(df, -abs(t))) if isfinite(t) and df > 0 else NAN


def fit(day, x, y):
    """OLS with an intercept. The caller has already removed genuinely missing pairs."""
    n = len(x)
    if n < 5 or x.min() == x.max():
        return (NAN,)*5
    xr = x - x.mean()
    sxx = float(xr @ xr)
    yr = y - y.mean()
    slope = float((xr @ yr) / sxx)
    leverage = float(np.max(xr*xr) / sxx)
    rss0 = float(yr @ yr)
    residual = yr - slope*xr
    t = hac_t(day, xr*residual / sxx, slope, 2)
    r2 = float(np.clip(1 - (residual @ residual)/rss0, 0., 1.)) if rss0 > 1e-26 else NAN
    return slope, t, r2, leverage, float(np.sqrt(residual @ residual / (n-2)))


def side(x, y):
    if len(x) < 5 or x.min() == x.max():
        return NAN
    u = x - x.mean()
    return float((u @ (y-y.mean())) / (u @ u))


def mean_or_nan(x):
    return float(x.mean()) if len(x) else NAN


def estimate(day, raw, z, move, mask, pre, step):
    marks = mask & np.isfinite(move)
    native = marks & np.isfinite(raw)
    scaled = native & np.isfinite(z)
    a, b = raw[native], move[native]
    x, y = z[scaled], move[scaled]
    slope, t, r2, leverage, resid = fit(day[scaled], x, y)
    physical, pt, pr2, pleverage, _ = fit(day[native], a / step, b)
    nz, pos, neg = x != 0, x > 0, x < 0
    raw_nz = a != 0
    prod = np.sign(x[nz]) * np.sign(y[nz])
    raw_prod = np.sign(a[raw_nz]) * np.sign(b[raw_nz])
    pos_a, neg_a = a > 0, a < 0
    dev = move[marks]
    return dict(
        event_n=int(marks.sum()), n=len(x), n_nonzero=int(nz.sum()), n_pre=int((scaled & pre).sum()),
        slope_1sd=slope, t_hac=t, r2=r2, max_x_weight=leverage, residual_sd=resid,
        n_raw=len(a), n_raw_nonzero=int(raw_nz.sum()), n_raw_pre=int((native & pre).sum()),
        slope_step=physical, t_step_hac=pt, r2_step=pr2, max_step_weight=pleverage,
        hit_rate=mean_or_nan(prod == np.sign(slope)) if isfinite(slope) and slope != 0 else NAN,
        same_sign_share=mean_or_nan(prod > 0), n_pos=int(pos.sum()), n_neg=int(neg.sum()),
        slope_pos_1sd=side(x[pos], y[pos]), slope_neg_1sd=side(x[neg], y[neg]),
        mean_pos=mean_or_nan(y[pos]), mean_neg=mean_or_nan(y[neg]),
        same_sign_share_raw=mean_or_nan(raw_prod > 0),
        hit_rate_raw=mean_or_nan(raw_prod == np.sign(physical)) if isfinite(physical) and physical != 0 else NAN,
        n_raw_pos=int(pos_a.sum()), n_raw_neg=int(neg_a.sum()),
        slope_pos_step=side(a[pos_a]/step, b[pos_a]), slope_neg_step=side(a[neg_a]/step, b[neg_a]),
        mean_raw_pos=mean_or_nan(b[pos_a]), mean_raw_neg=mean_or_nan(b[neg_a]),
        mean_abs_event=mean_or_nan(np.abs(dev)),
        median_abs_event=float(np.median(np.abs(dev))) if len(dev) else NAN,
        n_at_consensus=int((~raw_nz).sum()), mean_abs_at_consensus=mean_or_nan(np.abs(b[~raw_nz])),
    )


def drift(day, f, active, placebo, counts, direction=None):
    y = f[active]
    n = len(y)
    avg = mean_or_nan(y)
    t = hac_t(day[active], (y-avg)/n, avg, 1) if n >= 8 else NAN
    test = p_two(t, n-1)
    sign = np.sign(avg) if direction is None else np.sign(direction)
    use = (counts > 0) & active
    m = int(use.sum())
    out = dict(n=n, aligned_mean=avg, extend_share=mean_or_nan(y > 0),
               t_hac=t, p=test, q=NAN, matched_n=m,
               matched_share=m/n if n else NAN, matched_mean=mean_or_nan(f[use]),
               placebo_mean=NAN, placebo_q05=NAN, placebo_q95=NAN, placebo_p=NAN)
    if m:
        simulated = placebo[use].mean(axis=0)
        quant = np.quantile(simulated, [0.05, 0.95])
        out.update(placebo_mean=float(simulated.mean()), placebo_q05=float(quant[0]),
                   placebo_q95=float(quant[1]))
        if isfinite(sign) and sign != 0:
            p = (1 + int(np.sum(sign*simulated >= sign*out["matched_mean"] - 1e-12))) / (1+DRAWS)
            out["placebo_p"] = p
    return out


def bh(pvalues):
    p = np.asarray(pvalues, dtype=float)
    ok = np.isfinite(p)
    p = np.where(ok, p, 1.)
    order = np.argsort(p, kind="stable")
    ranks = p[order] * len(p) / np.arange(1, len(p)+1)
    q = np.empty_like(p)
    q[order] = np.minimum.accumulate(np.minimum(ranks, 1.)[::-1])[::-1]
    q[~ok] = np.nan
    return q


def label(dev, test):
    aligned = (isfinite(dev["p"]) and isfinite(test["p"])
               and dev["aligned_mean"] * test["aligned_mean"] > 0)
    beats = (test["matched_n"] >= 8 and test["matched_share"] >= .8 and
             test["matched_mean"] * dev["aligned_mean"] > 0 and test["placebo_p"] < .05)
    if aligned and test["q"] < .10 and beats:
        name = "TRADABLE DRIFT"
    elif aligned and test["p"] < .10 and dev["p"] < .10:
        name = "WATCH"
    else:
        name = "NONE"
    return name, int(aligned), int(beats)
