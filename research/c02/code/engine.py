"""Forecast at one dated origin at a time. No ex-post model selection."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import cpi
import inputs
import labour
import metrics
import paye
import regular

PAY = ("awe_whole", "awe_private")
LU = ("MGSC", "MGRZ", "S2PO", "S2PN")
LMS_COLS = list(LU) + "AP2Y MGSX S2PU KAC3 KAI7 KAI8 KAI9 KAJ2 KAJ3 KAJ4 KAJ5 K5DO K5DU K5DX K5E2".split()


class Study:
    def __init__(self, cache: Path, offline: bool):
        self.cache = cache
        self.saved = {}
        paths = inputs.obtain(cache, offline)
        self.registry = pd.read_csv(inputs.ROOT / "candidates.csv")
        self.models = self.registry.groupby("target", sort=False).model.agg(list).to_dict()
        if self.registry.duplicated(["target", "model"]).any():
            raise ValueError("Duplicate registrations")
        self.live = {r.target: pd.Period(r.reference_end, "M") for r in self.registry.itertuples()}
        lms, mm, weights, fuel, self.events = inputs.base_data(paths)
        self.lms = lms.loc[:, LMS_COLS]
        self.older = regular.official_lms(cache)
        dashboard = regular.read_private(cache)
        self.private_archive = regular.read_boe_private(cache)
        self.firsts = {"awe_whole": regular.read_regular(cache),
                       "awe_private": dashboard.combine_first(self.private_archive).sort_index()}
        self.cpi = cpi.CPI(mm, weights, fuel)
        self.rti = paye.read_paye(cache)
        self.actuals = {**labour.targets(self.lms, self.events), **self.cpi.targets(), **paye.targets(self.rti)}
        for key, first in self.firsts.items():
            base = self.actuals[key + "_3m"]
            self.actuals[key + "_latest"] = base
            self.actuals[key + "_3m"] = first.combine_first(base).sort_index()
        if set(self.actuals) != set(self.models):
            raise ValueError("Targets and the grid differ")
        for k, s in self.actuals.items():
            if not s.index.is_unique or not s.index.is_monotonic_increasing or s.isna().any():
                raise ValueError(f"Bad target index or values for {k}")
            if s.index.max() != self.live[k] - 1:
                raise ValueError(f"Endpoint mismatch for {k}")

    def _labour(self, t, claims):
        # A single release contains claims ending one month AFTER pay and LFS.
        # t is the reference END of the particular target, not the release month.
        release = t + (1 if claims else 2)
        prev = release - 1
        last_lms = prev - 2
        x = self.lms.loc[:last_lms].copy()
        if prev in self.older:
            older = self.older[prev]
            for code in ("MGSC", "MGRZ", "KAI9"):
                x[code] = older[code].reindex(x.index)
        # End-dated E and U must stop one month earlier in the raw centre-dated file.
        x.loc[last_lms:, list(LU)] = np.nan
        x.loc[:, "KAJ4"] = self.actuals["awe_private_3m"].reindex(x.index)
        x.loc[:, "KAI9"] = self.actuals["awe_whole_3m"].reindex(x.index)
        series = "claimant" if claims else "lfs"
        # The claim-only pathway never tries to predict same-reference-month pay.
        events = {series: self.events[series].loc[:t - 1]}
        return labour.bridge(x, t, events)

    def _forecasts(self, t):
        """Do not read actuals at t, including in months shared with other releases."""
        if t in self.saved:
            return self.saved[t]
        result = {}
        if t <= self.live["awe_whole_3m"]:
            detail = self._labour(t, claims=False)
            for key in PAY:
                wage = detail[key]
                result[key + "_1m"] = {"pay_bridge": wage["forecast_1m"]}
                result[key + "_3m"] = {"pay_bridge": wage["forecast_3m"], "pay_carry": wage["pay_carry"]}
                result[key + "_latest"] = dict(result[key + "_3m"])
            result["unemployment"] = {"lf_flows": detail["unemployment"]["forecast"]}
        if t <= self.live["claimant_change"]:
            result["claimant_change"] = {"claim_flows": self._labour(t, claims=True)["claimant_change"]["forecast"]}
        if t >= pd.Period("2016-01"):
            result.update(paye.forecasts(self.rti, t))
        result.update(self.cpi.forecasts(t))
        self.saved[t] = result
        return result

    def _rows(self, t, live=False):
        # One model call per target/reference. Outcomes are joined after forecasting.
        points = self._forecasts(t)
        for target, names in self.models.items():
            if (live and t != self.live[target]) or (not live and t >= self.live[target]):
                continue
            if target == "paye_revised_proxy" and t < pd.Period("2016-01"):
                continue
            series = self.actuals[target]
            if (not live and t not in series.index) or t - 1 not in series.index:
                if target in metrics.THIN and not live:
                    continue
                raise ValueError(f"Incomplete {target} at {t}")
            past = series.loc[:t - 1]
            naive, fallback = metrics.benchmarks(past, t, names)
            if set(naive) & set(points[target]):
                raise ValueError("Duplicate forecast ID")
            all_points = {**points[target], **naive}
            if set(all_points) != set(names):
                raise ValueError(f"Unregistered forecast for {target} {t}")
            a = metrics.NA if live else float(series[t])
            for model in names:
                value = float(all_points[model])
                if not np.isfinite(value) and not (target in metrics.THIN and model == "seasonal_rw" and not live):
                    raise ValueError(f"Invalid forecast for {target}, {model}, {t}")
                yield dict(origin=t, target=target, model=model, forecast=value,
                           actual=a, previous=float(past.iloc[-1]), error=value-a,
                           ar_fallback=int(model == "ar1" and fallback))

    def evaluate(self, start, end):
        rows = []
        for t in pd.period_range(start, end, freq="M"):
            rows.extend(self._rows(t))
        return pd.DataFrame(rows)

    def current(self):
        rows = []
        for t in sorted(set(self.live.values())):
            rows.extend(self._rows(t, live=True))
        data = pd.DataFrame(rows)
        if len(data) != len(self.registry):
            raise ValueError("Missing current forecasts")
        return data

    def revisions(self):
        """Development only. Realised level and change gaps, never predictors."""
        stats = labour.vintage(self.lms, self.events, self.firsts["awe_whole"])
        dev = pd.period_range(metrics.START, metrics.TEST - 1, freq="M")
        for k in ("cpi_yoy", "core_yoy"):
            diff = self.actuals[k].reindex(dev) - self.events[k].reindex(dev)
            if diff.isna().any():
                raise ValueError(f"Missing {k} development print")
            stats[k] = dict(n=len(diff), bias=diff.mean(), rmse=float(np.sqrt((diff**2).mean())),
                            mae=diff.abs().mean(), sd=diff.std(ddof=0))
        return stats
