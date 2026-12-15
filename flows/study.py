"""Offline A68 study on aggregates. See definitions.md for the locked grid.

Use a Friday-indexed CSV of complete weeks (missing observations are blank).
Columns flow, hedged, global_us and each origin are USD billions. DXY, SPX,
VIX and the FX pairs are levels. Spread is in basis points. No data fetch,
persistence of raw inputs or live trading decisions in this module.
"""
from __future__ import annotations

import argparse
import math

import numpy as np
import pandas as pd

SEED = 20261215
CURRENCIES = {
    "Japan": "USDJPY", "Europe": "EURUSD", "Korea": "USDKRW",
    "Taiwan": "USDTWD", "Canada": "USDCAD", "Australia": "AUDUSD",
}


def _calendar(df, weekly=True):
    idx = pd.DatetimeIndex(pd.to_datetime(df.index))
    if idx.hasnans or idx.tz is not None or not idx.equals(idx.normalize()):
        raise ValueError("Use calendar dates without timestamps")
    if weekly and (idx.weekday != 4).any():
        raise ValueError("Use Fridays as week labels")
    if not weekly:
        idx = idx.to_period("M").to_timestamp("M")
    if idx.has_duplicates:
        raise ValueError("Duplicate periods")
    x = df.set_axis(idx).sort_index()
    if not x.empty:
        x = x.asfreq("W-FRI" if weekly else "ME")
    return x


def _sign_test(flow, move, cut, sign):
    pair = pd.concat([flow, move], axis=1).dropna()
    match = (pair.iloc[:, 0] - cut) * sign > 0
    n = int(match.sum())
    hit = int((pair.loc[match].iloc[:, 1] * sign > 0).sum())
    k = min(hit, n - hit)
    p = min(1., 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n) if n else None
    return dict(cut=cut, n=n, hits=hit, hit_rate=hit / n if n else None, p=p)


def _bh(p):
    """Benjamini-Hochberg q values in input order."""
    values = np.asarray(p, dtype=float)
    out = np.full_like(values, np.nan)
    order = np.argsort(values)[:np.isfinite(values).sum()]
    scaled = values[order] * len(order) / np.arange(1, len(order) + 1)
    out[order] = np.minimum(1., np.minimum.accumulate(scaled[::-1])[::-1])
    return out


def _hac(y, regressors, lag=4):
    """OLS with intercept and Bartlett HAC. Preserve gaps for lag matching."""
    a = np.column_stack([np.ones(len(y)), *regressors])
    y = np.array(y, float)
    keep = np.isfinite(y) & np.isfinite(a).all(axis=1)
    x = a[keep]
    n, k = x.shape
    if n <= k or np.linalg.matrix_rank(x) < k:
        return None
    beta = np.linalg.lstsq(x, y[keep], rcond=None)[0]
    residual = y[keep] - x @ beta
    scores = np.zeros_like(a)
    scores[keep] = x * residual[:, None]
    meat = scores.T @ scores
    for j in range(1, lag + 1):
        r = scores[j:].T @ scores[:-j]
        meat += (1 - j / (lag + 1)) * (r + r.T)
    bread = np.linalg.inv(x.T @ x)
    cov = bread @ meat @ bread * n / (n - k)
    sst = np.sum((y[keep] - y[keep].mean()) ** 2)
    r2 = 1 - residual @ residual / sst if sst else np.nan
    return n, beta, cov, r2


def _two_sided(value, variance):
    return math.erfc(abs(value) / math.sqrt(2 * variance)) if variance > 0 else None


def _walk(control, y, signals, horizon, minimum, oos):
    """Expanding-window forecasts of y[t] = return for week ending t+h.

    signals has dates down rows and alternative flow sequences down columns.
    One common complete-case sample for the control, real and placebo models.
    Frisch-Waugh-Lovell reduces each refit to a small control-only inverse
    plus incremental sufficient statistics for each candidate signal.
    """
    y = np.asarray(y, float)
    c = np.column_stack([np.ones(len(y)), *control])
    s = np.asarray(signals, float).reshape(len(y), -1)
    valid = np.isfinite(c).all(1) & np.isfinite(y) & np.isfinite(s).all(1)
    test = valid & np.asarray(oos, bool)
    n = 0
    g = np.zeros((c.shape[1], c.shape[1]))
    xy = np.zeros(c.shape[1])
    xs = np.zeros((c.shape[1], s.shape[1]))
    sy, ss = np.zeros((2, s.shape[1]))
    dates, base, preds, slopes = [], [], [], []
    for t in range(horizon, len(y)):
        i = t - horizon
        if valid[i]:
            n += 1
            g += np.outer(c[i], c[i])
            xy += c[i] * y[i]
            xs += np.outer(c[i], s[i])
            sy += s[i] * y[i]
            ss += s[i] ** 2
        if n < minimum or not test[t] or np.linalg.matrix_rank(g) != len(g):
            continue
        b = np.linalg.solve(g, xy)
        residual_ss = ss - (xs * (np.linalg.inv(g) @ xs)).sum(axis=0)
        slope = np.full_like(ss, np.nan)
        np.divide(sy - b @ xs, residual_ss, out=slope,
                  where=residual_ss > np.maximum(ss, 1.) * 1e-12)
        base.append(c[t] @ b)
        preds.append(base[-1] + slope * (s[t] - np.linalg.solve(g, c[t]) @ xs))
        slopes.append(slope)
        dates.append(t)
    return (np.asarray(dates, dtype=int), np.asarray(base),
            np.asarray(preds).reshape(-1, s.shape[1]), np.asarray(slopes).reshape(-1, s.shape[1]))

LAST = pd.Timestamp("2026-12-11")
FIRST_HOLDOUT = pd.Timestamp("2025-01-01")
REPS = 999


def _concurrent(f, y):
    """No significance screen. Correlations of levels can be spurious."""
    pair = pd.concat([f, y], axis=1).dropna()
    n = len(pair)
    a, b = pair.to_numpy().T
    out = dict(n=n)
    if n > 1 and a.std() > 0:
        slope = (a - a.mean()) @ (b - b.mean()) / ((a - a.mean()) @ (a - a.mean()))
        out.update(beta=slope, breakeven=a.mean() - b.mean() / slope if slope else None)
        if b.std() > 0:
            out.update(corr=np.corrcoef(a, b)[0, 1])
    return out


def _rolling(f, y):
    """Summary of zeros of y = intercept + slope * f. Keep negative slopes visible."""
    pair = pd.concat([f, y], axis=1).to_numpy()
    slopes, zeros, complete = [], [], 0
    for j in range(26, len(pair) + 1):
        a, b = pair[j-26:j].T
        if np.isfinite(a).all() and np.isfinite(b).all():
            complete += 1
            d = a - a.mean()
            if d @ d > 0:
                beta = (d @ (b - b.mean())) / (d @ d)
                slopes.append(beta)
                zeros.append(a.mean() - b.mean() / beta if beta else np.nan)
    views = np.array(zeros)
    valid = views[np.isfinite(views)]
    positive = views[np.asarray(slopes) > 0]
    out = dict(n=len(slopes), complete_windows=complete,
               nonpositive=int((np.asarray(slopes) <= 0).sum()), positive=len(positive),
               raw_n=len(valid))
    if slopes:
        out.update(slope_mean=np.mean(slopes), slope_median=np.median(slopes))
    if len(valid):
        out.update(raw_mean=valid.mean(), raw_median=np.median(valid),
                   raw_min=valid.min(), raw_max=valid.max())
    if len(positive):
        lo, mid, hi = np.quantile(positive, [.25, .50, .75])
        width = 1.5 * (hi - lo)
        trim = positive[(positive >= lo - width) & (positive <= hi + width)]
        out.update(pos_q25=lo, pos_median=mid, pos_q75=hi, pos_mean=positive.mean(),
                   trimmed_n=len(trim), trimmed_mean=trim.mean())
    return out


def _replicate(add, f, y, level):
    for label, first in [("Nomura", "2024-04-05"), ("longest", None)]:
        x, dy = f.loc[first:], y.loc[first:]
        add("rolling", label, "26w", **_rolling(x, dy))
        p = pd.concat([x, dy], axis=1).dropna()
        i = len(p) // 2
        for tail, sign, cut, q in [("low", -1, .9, 50/139), ("high", 1, 3.1, 120/139)]:
            add("replication", label, tail, **_sign_test(x, dy, cut, sign))
            train_cut = p.iloc[:i, 0].quantile(q) if i else np.nan
            add("replication", label, tail + "_holdout", train_n=i,
                test_n=len(p)-i, **_sign_test(p.iloc[i:, 0], p.iloc[i:, 1], train_cut, sign))
        avg = _concurrent(f.rolling(4).mean().loc[first:], level.loc[first:])
        add("description", label, "avg4_DXY_level", n=avg["n"], corr=avg.get("corr"))


def _evaluation(c, target, signals, h, oos):
    """Full OOS score or scores on the shared, more restrictive null sample."""
    t, base, forecasts, slopes = _walk(c, target, signals, h, 26, oos)
    ok = np.isfinite(forecasts[:, 0])
    t, base, forecasts, slopes = t[ok], base[ok], forecasts[ok], slopes[ok]
    y = target.to_numpy()[t]
    result = dict(n=len(t))
    if not len(t):
        return result
    raw_mse = np.mean((base - y)**2)
    mse = np.mean((forecasts - y[:, None])**2, axis=0)
    result.update(first_target=target.index[t[0] + h].date().isoformat(),
                  last_target=target.index[t[-1] + h].date().isoformat(),
                  rmse=np.sqrt(mse[0]), rmse_control=np.sqrt(raw_mse),
                  delta_r2=1 - mse[0] / raw_mse if raw_mse else None,
                  mean_train_beta=slopes[:, 0].mean(),
                  hit_rate=np.mean(forecasts[:, 0] * y > 0))
    # Inference is ex post on the scored dates. It never enters a forecast.
    mask = np.zeros(len(target), bool)
    mask[t] = True
    fit = _hac(np.where(mask, target, np.nan), [*c, signals[:, 0]])
    if fit:
        _, beta, cov, _ = fit
        result.update(beta=beta[-1], p=_two_sided(beta[-1], cov[-1, -1]))
    if len(mse) > 1:
        for key, loss in (("shuffle", mse[1:1+REPS]), ("lag", mse[1+REPS:])):
            if np.isfinite(loss).all():
                beats = int((loss <= mse[0] + 1.e-12).sum())
                result[key + "_beats"] = beats
                result[key + "_rate"] = beats / REPS
                result[key + "_p"] = (1 + beats) / (1 + REPS)
    return result


def _nulls(f, rng):
    # An entire sequence receives the same random lag. No wrapping or filling
    # holes. Only 27 distinct shifts exist, even with 999 draws.
    lagged = np.column_stack([f.shift(lag) for lag in range(26, 53)])
    keep = np.isfinite(lagged).all(1) & f.notna().to_numpy()
    values = f.to_numpy()[keep]
    out = np.full((len(f), 1 + 2 * REPS), np.nan)
    out[keep, 0] = values
    for k in range(1, REPS+1):
        out[keep, k] = rng.permutation(values)
    out[keep, 1+REPS:] = lagged[keep][:, rng.integers(27, size=REPS)]
    return out


def _leads(add, f, y, c):
    d = f.index
    signals = _nulls(f, np.random.default_rng(SEED)) if len(f) >= 79 else None
    for h in (1, 2, 4):
        target = y.shift(-h)
        oos = d + pd.Timedelta(weeks=h) >= FIRST_HOLDOUT
        primary = _evaluation(c, target, f.to_numpy()[:, None], h, oos) if len(f) else {"n": 0}
        add("lead", "all_eligible", f"t+{h}", **primary)
        null = _evaluation(c, target, signals, h, oos) if signals is not None else {"n": 0}
        add("lead", "matched", f"t+{h}", **null)


def _reverse(add, f, equity, usd):
    regressors = [r.shift(i) for r in (equity, usd) for i in range(1, 5)]
    fit = _hac(f, regressors)
    valid = pd.concat([f, *regressors], axis=1).dropna()
    for name, j in (("SPX", 1), ("DXY", 5)):
        out = dict(n=len(valid))
        if fit:
            n, beta, cov, r2 = fit
            block = cov[j:j+4, j:j+4]
            b = beta[j:j+4]
            out.update(model_r2=r2, beta_sum=b.sum())
            for lag, value in enumerate(b, 1):
                out[f"lag{lag}"] = value
            if np.linalg.matrix_rank(block) == 4:
                z = float(b @ np.linalg.solve(block, b)) / 2
                # Survival probability of chi-squared with four restrictions.
                if z >= 0:
                    out["joint_p"] = (1 + z) * math.exp(-z)
        add("reverse", "longest", name, **out)


def _regimes(add, f, equity, usd, dr):
    threshold = dr.abs().shift().rolling(52).median()
    big = (dr.abs() >= threshold) & (usd * dr > 0)
    masks = {
        "SPX_up": equity > 0, "SPX_down": equity < 0,
        "both_down": (equity < 0) & (usd < 0), "both_up": (equity > 0) & (usd > 0),
        "opposite": equity * usd < 0,
        "SPX_down_USD_up": (equity < 0) & (usd > 0),
        "SPX_up_USD_down": (equity > 0) & (usd < 0),
        "rates": big, "other": threshold.notna() & dr.notna() & ~big,
        "from_Sep18": f.index >= pd.Timestamp("2026-09-18"),
    }
    for name, mask in masks.items():
        add("regime", "longest", name, **_concurrent(f.where(mask), usd))


def _official(add, name, f, actual):
    pairs = pd.concat([f, actual], axis=1).dropna()
    stats = _concurrent(f, actual)
    out = dict(n=len(pairs), corr=stats.get("corr"))
    if len(pairs):
        x, y = pairs.iloc[:, 0], pairs.iloc[:, 1]
        out.update(sign_agreement=(np.sign(x) == np.sign(y)).mean())
        for i, d in enumerate((x-y).abs().nlargest(3).index, 1):
            out[f"miss{i}_period"] = d.date().isoformat()
            out[f"miss{i}_proxy"] = x[d]
            out[f"miss{i}_official"] = y[d]
    add("official", "monthly" if name == "TIC" else "weekly", name, **out)


def _nowcast(m, day):
    """Expects an as-reported monthly flow through day 15 or month end."""
    realized, naive, predicted = [], [], []
    for month in m.index[m.index >= FIRST_HOLDOUT]:
        cutoff = month if day == 0 else month.replace(day=day)
        train = m[(m.index < month) & (m.released <= cutoff) & m.TIC.notna()]
        observed = train.dropna(subset=["x"])
        if len(observed) < 12 or pd.isna(m.at[month, "TIC"]) or pd.isna(m.at[month, "x"]):
            continue
        design = np.column_stack([np.ones(len(observed)), observed.x])
        if np.linalg.matrix_rank(design) < 2:
            continue
        b = np.linalg.lstsq(design, observed.TIC.to_numpy(), rcond=None)[0]
        predicted.append(b[0] + b[1] * m.at[month, "x"])
        naive.append(train.TIC.iloc[-1])
        realized.append(m.at[month, "TIC"])
    out = dict(n=len(realized))
    if len(realized):
        e, ref = np.array(predicted) - realized, np.array(naive) - realized
        out.update(rmse=np.sqrt(np.mean(e**2)), rmse_naive=np.sqrt(np.mean(ref**2)),
                   mae=np.mean(abs(e)), mae_naive=np.mean(abs(ref)))
    return out


def run(weekly, monthly=None):
    """Return a tidy frozen-grid study, marking empty cells instead of imputing.

    Weekly index is a Friday. Optional MOF and KSD are aligned weekly net flows
    in USD bn. Monthly columns are flow (month-end as observed), optional flow15
    (observed through day 15), TIC (USD bn), released (publication date). For
    official comparisons use flow_actual if available for final monthly totals.
    """
    required = ["flow", "hedged", "global_us", "DXY", "SPX", "VIX", "spread",
                *CURRENCIES, *CURRENCIES.values(), "MOF", "KSD"]
    w = _calendar(weekly).reindex(columns=required).astype(float).loc[:LAST]
    if np.isinf(w.to_numpy()).any():
        raise ValueError("Infinite level or flow")
    for key in ("DXY", "SPX", "VIX", *CURRENCIES.values()):
        if (w[key] <= 0).any():
            raise ValueError("Use positive levels for " + key)
    dy = w.DXY.pct_change(fill_method=None) * 100
    eq = w.SPX.pct_change(fill_method=None) * 100
    dr = w.spread.diff()
    results = []

    def add(section, sample, cell, **kwargs):
        results.append(dict(section=section, basket=basket, sample=sample, cell=cell, **kwargs))

    for basket, x in (("unhedged", w.flow), ("combined", w.flow + w.hedged)):
        _replicate(add, x, dy, w.DXY)
        _leads(add, x, dy, [eq, w.VIX.diff(), dr])
        _reverse(add, x, eq, dy)
        _regimes(add, x, eq, dy, dr)
    for basket, pair in CURRENCIES.items():
        y = w[pair].pct_change(fill_method=None) * 100
        for h in (0, 1):
            add("currency", "longest", pair + f"_t+{h}", **_concurrent(w[basket], y.shift(-h)))
    for basket, key in (("Japan", "MOF"), ("Korea", "KSD")):
        _official(add, key, w[basket], w[key])

    basket = "unhedged"
    m = _calendar(pd.DataFrame() if monthly is None else monthly, weekly=False)
    if "flow_actual" not in m:
        m["flow_actual"] = m.get("flow", np.nan)
    m = m.reindex(columns=["flow", "flow15", "flow_actual", "TIC", "released"])
    m["released"] = pd.to_datetime(m.released, errors="raise").dt.normalize()
    m = m.loc[:"2026-11-30"].astype({k: float for k in m if k != "released"})
    if (m.released <= m.index).any():
        raise ValueError("TIC release date must be after the reference month")
    m.loc[m.released > pd.Timestamp("2026-12-15"), "TIC"] = np.nan
    _official(add, "TIC", m.flow_actual, m.TIC)
    for day, key in ((0, "flow"), (15, "flow15")):
        add("nowcast", "monthly", key, **_nowcast(m.assign(x=m[key]), day))

    result = pd.DataFrame(results)
    lead = result.section == "lead"
    # Single predictive family including both baskets and matched-sample tests.
    keys = ["p", "shuffle_p", "lag_p"]
    for key in keys:
        if key not in result:
            result[key] = np.nan
    p = result.loc[lead, keys].to_numpy(dtype=float)
    q = _bh(p.ravel()).reshape(p.shape)
    result.loc[lead, ["q", "shuffle_q", "lag_q"]] = q
    result["predictive_tests"] = int(np.isfinite(p).sum())
    result["cells"] = len(result)
    result["verdict"] = "DESCRIPTIVE ONLY"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weekly", required=True, help="Friday-indexed aggregate CSV. First column date.")
    parser.add_argument("--monthly", help="Optional TIC data. First column reference month.")
    parser.add_argument("--out", required=True, help="Local CSV for private review only")
    args = parser.parse_args()
    w = pd.read_csv(args.weekly, index_col=0)
    m = pd.read_csv(args.monthly, index_col=0) if args.monthly else None
    run(w, m).to_csv(args.out, index=False, float_format="%.12g")


if __name__ == "__main__":
    main()
