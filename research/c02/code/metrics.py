"""Fixed comparisons on a saved one-step panel. Does not build forecasts."""
from __future__ import annotations

from math import ceil, sqrt

import numpy as np
import pandas as pd
from scipy.stats import t as student

NA = float("nan")
START = pd.Period("2012-01", "M")
TEST = pd.Period("2024-01", "M")
PAN_START, PAN_END = pd.Period("2020-05"), pd.Period("2021-12")
THIN = {"paye_flash", "paye_revision"}


def is_pause(periods):
    return (periods >= PAN_START) & (periods <= PAN_END)


def benchmarks(series, t, names):
    """Only series values strictly before t may be passed here."""
    if not series.empty and series.index.max() >= t:
        raise ValueError("Target history crosses forecast origin")
    last = float(series.loc[t - 1])
    out = {"rw": last}
    history = series.reindex(pd.period_range(t - 180, t - 1, freq="M")).to_numpy(float)
    pair = np.isfinite(history[1:]) & np.isfinite(history[:-1])
    x, y = history[:-1][pair], history[1:][pair]
    fallback = len(x) < 3 or np.ptp(x) == 0
    if fallback:
        out["ar1"] = last
    else:
        a = x - x.mean()
        out["ar1"] = float(y.mean() + (a @ (y - y.mean()) / (a @ a)) * (last - x.mean()))
    if "zero" in names:
        out["zero"] = 0.0
    if "seasonal_rw" in names:
        out["seasonal_rw"] = float(series.get(t - 12, NA))
    return out, bool(fallback)


def dm(months, model, base, lag=3):
    """Two-sided, one-step HLN. Zero cross-products at skipped calendar dates."""
    d = np.square(base) - np.square(model)
    n = len(d)
    if n < 5:
        return NA, NA
    z = d - np.mean(d)
    # Padding missing months AFTER centring enforces calendar lags.
    ordinals = pd.PeriodIndex(months, freq="M").asi8
    if np.any(np.diff(ordinals) <= 0):
        raise ValueError("Loss differential must have unique, ordered months")
    path = np.zeros(ordinals[-1] - ordinals[0] + 1)
    path[ordinals - ordinals[0]] = z
    variance = path @ path
    for j in range(1, lag + 1):
        variance += 2 * (1 - j / (lag + 1)) * (path[j:] @ path[:-j])
    variance /= n
    if variance <= 0 or not np.isfinite(variance):
        return NA, NA
    score = float(d.mean() * sqrt((n - 1) / variance))
    return score, float(2 * student.sf(abs(score), n - 1))


def bh(p):
    """Include unavailable tests as p=1. Monotonic adjusted values."""
    p = np.nan_to_num(np.asarray(p, float), nan=1)
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    q = np.ones_like(p)
    q[order] = np.minimum(1.0, np.minimum.accumulate(ranked[::-1])[::-1])
    return q


def width(errors):
    vals = np.abs(np.asarray(errors[-60:], float))
    if len(vals) < 24:
        return NA
    k = ceil(0.68 * (len(vals) + 1))
    return float(np.sort(vals)[k - 1])


def add_widths(frame):
    """Compute each interval from earlier errors, then append this origin."""
    frame = frame.sort_values(["target", "model", "origin"]).reset_index(drop=True)
    band = np.full(len(frame), NA)
    for (target, _), rows in frame.groupby(["target", "model"]):
        if target in THIN:
            continue
        history = []
        for row in rows.itertuples():
            band[row.Index] = width(history)
            if np.isfinite(row.error) and not is_pause(row.origin):
                history.append(row.error)
    frame["band"] = band
    return frame


def rounded(values, target):
    precision = 1 if target.startswith("paye_") else 10
    x = np.asarray(values) * precision
    return np.sign(x) * np.floor(abs(x) + .5 + 1e-12)


def _sign(z):
    return np.where(abs(z) <= 1e-10, 0, np.sign(z))


def _rms(e):
    return float(np.sqrt(np.mean(e ** 2))) if len(e) else NA


def _accuracy(rows, target):
    if not len(rows):
        return {}
    e = rows.error.to_numpy(float)
    f, a, p = [rows[x].to_numpy(float) for x in ("forecast", "actual", "previous")]
    fr, ar, pr = [rounded(x, target) for x in (f, a, p)]
    widths = rows.band.to_numpy(float)
    ok = np.isfinite(widths)
    return {
        "first": str(rows.origin.min()), "last": str(rows.origin.max()),
        "rmse": _rms(e), "mae": np.mean(abs(e)), "bias": e.mean(),
        "hit": np.mean(_sign(fr - pr) == _sign(ar - pr)),
        "hit_raw": np.mean(_sign(f - p) == _sign(a - p)),
        "interval_n": ok.sum(),
        "coverage68": np.mean(abs(e[ok]) <= widths[ok] + 1e-12) if ok.any() else NA,
        "ar_fallbacks": int(rows.ar_fallback.sum()),
    }


def _verdict(n, beats, p, complete):
    if not beats:
        return "NO EDGE"
    if complete and np.isfinite(p) and p < .10:
        return "EDGE"
    return "WATCH"


def _compare(group, split, registry, dev):
    target = registry.target.iloc[0]
    refs = sorted(registry.loc[registry.role == "benchmark", "model"])
    panel = group.pivot(index="origin", columns="model", values="error").sort_index()
    n = len(panel)
    full = [k for k in refs if n and k in panel and panel[k].count() == n]
    best = min(full, key=lambda k: (_rms(panel[k].to_numpy()), k)) if full else ""
    fixed = dev.get(target, "")
    result = []
    for item in registry.itertuples():
        m = item.model
        series = group.loc[group.model.eq(m) & np.isfinite(group.error)].sort_values("origin")
        row = dict(split=split, target=target, model=m, role=item.role, purpose=item.purpose,
                   n=len(series), panel_n=n, **_accuracy(series, target), best=best,
                   complete_menu=bool(n and len(full) == len(refs)), locked=fixed)
        if len(series) and best:
            e = series.error.to_numpy(float)
            months = series.origin
            b = panel.loc[months, best].to_numpy(float)
            stat, p = dm(months, e, b)
            row.update(best_rmse=_rms(b), dm=stat, dm_p=p, p_lag0=dm(months, e, b, 0)[1],
                       p_lag6=dm(months, e, b, 6)[1])
            if fixed in full:
                y = panel.loc[months, fixed].to_numpy(float)
                row.update(locked_rmse=_rms(y), locked_p=dm(months, e, y)[1])
            if item.role != "benchmark":
                if len(series) != n:
                    raise ValueError(f"Model {target} {m} lacks common support")
                if "seasonal_rw" in panel:
                    sr = panel["seasonal_rw"].to_numpy(float)
                    ok = np.isfinite(sr)
                    row.update(srw_n=ok.sum(), matched_model_rmse=_rms(e[ok]),
                               matched_srw_rmse=_rms(sr[ok]),
                               matched_srw_p=dm(months[ok], e[ok], sr[ok])[1])
                if split == "holdout":
                    row["label"] = _verdict(n, row["rmse"] < row["best_rmse"], p, row["complete_menu"])
                    if n > 1:
                        sq = panel[full].to_numpy(float)**2
                        gains = (sq.sum(axis=0) - sq).min(axis=1) - (e @ e - e**2)
                        row["loo_wins"] = int((gains > 0).sum())
                        row["loo_worst_mse_gap"] = gains.min() / (n - 1)
                        row["most_helpful"] = str(months.iloc[int(np.argmax(b**2 - e**2))])
        elif item.role != "benchmark" and split == "holdout":
            row["label"] = "NO EDGE"
        result.append(row)
    return result


def scores(panel, registry, split, locked=None):
    """Show even untestable rows rather than silently dropping them."""
    locked = locked or {}
    result = []
    for target, grid in registry.groupby("target", sort=False):
        result.extend(_compare(panel[panel.target == target], split, grid, locked))
    out = pd.DataFrame(result)
    if split == "holdout":
        test = out.role.ne("benchmark")
        out.loc[test, "bh_q"] = bh(out.loc[test, "dm_p"])
    return out


def robustness(panel, registry, dev):
    """Additional descriptive CPI slices on the already evaluated rows."""
    is_cpi = registry.release.eq("cpi")
    history = panel[panel.target.isin(registry.target[is_cpi])]
    hold = history[history.origin >= TEST]
    reset = hold.origin.dt.month.isin([1, 4, 7, 10])
    slices = {
        "quarterly_reset": hold[reset],
        "between_resets": hold[~reset],
        "novembers_2012_on": history[history.origin.dt.month.eq(11)],
        "novembers_ex_pause": history[history.origin.dt.month.eq(11) & ~is_pause(history.origin)],
    }
    records = []
    for name, sample in slices.items():
        comp = scores(sample, registry[is_cpi], name, dev)
        for target, block in comp.groupby("target", sort=False):
            s = block[block.model.eq("seasonal_mean")].iloc[0]
            for m in block[block.role.ne("benchmark")].itertuples():
                records.append(dict(subset=name, target=target, model=m.model, n=m.n,
                                    rmse=m.rmse, best=m.best, best_rmse=m.best_rmse,
                                    seasonal_rmse=s.rmse, mae=m.mae, seasonal_mae=s.mae,
                                    squared_gain_vs_seasonal=m.n*(s.rmse**2-m.rmse**2)))
    return pd.DataFrame(records)
