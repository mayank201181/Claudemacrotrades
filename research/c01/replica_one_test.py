"""Run directly or via unittest. All CSVs are generated in a temporary directory.

The fixture calendar terminates in March 2015. These tests accept no data path
and never read an existing input panel, grid, result file, or production module.
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from . import replica_one as r
else:
    import replica_one as r


DATES = pd.bdate_range(end="2015-03-20", periods=400)


def prices(start, n):
    dates = DATES[-n:]
    close = start + np.arange(n, dtype=float)
    return pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "open": close - 1, "high": close + 1, "low": close - 1, "close": close,
        "cut_utc": dates.strftime("%Y-%m-%dT22:00:00Z"),
    })


def fixture(root):
    bars = root / "bars"
    bars.mkdir()
    (root / "inventory.csv").write_text(
        "asset,asset_class,has_cot,cost_quote,fallback_atr\n"
        "EURUSD,FX,1,0.25,0.04\nUSDJPY,FX,0,,0.04\n"
        "AAA,Equities,0,,0.06\nBBB,Equities,0,,0.06\n"
        "RATE,Rates,0,,0.06\nCO,Commodities,0,,0.06\nABSENT,FX,0,,0.04\n"
    )
    for asset, initial, size in [
        ("EURUSD", 5, 400), ("USDJPY", -600, 300), ("AAA", 500, 390),
        ("BBB", 100, 300), ("RATE", -1000, 360), ("CO", 1, 350),
    ]:
        f = prices(initial, size)
        if asset == "BBB":
            f[["open", "low", "high"]] = np.nan
        if asset == "CO":
            f.loc[270:, "date"] = (
                pd.to_datetime(f.loc[270:, "date"]) + pd.Timedelta(days=14)
            ).dt.strftime("%Y-%m-%d")
        f.to_csv(bars / f"{asset}.csv", index=False)
    for name in ["growth_us", "growth_oecd", "inflation", "fed"]:
        (root / f"{name}.csv").write_text(
            "reference,release,available_utc,value\n"
            "2014-10-01,2014-12-01,2014-12-01T00:00:00Z,1\n"
            "2014-11-01,2014-12-31,2014-12-31T23:00:00Z,0\n"
            "2014-12-01,2015-01-31,2015-01-31T12:00:00Z,-2\n"
        )
    for name in ["DXY", "VIX"]:
        f = prices(10, 400)[["date", "close", "cut_utc"]]
        f.rename(columns={"cut_utc": "available_utc"}).to_csv(root / f"{name}.csv", index=False)
    (root / "rates.csv").write_text(
        "currency,decision_date,effective_date,available_utc,rate,quality\n"
        "EUR,2013-01-01,2013-01-01,2013-01-01T22:00:00Z,4,q\n"
        "USD,2013-01-01,2013-01-01,2013-01-01T22:00:00Z,3,q\n"
        "EUR,2015-02-02,2015-02-02,2015-02-02T22:00:00Z,,q\n"
    )
    w = pd.date_range("2010-01-01", "2015-03-20", freq="W-FRI")
    pd.DataFrame({
        "asset": "EURUSD", "report_date": w - pd.Timedelta(days=3),
        "release_date": w, "week_end": w, "net": np.arange(len(w)) % 4,
        "contract": "XYZ", "orientation": -1, "quality": "test",
    }).to_csv(root / "positions.csv", index=False)


def requests(root):
    keys = []
    for asset, cls in [
        ("EURUSD", "FX"), ("USDJPY", "FX"), ("@FX", "FX"), ("RATE", "Rates"),
        ("@Equities", "Equities"), ("BBB", "Equities"), ("CO", "Commodities"), ("ABSENT", "FX"),
    ]:
        for v in ["ts21", "rev5", "M0", "M1", "M2", "carry", "follow", "fade"]:
            for h in [5, 20, 60]:
                for reg, bucket in [("all", "all"), ("dollar", "up"),
                                    ("quad_us", "down_down"), ("fed", "hold")]:
                    cell = f"{asset}|{v}|{h}|{reg}|{bucket}"
                    keys.append([cell, asset, cls, "synthetic", v, h, reg, bucket])
    columns = "cell asset asset_class family variant h regime bucket".split()
    pd.DataFrame(keys, columns=columns).to_csv(root / "keys.csv", index=False)
    return len(keys)


class ReplicaTests(unittest.TestCase):
    def test_csvs(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            fixture(root)
            n_keys = requests(root)
            for split in ("is", "validation"):
                with self.subTest(split=split):
                    out = root / f"{split}.csv"
                    r.run(root, root / "keys.csv", split, out)
                    result = pd.read_csv(out)
                    self.assertEqual(len(result), n_keys)
                    self.assertEqual(tuple(result.columns), r.COLUMNS)
                    self.check_estimates(result.set_index("cell"), split)

    def check_estimates(self, results, split):
        def get(a, v="ts21", h=5, g="all", bucket="all"):
            return results.loc[f"{a}|{v}|{h}|{g}|{bucket}"]

        for asset in ("BBB", "ABSENT", "CO"):
            self.assertEqual(get(asset).n, 0)
            self.assertEqual(get(asset).members, 0)
            self.assertTrue(get(asset).iloc[2:].isna().all())
        e = get("EURUSD")
        self.assertAlmostEqual(e.atr_mean, 2.375)
        self.assertAlmostEqual(e.ev_gross, 5 / 3)
        self.assertAlmostEqual(e.ev_net, 4.75 / 3)
        self.assertEqual(e.unit_hit, 1)
        self.assertEqual(e.atr_hit, 1)
        self.assertEqual((e.delta_atr, e.delta_unit, e.delta_ev), (0, 0, 0))
        self.assertAlmostEqual(get("EURUSD", "rev5").ev_net, -3.25 / 3)
        self.assertAlmostEqual(get("EURUSD", "rev5").atr_mean, -5.25 / 2)
        self.assertEqual(get("EURUSD", "rev5").atr_hit, 0)
        self.assertEqual(get("EURUSD", "M0").n, e.n)
        self.assertEqual(get("EURUSD", "M1").n, 0)
        self.assertEqual(get("EURUSD", "M2").n, 0)
        self.assertGreater(get("EURUSD", "follow").n, 0)
        self.assertEqual(get("EURUSD", "fade").n, 0)
        self.assertEqual(get("EURUSD", g="dollar", bucket="up").n, e.n)
        self.assertEqual(get("@Equities").members, 1)
        self.assertAlmostEqual(get("RATE").unit_mean, 4.88)
        for h in (5, 20, 60):
            count = ((DATES < "2015-01-01").sum() - 268 if split == "is"
                     else (DATES >= "2015-01-01").sum())
            self.assertEqual(get("EURUSD", h=h).n, max(0, count - h))
        if split == "is":
            self.assertEqual(get("EURUSD", "carry").n, e.n)
            self.assertEqual(get("@FX").members, 1)
        else:
            self.assertEqual(get("@FX").members, 2)
            self.assertEqual(get("EURUSD", "carry").n,
                             ((DATES >= "2015-01-01") & (DATES < "2015-02-02")).sum())
            self.assertEqual(get("EURUSD", g="fed", bucket="hold").n,
                             ((DATES >= "2015-01-01") & (DATES < "2015-01-31")).sum())
            self.assertAlmostEqual(get("@FX").atr_mean, (4.75 + 4.92) / 4)
            self.assertEqual(get("@FX", "M0").members, 1)  # No IS fit for USDJPY.
            self.assertEqual(get("@FX", "carry").members, 1)
            self.assertGreater(get("USDJPY").unit_mean, 0)  # Negative entry open.

    def test_sma_ties_and_state_directions(self):
        tied = r.sma_sign(np.array([1e5 + 4e-8, 1e5 + 1e-5, 0., 1.]),
                          np.array([1e5, 1e5, -.99e-12, 2.]))
        np.testing.assert_array_equal(tied, [0, 1, 0, -1])
        for sign in (1, -1):
            c = sign * np.arange(100.)
            c[-2] = c[-3] - sign * 3
            c[-1] = c[-7] - sign * 5
            v = r.technicals(c, c - 1, c + 1, np.zeros(len(c)))
            self.assertEqual(v["M2"][-1], sign)
            self.assertEqual(v["M1"][-2], sign)
            self.assertEqual(v["M0"][-3], sign)

    def test_atr_rank_and_market_resets(self):
        d = r.days(["2014-01-01", "2014-01-08", "2014-01-16"])
        np.testing.assert_array_equal(r.segments(d), [1, 1, 2])
        c = np.arange(600.)
        c[300:] += 5000
        seg = (c > 300).astype(int)
        atr, tier = r.wilder(c + 1, c - 1, c, seg)
        np.testing.assert_array_equal(np.flatnonzero(tier), np.r_[268:300, 568:600])
        self.assertTrue((tier[tier > 0] == 2).all())
        self.assertTrue((atr[np.isfinite(atr)] == 2).all())
        dates = pd.bdate_range("2010-01-01", periods=600)
        dates = dates.where(np.arange(600) < 300, dates + pd.Timedelta(days=14))
        f = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "close": c,
                          "available_utc": dates.strftime("%Y-%m-%dT22:00:00Z")})
        for name, n in (("DXY", 63), ("VIX", 251)):
            events = r.from_publications(f, name)
            np.testing.assert_array_equal(np.flatnonzero(np.isfinite(events.value)),
                                          np.r_[n:300, 300 + n:600])

    def test_monthly_availability_and_age(self):
        f = pd.DataFrame({
            "reference": ["2014-10-01", "2015-03-01"],
            "release": ["2014-12-01", "2015-05-01"],
            "available_utc": ["2014-11-30T23:00:00Z", "2015-05-01T09:00:00Z"],
            "value": [1., np.nan],
        })
        e = r.from_publications(f, "growth_oecd")
        cut = r.times(["2014-11-30T22:59:59Z", "2014-11-30T23:00:00Z",
                       "2015-02-08T01:00:00Z", "2015-02-09T01:00:00Z", "2015-05-01T09:00:00Z"])
        np.testing.assert_allclose(e.at(cut, r.days(cut)), [np.nan, 1., 1., np.nan, np.nan])

    def test_positioning_delay_gap_and_staleness(self):
        w = pd.date_range("2006-01-01", periods=325, freq="W-FRI")
        reports = pd.DataFrame({
            "report_date": (w - pd.Timedelta(days=3)).strftime("%Y-%m-%d"),
            "release_date": w.strftime("%Y-%m-%d"), "week_end": w.strftime("%Y-%m-%d"),
            "net": np.arange(len(w)), "orientation": -1,
        })
        reports.loc[154, "release_date"] = reports.loc[155, "release_date"]
        events = r.positioning(reports.drop(158))
        dt = r.days([w[i] + pd.Timedelta(days=n) for i, n in
                     ((155, 0), (155, 1), (157, 11), (157, 12), (159, 1), (314, 1))])
        sample = events.at(dt, dt)
        np.testing.assert_array_equal(np.isfinite(sample), [False, True, True, False, False, True])
        self.assertAlmostEqual(sample[1], -77.5 / np.std(np.arange(156), ddof=1))

    def test_stop_overshoot_and_orientation(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            fixture(root)
            src = r.Sources(root)
            f = prices(5, 400).iloc[:274].copy()  # Sole eligible t is 268.
            f.loc[269:273, "close"] = [266., 269., 270., 279., 280.]
            f.loc[269:273, "open"] = [273., 266., 269., 270., 279.]
            for final in (280., 262.):
                f.loc[273, "close"] = final
                f["high"] = np.maximum(f["close"], f["open"]) + 1
                f["low"] = np.minimum(f["close"], f["open"]) - 1
                f.loc[:268, "low"] = f.loc[:268, "open"]
                h = r.Horizon(r.Bars(src, "EURUSD", f), 5, "is")
                np.testing.assert_array_equal(h.t, [268])
                if final == 280.:
                    expected = [6.75 / 2, 675 / 273, -7 / 3, -7.25 / 3]
                else:
                    self.assertEqual(h.bars.orientation("M0", 5, h.t), -1)
                    expected = [10.75 / 2, 1075 / 273, -6 / 3, -6.25 / 3]
                np.testing.assert_allclose(h.trade("M0").data, [expected], rtol=0, atol=1e-12)
            f.loc[269, "open"] = 0.
            self.assertFalse(len(r.Horizon(r.Bars(src, "EURUSD", f), 5, "is").t))

    def test_equal_asset_percentiles(self):
        # Midpoints normalized for the values 0, 4 and 10 are 0, 2/5 and 1.
        row = r.summary([(np.array([[0.] * 4, [4.] * 4]), np.ones(4)),
                         (np.array([[10.] * 4]), -np.ones(4))])
        expected = [3, 2, 6, 5, .75, .5, 9.5, 6, 5, .75, .5, 9.5, 6, 6, 6, 6, 6]
        np.testing.assert_allclose(row, expected, rtol=0, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
