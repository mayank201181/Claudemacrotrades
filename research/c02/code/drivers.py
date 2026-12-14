"""Class-level UK CPI proxies. Inputs stop before the print. All returns are in %."""

from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd
from dateutil.easter import easter


# New and prior typical annual bills at matched usage, GBP. See definitions.md.
# Retail support, rebasing and VAT belong in these ratios. They are not extra shocks.
CAP = {
    "2019-04": (1254, 1137), "2019-10": (1179, 1254),
    "2020-04": (1162, 1179), "2020-10": (1042, 1126),
    "2021-04": (1138, 1042), "2021-10": (1277, 1138),
    "2022-04": (1971, 1277), "2022-10": (2500, 1971),
    "2023-01": (2500, 2500), "2023-04": (2500, 2500),
    "2023-07": (2074, 2500), "2023-10": (1923, 2074),
    "2024-01": (1928, 1834), "2024-04": (1690, 1928),
    "2024-07": (1568, 1690), "2024-10": (1717, 1568),
    "2025-01": (1738, 1717), "2025-04": (1849, 1738),
    "2025-07": (1720, 1849), "2025-10": (1755, 1720),
    "2026-01": (1758, 1755), "2026-04": (1641, 1758),
    "2026-07": (1663, 1477), "2026-10": (1723, 1663),
}

# PolicyEngine tables, pinned in definitions.md. GBP/litre of alcohol, then
# GBP/stick and GBP/kg of hand-rolling tobacco. No pre-schedule extrapolation.
ALCOHOL = {
    "2023-08-01": (31.64, 24.77, 21.01),
    "2025-02-01": (32.79, 25.67, 21.78),
    "2026-02-01": (33.99, 26.61, 22.58),
}
TOBACCO = {
    "2023-11-22": (0.31670, 412.32),
    "2024-10-30": (0.33458, 476.83),
    "2025-11-26": (0.35350, 503.80),
    "2026-10-01": (0.39409, 574.30),
}


def _normalise(row, columns):
    values = row.reindex(columns).to_numpy(dtype=float)
    if np.isfinite(values).all() and min(values) >= 0 and values.sum() > 0:
        return values / values.sum()
    return None


def _nearest(day, weekday):
    return day + timedelta(days=(weekday - day.weekday() + 3) % 7 - 3)


def collection(month):
    return _nearest(date(month.year, month.month, 15), 1)


def _other_tuesday(day):
    return day + timedelta(days=7 if day.day <= 14 else -7)


def _quote(fuel, day):
    near = fuel.loc[pd.Timestamp(day) - pd.Timedelta(days=7):pd.Timestamp(day)]
    if near.empty:
        return None
    values = near.iloc[-1][["petrol", "diesel"]].to_numpy(dtype=float)
    if not (np.isfinite(values).all() and min(values) > 0):
        return None
    return values, near.index[-1].date().isoformat()


def _motor(t, annual_row, fuel, history):
    current_day, prior_day = collection(t), collection(t - 1)
    current, prior = _quote(fuel, current_day), _quote(fuel, prior_day)
    if current is None or prior is None:
        return {}, {"available": False}
    weights = _normalise(annual_row, ["L8BK", "L8BJ", "L8BL"])
    # Do not assume the earliest five-digit back history was available at launch.
    if str(t) < "2017-03" or weights is None:
        weights = np.array([2/3, 1/3, 0])
    lubricant = history["L7FQ"].dropna()
    lube = float(lubricant.mean()) if len(lubricant) else 0.0

    def move(new, old):
        return float(weights[:2] @ (100 * (new / old - 1)) + weights[2] * lube)

    forecast = move(current[0], prior[0])
    info = {
        "tuesday": current_day.isoformat(), "prior_tuesday": prior_day.isoformat(),
        "quote": current[1], "prior_quote": prior[1],
        "petrol_diesel_pence": current[0].tolist(),
        "prior_petrol_diesel_pence": prior[0].tolist(),
        "petrol_diesel_lube_shares": weights.tolist(), "lube_mom": lube,
        "petrol_diesel_mom": (100 * (current[0] / prior[0] - 1)).tolist(),
        "class_mom": forecast,
    }
    if str(t) == "2026-11":
        # Input stresses, never additional scored specifications.
        for key, day in (("current", current_day), ("prior", prior_day)):
            alt = _other_tuesday(day)
            q = _quote(fuel, alt)
            if q is not None:
                stress = move(q[0], prior[0]) if key == "current" else move(current[0], q[0])
                info[key + "_date_stress"] = {
                    "tuesday": alt.isoformat(), "quote": q[1], "class_mom": stress,
                    "class_delta_pp": stress - forecast,
                }
    return {"D7EC": forecast}, info


@lru_cache(maxsize=512)
def _school_days(month):
    """Calendar-day overlaps of Easter and half-term breaks with a month."""
    year = month.year
    first = date(year, month.month, 1)
    last = date(year, month.month, month.days_in_month)

    def overlap(start, end):
        return max(0, (min(end, last) - max(start, first)).days + 1)

    sunday = easter(year)
    may_end = date(year, 5, 31)
    mondays = (
        _nearest(date(year, 2, 16), 0),
        may_end - timedelta(days=may_end.weekday()),
        _nearest(date(year, 10, 26), 0),
    )
    return (
        overlap(sunday - timedelta(days=7), sunday + timedelta(days=7)),
        sum(overlap(d - timedelta(days=2), d + timedelta(days=6)) for d in mondays),
    )


def _travel(t, history):
    def counts(month):
        return _school_days(month) + _school_days(month - 1)

    holidays = counts(t)
    distance = np.abs(np.asarray([counts(m) for m in history.index]) - holidays).sum(axis=1)
    weights = 1 / (1 + distance / 7)
    estimates = {}
    for cdid in ("D7EH", "D7FN"):
        values = history[cdid].to_numpy(dtype=float)
        ok = np.isfinite(values)
        if ok.any():
            estimates[cdid] = float(np.average(values[ok], weights=weights[ok]))
    return estimates, {"easter_half_days": holidays[:2], "prior_easter_half_days": holidays[2:]}


def _rent(monthly, changes, history):
    mix = _normalise(monthly.iloc[-1], ["KYHN", "KYHO"])
    private = changes["KYHJ"].iloc[-3:]
    social = history["KYHK"].dropna()
    if mix is None or len(social) == 0 or private.count() != 3:
        return {}, {"available": False}
    moves = [float(private.mean()), float(social.mean())]
    return {"D7CE": float(mix @ moves)}, {
        "private_nonprivate_shares": mix.tolist(), "private_nonprivate_mom": moves,
    }


def _alcohol(t, seasonal):
    def rates(month):
        available = [v for k, v in ALCOHOL.items() if k <= collection(month).isoformat()]
        return np.array(available[-1]) if available else None

    prior = rates(t - 1)
    if prior is None:
        return {}, {"rates_available": False}
    delta = 100 * (rates(t) / prior - 1)
    step = delta * [0.40, 0.30, 0.25]
    estimates = {
        k: float(seasonal[k] + x)
        for k, x in zip(("D7DG", "D7DH", "D7DI"), step) if x != 0
    }
    return estimates, {"spirits_wine_beer_impulse_pp": step.tolist()}


def _retail_impulse(monthly, annual, first, new, old):
    """Translate a specific-duty shock to retail prices at the pre-event level."""
    before = first - 1
    year = first.year - int(first.month <= 2)
    mix = _normalise(annual.loc[year], ["L85Z", "L863"])
    pack = monthly.loc[:before, "CZMP"].dropna()
    if mix is None or pack.empty or not pack.iloc[-1] > 0:
        return None
    price = pack.iloc[-1] / 100
    if pack.index[-1] != before:
        pair = monthly["L7AQ"].reindex([pack.index[-1], before]).to_numpy(dtype=float)
        if not np.all(pair > 0):
            return None
        price *= pair[1] / pair[0]
    cigarette = 100 * (20 * (new[0] - old[0])) / ((1/1.2 - 0.165) * price)
    other = 60 * (new[1] / old[1] - 1)
    return float(mix @ [cigarette, other])


def _tobacco(t, monthly, annual, changes, history):
    available = [(k, v) for k, v in TOBACCO.items() if k <= collection(t).isoformat()]
    if len(available) < 2 or history["D7CB"].count() == 0:
        return {}, {"step_history_available": False}
    date_key, new = available[-1]
    first = pd.Period(date_key, freq="M")
    if date_key > collection(first).isoformat():
        first += 1
    base = float(history["D7CB"].median())
    info = {"last_effective": date_key, "first_collection": str(first), "base_mom": base}
    impulse = extra = 0.0
    if t in (first, first + 1):
        impulse = _retail_impulse(monthly, annual, first, new, available[-2][1])
        if impulse is None:
            return {}, {"available": False}
        extra = 2 * impulse / 3
        if t == first + 1:
            earlier = changes.loc[(t - 181):(t - 2), "D7CB"]
            previous_base = earlier[earlier.index.month == first.month].median()
            observed = changes.at[first, "D7CB"]
            if not np.isfinite([previous_base, observed]).all():
                return {}, {"available": False}
            excess = float(observed - previous_base)
            extra = float(np.clip(impulse - excess, 0, extra))
            info["first_excess_pp"] = excess
    info.update(total_impulse_pp=impulse, current_impulse_pp=extra)
    return {"D7CB": base + extra}, info


def adjust(t, monthly, annual, fuel, seasonal):
    """Return m/m overrides keyed by index CDID and a JSON-ready audit record."""
    year = t.year - int(t.month <= 2)
    if monthly.index.max() != t - 1 or annual.index.max() != year or fuel.index.max() > t.end_time:
        raise ValueError(f"CPI proxy inputs not cut to the intended origin {t}")
    cols = ["L7FQ", "D7EH", "D7FN", "KYHJ", "KYHK", "D7CB"]
    calendar = pd.period_range(t - 182, t - 1, freq="M")
    prices = monthly.loc[:, cols].reindex(calendar)
    changes = prices.where(prices > 0).pct_change(fill_method=None).iloc[1:] * 100
    last_180 = changes.iloc[-180:]
    history = last_180[last_180.index.month == t.month]
    updates, diagnostics = {}, {}
    for name, (moves, info) in (
        ("fuel", _motor(t, annual.loc[year], fuel, history)),
        ("travel", _travel(t, history)),
        ("rents", _rent(monthly, changes, history)),
        ("alcohol", _alcohol(t, seasonal)),
        ("tobacco", _tobacco(t, monthly, annual, changes, history)),
    ):
        updates.update(moves)
        diagnostics[name] = info
    if str(t) >= "2019-04":
        if str(t) > "2026-11":
            raise ValueError("Extend the dated tariff ledger before rolling the forecast")
        reset = CAP.get(str(t))
        movement = 100 * (reset[0] / reset[1] - 1) if reset else 0.0
        updates.update(D7DT=movement, D7DU=movement)
        diagnostics["energy"] = {"reset_new_prior_gbp": reset, "class_mom": movement}
    return updates, diagnostics
