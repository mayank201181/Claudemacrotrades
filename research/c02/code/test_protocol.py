"""Deterministic tests on fabricated levels. These tests do not read release data."""
import math
import unittest

import numpy as np
import pandas as pd

import cpi
import labour
import metrics
import paye
from drivers import CAP, collection


def synthetic(rng, dates, columns):
    a = rng.uniform(-.6, .9, (len(dates), len(columns)))
    return pd.DataFrame(100 + np.cumsum(a, axis=0), index=dates, columns=columns)


def inputs():
    rng = np.random.default_rng(4097152)
    dates = pd.period_range("1990-01", "2027-04", freq="M")
    aux = "L7FQ KYHJ KYHK KYHN KYHO L7AQ CZMP".split()
    mm = synthetic(rng, dates, cpi.INDEX + [x for v in cpi.BASKETS.values() for x in v] + aux)
    w = synthetic(rng, range(2007, 2028), cpi.WEIGHT + "L8BJ L8BK L8BL L85Z L863".split())
    w.loc[:, cpi.WEIGHT] = 1000*w[cpi.WEIGHT].div(w[cpi.WEIGHT].sum(axis=1), axis=0)
    for i, div in enumerate(cpi.DIVISIONS, 1):
        ids = cpi.CLASS_MAP.loc[cpi.CLASS_MAP.coicop.str.startswith(f"{i:02d}"), "weight_cdid"]
        w[div] = w[list(ids)].sum(axis=1)
    for sector, code in [("goods", "ICVH"), ("services", "ICVI"), ("core", "A9FU")]:
        w[code] = w[cpi.CLASS_MAP.loc[cpi.SECTORS[sector], "weight_cdid"].tolist()].sum(axis=1)
    fuel = synthetic(rng, pd.date_range("2008-01-07", "2027-01-01", freq="W-MON"), ["petrol", "diesel"])
    lms = synthetic(rng, dates, "KAI7 KAI8 KAI9 KAJ2 KAJ3 KAJ4 KAJ5 K5DO K5DU K5DX K5E2 MGSC MGRZ S2PN S2PO AP2Y".split())
    cal = {k: pd.Series(rng.normal(4, 1, len(dates)), index=dates) for k in ("claimant", "lfs")}
    return mm, w, fuel, lms, cal


def origins():
    times = pd.period_range("2010-01", "2026-11", freq="M")
    chosen = np.random.default_rng(4097152).choice(times, size=35, replace=False)
    fixed = "2016-02 2017-03 2022-10 2023-08 2023-11 2023-12 2024-01 2025-02 2026-11".split()
    return sorted(set(chosen) | {pd.Period(d) for d in fixed})


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mm, cls.w, cls.fuel, cls.lms, cls.cal = inputs()

    def test_cpi_aggregation_and_information_cut(self):
        model = cpi.CPI(self.mm, self.w, self.fuel)
        for t in origins():
            year = t.year - int(t.month <= 2)
            restricted = cpi.CPI(self.mm.loc[:t-1], self.w.loc[:year], self.fuel.loc[:t.end_time])
            predicted = model.forecasts(t)
            self.assertEqual(predicted, restricted.forecasts(t))
            px = self.mm[cpi.INDEX]
            weights = self.w.loc[year, cpi.WEIGHT].values * px.loc[t-1].values / px.loc[f"{year}-01"].values
            seasonal = np.mean([100*(px.loc[t-12*j].values / px.loc[t-12*j-1].values - 1)
                                for j in range(1, 16)], axis=0)
            for basket, (code, _, _) in cpi.BASKETS.items():
                mom = np.average(seasonal, weights=weights * cpi.SECTORS[basket])
                yoy = (100 + mom)*self.mm.at[t-1, code] / self.mm.at[t-12, code] - 100
                self.assertAlmostEqual(predicted[basket + "_mom"]["seasonal_mean"], mom, places=9)
                self.assertAlmostEqual(predicted[basket + "_yoy"]["seasonal_mean"], yoy, places=9)
            for variant in ("seasonal_mean", "drivers", "drivers_trend"):
                parts = model.components(t, variant)
                for basket, (_, code, _) in cpi.BASKETS.items():
                    column = ("" if basket == "cpi" else basket + "_") + "delta_pp"
                    delta = predicted[basket + "_yoy"][variant] - self.mm.at[t-1, code]
                    self.assertAlmostEqual(parts[column].sum(), delta, places=9)

    def test_policy_dates(self):
        model = cpi.CPI(self.mm, self.w, self.fuel)
        for key, (new, old) in CAP.items():
            info = model.diagnostics(pd.Period(key))
            self.assertAlmostEqual(info["energy"]["class_mom"], 100*(new/old - 1))
        t = pd.Period("2026-11")
        self.assertEqual(str(collection(t)), "2026-11-17")
        diag = model.diagnostics(t)
        self.assertEqual(diag["fuel"]["quote"], "2026-11-16")
        self.assertEqual(diag["fuel"]["prior_quote"], "2026-10-12")
        self.assertEqual(diag["energy"]["class_mom"], 0.0)
        self.assertLessEqual(diag["tobacco"]["current_impulse_pp"], 2*diag["tobacco"]["total_impulse_pp"]/3)
        bad = self.w.copy()
        bad.at[2026, "CHZR"] = 1e9
        with self.assertRaises(ValueError):
            cpi.CPI(self.mm, bad, self.fuel).forecasts(t)

    def test_labour_cutoffs_and_overlap(self):
        lms = self.lms
        for t in origins():
            base = labour.forecasts(lms, t, self.cal)
            crops = {k: v.loc[:t-1] for k, v in self.cal.items()}
            alt = lms.loc[:t-1].copy()
            for name, col, rates in [("awe_whole", "KAI7", "KAI8"), ("awe_private", "KAJ2", "KAJ3")]:
                wage = base[name + "_1m"]["pay_bridge"]
                total = sum(lms.at[t-j-12, col] * (lms.at[t-j, rates] if j else wage) for j in range(3))
                self.assertAlmostEqual(total / lms.loc[t-14:t-12, col].sum(),
                                       base[name + "_3m"]["pay_bridge"], places=9)
            stocks = ["MGSC", "MGRZ", "S2PN", "S2PO"]
            alt.loc[t-1:, stocks] = np.nan
            self.assertEqual(base, labour.forecasts(alt, t, crops))
            alt.loc[t-2:, stocks] = np.nan
            alt.loc[t-1:, "AP2Y"] = np.nan
            altered = labour.forecasts(alt.loc[:t-2], t, {"claimant": crops["claimant"]})
            self.assertEqual(altered["claimant_change"], base["claimant_change"])
            bridge = labour.bridge(lms, t, self.cal)
            self.assertAlmostEqual(bridge["unemployment"]["vacancy_3m"], lms.at[t-1, "AP2Y"]-lms.at[t-4, "AP2Y"])
            self.assertAlmostEqual(bridge["claimant_change"]["vacancy_3m"], lms.at[t-2, "AP2Y"]-lms.at[t-5, "AP2Y"])

    def test_payroll_delay_and_noise(self):
        dates = pd.period_range("2018-01", "2027-01", freq="M")
        rng = np.random.default_rng(501)
        parts = synthetic(rng, dates, list("ABCDEFGHIJ"))
        flash = pd.Series(rng.normal(size=len(dates)), index=dates)
        rev = flash * .7
        second = flash.shift(1) + rev
        def panel(t=None):
            return paye.Panel(flash.loc[:t], second.loc[:t], rev.loc[:t], flash.loc[:t],
                              parts.loc[:t].sum(axis=1), parts.loc[:t])
        t = dates[-4]
        original = paye.forecasts(panel(), t)
        self.assertEqual(original, paye.forecasts(panel(t-1), t))
        g = sum(np.median(parts.loc[t-7:t-2, key]) for key in parts)
        b = rev.loc[t-6:t-1].sum() / 8
        self.assertAlmostEqual(original["paye_flash"]["RG6F"], g-b)
        self.assertAlmostEqual(original["paye_revision"]["RSH"], .5*(b+g-flash[t-1]))
        parts.loc[t-1:] = 1e7
        rev.loc[t:] = 1e7
        for key in ("paye_flash", "paye_revision"):
            self.assertEqual(original[key], paye.forecasts(panel(), t)[key])

    def test_calendar_hac_and_baselines(self):
        dates = pd.period_range("2000-01", periods=30, freq="M").delete([5, 6, 7, 17])
        x = np.arange(len(dates), dtype=float)
        a, b = np.sin(x), np.cos(x/2)
        z = b**2-a**2
        s = z-z.mean()
        v = 0
        for x1, u in zip(dates, s):
            for x2, v2 in zip(dates, s):
                v += u*v2*max(0., 1-abs(x1.ordinal-x2.ordinal)/4)
        self.assertAlmostEqual(metrics.dm(dates, a, b)[0], z.mean()*math.sqrt(len(z)*(len(z)-1)/v))
        t = dates[-1]+1
        hist = pd.Series(a, index=dates)
        pred, _ = metrics.benchmarks(hist, t, ["rw", "ar1", "seasonal_rw"])
        pairs = [(1, hist[m-1], hist[m]) for m in dates if m-1 in dates]
        xy = np.asarray(pairs)
        beta = np.linalg.lstsq(xy[:, :2], xy[:, 2], rcond=None)[0]
        self.assertAlmostEqual(pred["ar1"], beta[0] + beta[1]*a[-1])
        with self.assertRaises(ValueError):
            metrics.benchmarks(hist, t-1, ["rw"])
        np.testing.assert_allclose(metrics.bh([.02, .05, .001, np.nan]), [.04, 1/15, .004, 1])
        self.assertEqual(metrics.width(np.arange(1, 61)), 42)


if __name__ == "__main__":
    print(f"Synthetic calendar checks across {len(origins())} origins")
    unittest.main()
