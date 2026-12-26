"""Synthetic input and clock invariants. Run with python research/c28/code/factor_test.py."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from factor_data import clean, lagged, pair_carry
from factor_iv import boe, compare, yahoo


class FactorTests(unittest.TestCase):
    def test_before_open(self):
        # Friday -> Monday, weekend omitted, Monday -> Tuesday. No backfill.
        q = pd.Series([.16, .18, .15, .19], index=pd.date_range("2016-04-08", periods=4))
        one = lagged(q, 1)
        self.assertEqual(list(one.index), list(pd.to_datetime(["2016-04-11", "2016-04-12"])))
        self.assertEqual(list(one), [.16, .19])
        self.assertTrue(pd.isna(one.asof("2016-04-08")))
        self.assertEqual(one.asof("2016-04-11"), .16)
        self.assertEqual(lagged(q, 5).index[0], pd.Timestamp("2016-04-15"))

    def test_window_end(self):
        dates = pd.to_datetime(["2026-12-23", "2026-12-24", "2026-12-25"])
        q = lagged(pd.Series([2., 3., 7.], index=dates), 1)
        self.assertEqual(q.index.tolist(), [pd.Timestamp("2026-12-24")])
        self.assertEqual(q.iloc[0], 2.)

    def test_sign_units_and_common_day(self):
        dates = pd.bdate_range("2013-04-01", periods=3)
        r = {"AAA": pd.Series([4., 6., 5.], dates),
             "BBB": pd.Series([1., 9.], dates[[0, 2]])}
        q = pair_carry(r, "AAABBB")
        np.testing.assert_allclose(q, [.03, -.04])
        np.testing.assert_allclose(q, -pair_carry(r, "BBBAAA"))
        self.assertEqual(q.index.tolist(), [pd.Timestamp("2013-04-08"), pd.Timestamp("2013-04-10")])

    def test_reject_bad_sources(self):
        d = pd.date_range("2008-08-01", periods=2)
        for dates in (d[::-1], d[[0, 0]], d.tz_localize("UTC"), d + pd.Timedelta(hours=1)):
            with self.assertRaises(ValueError):
                clean(pd.Series([0, 2], index=dates), "bad clock")
        for x in (np.nan, np.inf, -np.inf):
            with self.assertRaises(ValueError):
                clean(pd.Series([0, x], index=d), "not finite")

    def test_shift_detection(self):
        a = pd.Series([1, 3, 2, 4, 5, 3, 1, 3, 5, 2, 6, 3], pd.bdate_range("2012-01-02", periods=12))
        audit = []
        self.assertTrue(compare(a, a, "a", "b", .01, audit, 10).empty)
        self.assertEqual(audit[0]["within"], len(a))
        # Tolerance deliberately generous so the time-shift check must do the work.
        with self.assertRaises(ValueError):
            compare(a, a.shift(1), "a", "b", 100, [], 10)

    def test_yahoo_exchange_date_and_flat_backcast(self):
        # A UTC timestamp just after midnight still belongs to the previous NY day.
        meta = {"instrumentType": "INDEX", "symbol": "^VXUNG", "longName": "CBOE mock",
                "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"}
        stamps = pd.date_range("2018-01-10 01:00:00", periods=3, tz="UTC")
        q = {"meta": meta, "timestamp": [int(t.timestamp()) for t in stamps],
             "indicators": {"quote": [{"close": [3., 4., 5.], "high": [3., 4., 5.],
                                      "low": [3., 2., 5.]}]}}
        raw = {"y_VXUNG.json": json.dumps({"chart": {"result": [q]}})}
        x = yahoo(raw, "VXUNG", intraday_start=True)
        self.assertEqual(x.index[0], pd.Timestamp("2018-01-10"))
        self.assertEqual(list(x), [4., 5.])
        with self.assertRaises(ValueError):
            yahoo({"y_MOVE.json": raw["y_VXUNG.json"]}, "MOVE")

    def test_separate_tenors_and_columns(self):
        date = pd.Timestamp("2017-01-03")
        six = [None, None, ("Six-month sterling-US dollar",), None, ("Date", "Risk reversal",
               "Implied volatility"), (date, -2., 8.)]
        check = [None] * 8 + [(date, 8., -2.)]
        check[3], check[7] = six[2], ("Date", "Implied volatility (right-hand scale)")
        three = [None, None, ("Three-month implied volatilities",), None,
                 ("Date", "Sterling-US dollar", "Sterling-euro", "US dollar-euro"),
                 (date, 6., 5., 7.)]
        with patch("factor_iv.boe_chart", side_effect=[six, check, three]), patch("factor_iv.compare"):
            inputs = boe({}, [])
        self.assertEqual({s: x.iloc[0] for s, x in inputs.items()},
                         {"GBPUSD": 8., "GBPUSD3M": 6., "EURGBP": 5., "EURUSD3M": 7.})


if __name__ == "__main__":
    unittest.main()
