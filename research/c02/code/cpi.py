"""Monthly UK CPI class forecasts and a chain-consistent bridge to the annual rate."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import drivers

# MM23 price index, published annual rate and published monthly rate, respectively.
BASKETS = {
    "cpi": ("D7BT", "D7G7", "D7OE"),
    "core": ("DKC6", "DKO8", "DKI7"),
    "services": ("D7F5", "D7NN", "D7MV"),
    "goods": ("D7F4", "D7NM", "D7MU"),
}
DIVISIONS = "CHZR CHZS CHZT CHZU CHZV CHZW CHZX CHZY CHZZ CJUU CJUV CJUW".split()
CLASS_MAP = pd.read_csv(Path(__file__).with_name("cpi_map.csv"), dtype={"coicop": str})
INDEX = CLASS_MAP.index_cdid.tolist()
WEIGHT = CLASS_MAP.weight_cdid.tolist()
SECTORS = {
    "cpi": np.ones(len(INDEX), dtype=bool),
    "core": CLASS_MAP.core.to_numpy(dtype=bool),
    "services": CLASS_MAP.sector.eq("services").to_numpy(),
    "goods": CLASS_MAP.sector.eq("goods").to_numpy(),
}


def _weight_year(month):
    # The final annual basket is unavailable before both early-year releases.
    return month.year - int(month.month <= 2)


def _weight_checks(annual, year):
    row = annual.loc[year]
    weight = row.loc[WEIGHT].to_numpy(dtype=float)
    if not np.isfinite(weight).all() or (weight < 0).any():
        raise ValueError(f"Invalid MM23 class weights for {year}")
    group = CLASS_MAP.coicop.str[:2]
    tests = [weight.sum() - 1000]
    for i, cdid in enumerate(DIVISIONS, 1):
        tests.append(weight[group.eq(f"{i:02d}").to_numpy()].sum() - row[cdid])
    for sector, cdid in [("core", "A9FU"), ("goods", "ICVH"), ("services", "ICVI")]:
        tests.append(weight[SECTORS[sector]].sum() - row[cdid])
    gap = float(np.max(np.abs(tests)))
    if not gap <= 0.01:
        raise ValueError(f"MM23 basket mismatch {gap} per thousand for {year}")
    return weight, gap


def _shares(month, monthly, annual):
    year = _weight_year(month)
    weight, gap = _weight_checks(annual, year)
    prices = monthly.loc[[pd.Period(year=year, month=1, freq="M"), month - 1], INDEX]
    if not np.isfinite(prices).all().all() or (prices <= 0).any().any():
        raise ValueError(f"Missing or nonpositive CPI price-update anchors for {month}")
    adjusted = weight * (prices.iloc[1] / prices.iloc[0]).to_numpy()
    return weight, adjusted / adjusted.sum(), gap


def _history(month, monthly):
    # An explicit calendar grid prevents a missing row from creating a multi-month return.
    calendar = pd.period_range(month - 181, month - 1, freq="M")
    prices = monthly.loc[:, INDEX].reindex(calendar)
    changes = prices.where(prices > 0).pct_change(fill_method=None).iloc[1:] * 100
    seasonal = changes.loc[changes.index.month == month.month].mean().fillna(0)
    recent = changes.iloc[-12:]
    good = (recent.count() == 12) & (changes.count() >= 60)
    trend = (0.5 * (recent.mean() - changes.mean())).where(good, 0)
    return seasonal, trend


@dataclass
class _Origin:
    weight: np.ndarray
    share: np.ndarray
    factors: dict
    moves: dict
    overrides: set
    forecasts: dict
    diagnostics: dict


class CPI:
    """Require monthly PeriodIndex, integer annual years and daily-indexed fuel quotes."""

    def __init__(self, mm, weights, fuel):
        for df in (mm, weights, fuel):
            if not df.index.is_unique or not df.index.is_monotonic_increasing:
                raise ValueError("CPI inputs must have sorted unique dates")
        self.mm, self.weights, self.fuel = mm, weights, fuel
        self._last_month = self._last = None

    def targets(self):
        return {
            f"{basket}_{term}": self.mm[cdid].dropna()
            for basket, (_, yoy, mom) in BASKETS.items()
            for term, cdid in (("yoy", yoy), ("mom", mom))
        }

    def _origin(self, month):
        if month == self._last_month:
            return self._last
        monthly = self.mm.loc[: month - 1]
        annual = self.weights.loc[: _weight_year(month)]
        fuel = self.fuel.loc[: month.end_time]
        weight, share, gap = _shares(month, monthly, annual)
        seasonal, trend = _history(month, monthly)
        updates, info = drivers.adjust(month, monthly, annual, fuel, seasonal.to_dict())
        if set(updates) - set(INDEX) or not np.isfinite(list(updates.values())).all():
            raise ValueError(f"Unexpected CPI driver output at {month}")
        proxy = seasonal.copy()
        for cdid, change in updates.items():
            proxy.at[cdid] = change
            trend.at[cdid] = 0
        moves = {
            "seasonal_mean": seasonal.to_numpy(),
            "drivers": proxy.to_numpy(),
            "drivers_trend": (proxy + trend).to_numpy(),
        }
        forecasts, factors = {}, {}
        for basket, (index, yoy, mom) in BASKETS.items():
            prev = monthly.at[month - 1, index]
            base = monthly.at[month - 12, index]
            prior_rates = monthly.loc[month - 1, [yoy, mom]]
            if not (prev > 0 and base > 0 and np.isfinite(prior_rates).all()):
                raise ValueError(f"Missing {basket} anchor for {month}")
            factor = factors[basket] = float(prev / base)
            mask = SECTORS[basket]
            w = share[mask] / share[mask].sum()
            prediction = {k: float(w @ v[mask]) for k, v in moves.items()}
            forecasts[f"{basket}_mom"] = prediction
            forecasts[f"{basket}_yoy"] = {
                k: 100 * (factor * (1 + m / 100) - 1) for k, m in prediction.items()
            }
        diagnostics = {
            **info,
            "aggregation": {
                "classes": len(INDEX),
                "weight_year": _weight_year(month),
                "weight_total": float(weight.sum()),
                "weight_max_gap": gap,
                "factors": factors,
                "override_cdids": sorted(updates),
            },
        }
        self._last = _Origin(weight, share, factors, moves, set(updates), forecasts, diagnostics)
        self._last_month = month
        return self._last

    def forecasts(self, month):
        return {k: dict(v) for k, v in self._origin(month).forecasts.items()}

    def diagnostics(self, month):
        return self._origin(month).diagnostics

    def components(self, month, model_id):
        """Basket-specific changes from printed prior YoY, each with a reconciliation."""
        origin = self._origin(month)
        monthly = self.mm.loc[: month - 1]
        annual = self.weights.loc[: _weight_year(month)]
        base_weight, base_share, _ = _shares(month - 12, monthly, annual)
        base_prices = monthly.loc[[month - 13, month - 12], INDEX]
        if not np.isfinite(base_prices).all().all() or (base_prices <= 0).any().any():
            raise ValueError("Missing class price in base period")
        factor = origin.factors["cpi"]
        base_mom = (base_prices.iloc[1] / base_prices.iloc[0] - 1).to_numpy() * 100
        df = CLASS_MAP.assign(
            weight=origin.weight, base_weight=base_weight, share=origin.share,
            base_share=base_share, mom=origin.moves[model_id], base_mom=base_mom,
            seasonal_mom=origin.moves["seasonal_mean"],
            driver=(CLASS_MAP.index_cdid.isin(origin.overrides) & (model_id != "seasonal_mean")).astype(int),
        )
        df["monthly_pp"] = df.share * df.mom
        df["now_pp"] = factor * df.monthly_pp
        df["base_pp"] = -factor * df.base_share * df.base_mom

        # Reconstruct each basket's base month, separating published-prior rounding.
        residuals = {}
        for basket, (index, yoy, _) in BASKETS.items():
            column = "delta_pp" if basket == "cpi" else f"{basket}_delta_pp"
            mask = SECTORS[basket]
            w = origin.share * mask
            b = base_share * mask
            w, b = w / w.sum(), b / b.sum()
            factor = origin.factors[basket]
            df[column] = factor * (w * origin.moves[model_id] - b * base_mom)
            previous_base = monthly.at[month - 13, index]
            prior = monthly.at[month - 1, yoy]
            if not previous_base > 0:
                raise ValueError(f"Missing prior base index for {basket} at {month}")
            index_base_mom = 100 * (monthly.at[month - 12, index] / previous_base - 1)
            chain_gap = factor * (b @ base_mom - index_base_mom)
            rounding = 100 * (monthly.at[month - 1, index] / previous_base - 1) - prior
            residuals[column] = float(chain_gap + rounding)
            target = origin.forecasts[f"{basket}_yoy"][model_id]
            if not abs(df[column].sum() + residuals[column] + prior - target) <= 1e-9:
                raise ArithmeticError(f"{basket} annual bridge does not reconcile")
            if basket == "cpi":
                df.attrs.update(chain_gap_pp=float(chain_gap), rounding_pp=float(rounding))

        row = dict.fromkeys(df.columns, 0)
        row.update(coicop="Residual", name="Chain and published precision", index_cdid="",
                   weight_cdid="", sector="", mom=np.nan, base_mom=np.nan,
                   seasonal_mom=np.nan, **residuals)
        attrs = df.attrs.copy()
        df.loc[len(df)] = row
        df.attrs.update(attrs)
        return df
