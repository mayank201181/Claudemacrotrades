"""Monthly labour bridges. All dates are reference-end periods, including LMS
three-month windows after adjusting their original middle-month dates.

The archive's actuals stand in for initial prints of unemployment and claims.
Only vintage() reads later calendar revisions. Pay targets and stock inputs use
the dated, revised LMS snapshot. See definitions.md for the vintage limits.
"""

import numpy as np
import pandas as pd

_PAY = {
    "awe_whole": ("KAI7", "KAI8", "KAI9"),
    "awe_private": ("KAJ2", "KAJ3", "KAJ4"),
}
_INDUSTRIES = ("K5DO", "K5DU", "K5DX", "K5E2")
_WEIGHTS = np.array([0.60, 0.25, 0.15])
_LAGS = (1, 2, 3, 6, 9, 12)


def targets(lms, calendar=None):
    """Published YoY rates, UK unemployment rate (%) and claimant change (k)."""
    series = {}
    for name, (_, single, three) in _PAY.items():
        series[name + "_1m"] = lms[single].dropna()
        series[name + "_3m"] = lms[three].dropna()
    if calendar is not None and "lfs" in calendar:
        series["unemployment"] = calendar["lfs"].dropna()
    if calendar is not None and "claimant" in calendar:
        series["claimant_change"] = calendar["claimant"].dropna()
    return series


def _pay(lms, t):
    # Short slices exclude the forecast month's level and growth rates.
    level_cols = ("KAI7", "KAJ2", "KAJ5", *_INDUSTRIES)
    levels = lms.loc[t - 14 : t - 1, list(level_cols)]
    if len(levels) != 14 or not (levels.to_numpy() > 0).all():
        raise ValueError(f"Incomplete regular pay levels before {t}")
    slopes = [(np.log(levels.loc[t - 1] / levels.loc[t - 1 - k]) / k) for k in (3, 6, 12)]
    drift = pd.concat(slopes, axis=1).median(axis=1)
    sector = drift.loc[list(_INDUSTRIES)].median()
    private = (2 * drift.KAJ2 + sector) / 3
    whole = 0.8 * private + 0.2 * drift.KAJ5
    out = {}
    for name, (level, single, three) in _PAY.items():
        d = private if name == "awe_private" else whole
        past = levels[level]
        projected = [past[t - j] * np.exp(j * d) for j in (1, 2, 3)]
        point = float(_WEIGHTS @ projected)
        incoming = 100 * (point / past[t - 12] - 1)
        # Use reported growth for the retained two months, rounded GBP for weights.
        old = lms.loc[t - 3 : t - 1, single].to_numpy(dtype=float)
        prior = float(lms.at[t - 1, three])
        if len(old) != 3 or not np.isfinite([*old, prior]).all():
            raise ValueError(f"Incomplete {name} growth before {t}")
        base = past.loc[t - 14 : t - 12].to_numpy(dtype=float)
        weights = base / base.sum()
        fixed = float(weights[:2] @ old[1:])
        out[name] = {
            "forecast_1m": float(incoming),
            "forecast_3m": float(fixed + weights[2] * incoming),
            "pay_carry": float(fixed + weights[2] * old[2]),
            "previous_3m": prior,
            "drop_yoy": float(old[0]),
            "lag_2_yoy": float(old[1]),
            "lag_1_yoy": float(old[2]),
            "incoming_weight": float(weights[2]),
            "projected_level": point,
            "previous_level": float(past[t - 1]),
            "base_level": float(past[t - 12]),
            "forecast_mom": float(100 * (point / past[t - 1] - 1)),
            "base_mom": float(100 * (past[t - 12] / past[t - 13] - 1)),
            "drift_log_pct": float(100 * d),
            "sector_log_pct": float(100 * sector),
            "private_log_pct": float(100 * private),
            "public_log_pct": float(100 * drift.KAJ5),
        }
    return out


def _stocks(lms, first, last):
    """U and E in thousands through 'last'. Do not use same-release stocks."""
    dates = pd.period_range(first, last, freq="M")
    stocks = lms.loc[: last - 1, ["MGSC", "MGRZ", "S2PO", "S2PN"]].reindex(dates - 1)
    stocks.index = dates
    disruption = (dates >= pd.Period("2023-08")) & (dates <= pd.Period("2023-11"))
    u = stocks.MGSC.mask(disruption, stocks.S2PO)
    e = stocks.MGRZ.mask(disruption, stocks.S2PN)
    return u, e


def _vacancy_change(lms, end):
    # Vacancies are also middle-month dated, but published one cycle earlier.
    dates = pd.period_range(end - 183, end, freq="M")
    v = lms.loc[: end - 1, "AP2Y"].reindex(dates - 1)
    v.index = dates
    return v.diff(3)


def _ridge(y, features, t, fallback):
    """Robustly scale in-window, then solve a ridge with a free intercept."""
    x = pd.DataFrame(features).reindex(pd.period_range(t - 180, t, freq="M"))
    train = x.iloc[:-1].assign(response=y.loc[: t - 1]).dropna().to_numpy(dtype=float)
    now = x.iloc[-1].to_numpy(dtype=float)
    n = len(train)
    if n < 48 or not np.isfinite(now).all():
        return float(fallback), n, {"fallback": float(fallback)}
    centre = np.median(train, axis=0)
    mad = 1.4826 * np.median(np.abs(train - centre), axis=0)
    scale = np.where(mad > 0, mad, train.std(axis=0))
    scale[scale == 0] = 1
    z = np.clip((train - centre) / scale, -3, 3)
    z_now = np.clip((now - centre[:-1]) / scale[:-1], -3, 3)
    mean = z.mean(axis=0)
    demeaned = z - mean
    a, b = demeaned[:, :-1], demeaned[:, -1]
    beta = np.linalg.solve(a.T @ a + 60.0 * np.eye(len(now)), a.T @ b)
    intercept = centre[-1] + scale[-1] * (mean[-1] - mean[:-1] @ beta)
    parts = {"intercept": float(intercept)}
    parts.update(zip(x.columns, (scale[-1] * z_now * beta).tolist()))
    return sum(parts.values()), n, parts


def _unemployment(lms, t, actual):
    u, e = _stocks(lms, t - 193, t - 1)
    u0, e0 = float(u[t - 1]), float(e[t - 1])
    prior = float(actual[t - 1])
    if not (u0 > 0 and e0 > 0 and np.isfinite(prior)):
        raise ValueError(f"Missing previous unemployment inputs at {t}")
    vacancies = _vacancy_change(lms, t)

    def project(stock):
        delta = stock.diff()
        x = {f"lag_{lag}": delta.shift(lag, freq="M") for lag in _LAGS}
        x["vacancy_3m"] = vacancies
        return _ridge(delta, x, t, 0.0)

    du, n_u, u_parts = project(u)
    de, n_e, e_parts = project(e)
    change = 100 * ((u0 + du) / (u0 + du + e0 + de) - u0 / (u0 + e0))
    return {
        "forecast": prior + change,
        "previous": prior,
        "u": u0,
        "e": e0,
        "du": du,
        "de": de,
        "vacancy_3m": float(vacancies[t]),
        "stock_effect_pp": change,
        "n_u": n_u,
        "n_e": n_e,
        "u_parts": u_parts,
        "e_parts": e_parts,
    }


def _claimants(lms, t, actual):
    # t is one month later than the LFS endpoint reported in this release.
    prior = actual.loc[: t - 1].reindex(pd.period_range(t - 183, t - 1, freq="M"))
    if not np.isfinite(prior[t - 1]):
        raise ValueError(f"Missing previous claimant change at {t}")
    u, e = _stocks(lms, t - 185, t - 2)
    x = {
        "lag_1": prior.shift(1, freq="M"),
        "lag_2_3": prior.rolling(2).mean().shift(2, freq="M"),
        "vacancy_3m": _vacancy_change(lms, t - 1).shift(1, freq="M"),
        "u_3m": u.diff(3).shift(2, freq="M"),
        "e_3m": e.diff(3).shift(2, freq="M"),
    }
    point, n, parts = _ridge(prior, x, t, prior[t - 1])
    return {
        "forecast": point,
        "previous": float(prior[t - 1]),
        "n_fit": n,
        "parts": parts,
        **{key: float(series[t]) for key, series in x.items()},
    }


def bridge(lms, month, calendar=None):
    """Forecast detail for eligible targets with the given reference month."""
    t = pd.Period(month, freq="M")
    out = {}
    if t - 1 in lms.index:
        out.update(_pay(lms, t))
    if calendar is not None:
        if "lfs" in calendar and t - 1 in calendar["lfs"].index:
            out["unemployment"] = _unemployment(lms, t, calendar["lfs"])
        if "claimant" in calendar and t - 1 in calendar["claimant"].index:
            out["claimant_change"] = _claimants(lms, t, calendar["claimant"])
    return out


def forecasts(lms, month, calendar=None):
    """Point forecasts by target and model. pay_carry is a benchmark."""
    detail = bridge(lms, month, calendar)
    points = {}
    for name in _PAY:
        if name in detail:
            pay = detail[name]
            points[name + "_1m"] = {"pay_bridge": pay["forecast_1m"]}
            points[name + "_3m"] = {"pay_bridge": pay["forecast_3m"], "pay_carry": pay["pay_carry"]}
    if "unemployment" in detail:
        points["unemployment"] = {"lf_flows": detail["unemployment"]["forecast"]}
    if "claimant_change" in detail:
        points["claimant_change"] = {"claim_flows": detail["claimant_change"]["forecast"]}
    return points


def vintage(lms, calendar, regular=None):
    """Pre-pause descriptive revision scales, independent of the forecasts."""
    dates = pd.period_range("2012-01", "2023-06", freq="M")
    rate = lms["MGSX"].shift(1, freq="M").reindex(dates)
    gaps = {
        "lfs": rate - calendar["lfs"].reindex(dates),
        "lfs_overlap": rate - lms["S2PU"].shift(1, freq="M").reindex(dates),
        "awe_total": lms["KAC3"].reindex(dates) - calendar["awe_total"].reindex(dates),
        "claimant": calendar["claimant_revised"].reindex(dates) - calendar["claimant"].reindex(dates),
    }
    if regular is not None:
        pay_dates = dates[dates >= pd.Period("2014-11")]
        diff = lms["KAI9"].reindex(pay_dates) - regular.reindex(pay_dates)
        gaps["awe_regular"] = diff.drop(pd.Period("2020-06")).reindex(pay_dates)
    stats = {}
    for name, gap in gaps.items():
        for suffix, values in (("", gap), ("_diff", gap.diff())):
            x = values.dropna().to_numpy(dtype=float)
            if not len(x):
                raise ValueError(f"No matched observations for {name + suffix}")
            stats[name + suffix] = {
                "n": len(x),
                "bias": float(x.mean()),
                "rmse": float(np.sqrt(np.mean(x**2))),
                "mae": float(np.mean(abs(x))),
                "sd": float(x.std()),
            }
    return stats
