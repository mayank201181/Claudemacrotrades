"""Offline unit checks for non-FX clocks, candles and causal price links."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_sources import SYMBOLS, check_candles, clean, clock, compare, csi_hours, duration, stamp
from other_yields import extend, matching_extension, split
from other_roll import FUTURES, OHLC, archive_link, delivery_months, schedule, splice, term_history


def candles(dates, opens, closes):
    return pd.DataFrame({"open": opens, "high": np.maximum(opens, closes) + 1.,
                         "low": np.minimum(opens, closes) - 1., "close": closes,
                         "segment": "test"}, index=pd.DatetimeIndex(dates))


class ExchangeTests(unittest.TestCase):
    def test_inventory_and_clock(self):
        self.assertEqual(len(set(SYMBOLS)), 35)
        self.assertEqual(stamp("America/New_York", 17, 0)["utc_jan"], "22:00")
        self.assertEqual(stamp("America/New_York", 17, 0)["utc_jul"], "21:00")
        self.assertEqual(stamp("Asia/Tokyo", 15, 30)["utc_jan"], "06:30")
        self.assertEqual(stamp(*clock("DE10Y", "BBSSY_WT1010"))["utc_jul"], "10:00")
        self.assertEqual(stamp(*clock("DE10Y", "BundBid_1"))["utc_jul"], "15:30")

    def test_exported_ranges_and_segment_ambiguity(self):
        f = candles(pd.bdate_range("2016-01-04", periods=3), [3., 0., 7.], [2., 1., 4.])
        f["front"] = f.close
        self.assertTrue(check_candles(f).all())
        for col, bad in [("low", np.nan), ("high", .5), ("high", np.inf),
                         ("open", -1.e8), ("front", np.nan), ("segment", "break")]:
            broken = f.copy()
            broken.loc[broken.index[1], col] = bad
            with self.assertRaises(ValueError):
                check_candles(broken)

    def test_coverage_counts_stop_on_gap_or_invalid_candle(self):
        d = ["2015-01-05", "2015-01-06", "2015-01-15", "2015-01-16", "2015-01-19"]
        f = candles(d, np.arange(1., 6.), np.arange(2., 7.))
        f.loc[f.index[-1], ["low", "high"]] = np.nan
        q = duration(f, pd.Timestamp("2015-01-02"))
        self.assertEqual(q["days_from_previous_segment"], 3)
        self.assertEqual(q["calendar_days"], 15)
        self.assertEqual(q["steps_over_7d"], 1)
        self.assertEqual(q["max_calendar_step"], 9)
        self.assertEqual(q["longest_ohlc_run"], 2)
        self.assertEqual(q["longest_missing_run"], 1)

    def test_rejection_is_not_a_flat_range(self):
        f = candles(pd.bdate_range("2025-03-03", periods=5), [10., 9., 7., 8., 8.], [10., 8., 7., 8., 9.])
        f.loc[f.index[1], "high"] = 8.5  # open outside the reported high
        f.loc[f.index[2], ["low", "high"]] = 7.
        f.loc[f.index[3], "high"] = 400.
        x, stale = clean("SPX", f)
        self.assertEqual(stale, 0)
        self.assertEqual(x.high.notna().tolist(), [True, False, False, False, True])
        self.assertEqual(x.high.isna().tolist(), x.low.isna().tolist())
        np.testing.assert_array_equal(x.close, f.close)
        self.assertEqual(x.bad_range.sum(), 3)

    def test_repeated_flat_and_close_only(self):
        f = candles(pd.bdate_range("2025-01-06", periods=3), [10., 10., 10.], [10., 10., 11.])
        f.loc[f.index[1], ["low", "high"]] = 10.
        x, stale = clean("SPX", f)
        self.assertEqual((len(x), stale), (2, 1))
        f = f[["close", "segment"]]
        x, stale = clean("JP10Y", f)
        self.assertEqual((len(x), stale), (3, 0))
        self.assertTrue(x[["open", "high", "low"]].isna().all().all())

    def test_negative_prices_and_gaps(self):
        f = candles(["2020-04-20", "2020-04-21", "2020-05-11"], [-3., 1., 3.], [-4., 2., 4.])
        x, _ = clean("WTI", f)
        self.assertEqual(x.close.iloc[0], -4.)
        self.assertEqual(x.segment.tolist(), ["test_0", "test_0", "test_1"])
        self.assertTrue(x.high.notna().all())

    def test_untrusted_duplicate_date(self):
        f = candles(["2020-04-20"] * 2, [5., 5.], [5., 6.])
        with self.assertRaises(ValueError):
            clean("BRENT", f)

    def test_complete_shanghai_grid(self):
        ix = pd.date_range("2025-03-10 09:30", periods=6, freq="h")
        f = candles(ix, np.arange(6) + 10., np.arange(6) + 11.)
        self.assertTrue(csi_hours(f.drop(index=ix[3])).empty)
        self.assertEqual(csi_hours(f).iloc[0].tolist(), [10., 17., 9., 16.])
        with self.assertRaises(ValueError):
            csi_hours(pd.concat([f, f.iloc[:1]]))

    def test_clock_test_rejects_a_lag(self):
        p = pd.Series(np.random.default_rng(12).normal(size=90).cumsum() + 100,
                      index=pd.bdate_range("2025-03-10", periods=90))
        out = []
        compare(out, "test", "calendar", p, 2 * p)
        self.assertAlmostEqual(out[0]["same_day"], 1.)
        with self.assertRaises(ValueError):
            compare([], "test", "calendar", p, p.shift(-1))

    def test_tenfold_yield_would_fail_even_with_aligned_changes(self):
        p = pd.Series(np.arange(100) ** .5 + 100, index=pd.bdate_range("2025-03-10", periods=100))
        with self.assertRaisesRegex(ValueError, "units or tenor"):
            compare([], "US10Y", "par", p * 10, p, bp=True)


class YieldTests(unittest.TestCase):
    def test_spot_archives_require_equal_levels_and_dates(self):
        s = pd.Series(np.arange(100.), index=pd.bdate_range("2015-01-05", periods=100))
        pd.testing.assert_series_equal(matching_extension(s.iloc[:75], s.iloc[10:]), s)
        for bad in [s.iloc[10:] + .01, s.iloc[10:].drop(index=s.index[29]), s.iloc[20:]]:
            with self.assertRaises(ValueError):
                matching_extension(s.iloc[:75], bad)

    def test_no_curves_inside_ranges_and_separate_fixing_segments(self):
        dates = pd.bdate_range("2025-01-02", periods=20)
        base = pd.Series(85., index=dates)
        observed = candles(dates[2:12], np.full(10, 81.), np.full(10, 82.))[OHLC]
        x = split(base, [observed], "JP10Y", "MoF")
        self.assertEqual(x.segment.nunique(), 3)
        self.assertTrue(x.loc[dates[12]:, "high"].isna().all())
        self.assertTrue(x.loc[dates[2:12], "close"].eq(82.).all())
        self.assertTrue(x.loc[dates[12]:, "close"].eq(85.).all())
        with self.assertRaises(ValueError):
            split(base, [observed.drop(index=dates[7])], "JP10Y", "MoF")

    def test_cash_overlap_must_match_exactly(self):
        dates = pd.bdate_range("2025-01-02", periods=40)
        x = candles(dates, np.full(40, 81.), np.full(40, 82.))[OHLC]
        pd.testing.assert_frame_equal(extend(x.iloc[:30], x.iloc[10:]), x)
        with self.assertRaises(ValueError):
            extend(x.iloc[:30], x.iloc[10:] + .1)
        with self.assertRaises(ValueError):
            extend(x.iloc[:25], x.iloc[10:])


class LinkTests(unittest.TestCase):
    def test_transition_and_tenors(self):
        days = pd.date_range("2016-01-01", "2016-02-29")
        labels = [(str(k.date()), str(d)) for k, d in schedule("BRENT", days)]
        self.assertEqual(labels, [("2016-01-14", "2016-03"), ("2016-01-29", "2016-04"),
                                  ("2016-02-29", "2016-05")])
        for symbol in FUTURES:
            cutoffs = [d for d, _ in schedule(symbol, pd.date_range("2000-01-01", "2026-12-25"))]
            self.assertEqual(cutoffs, sorted(set(cutoffs)))
            self.assertTrue(all(d.weekday() < 5 for d in cutoffs))

    def test_contemporaneous_curve_and_sign(self):
        t = pd.Timestamp("2020-04-21")
        f = candles(["2020-04-20", t, "2020-04-22"], [1., 8., 14.], [-4., 10., 17.])
        pair = pd.DataFrame({"f1": [10.], "f2": [12.]}, index=[t])
        x, rows = splice("WTI", f, pair=pair)
        self.assertEqual(rows[0]["link"], "EIA F1/F2")
        np.testing.assert_allclose(x.close, [-4., 10., 15.])
        np.testing.assert_allclose(x[OHLC].iloc[-1].values, f[OHLC].iloc[-1].values - 2.)
        np.testing.assert_allclose(x.front, f.close)
        prior, _ = splice("WTI", f.iloc[:-1], pair=pair)
        pd.testing.assert_frame_equal(prior, x.iloc[:-1])

    def test_gap_fallback_never_fetches_another_date(self):
        f = candles(["2020-04-21", "2020-04-22"], [8., 14.], [10., 17.])
        for date, front in [("2020-04-22", 10.), ("2020-04-21", 9.)]:
            pair = pd.DataFrame({"f1": [front], "f2": [12.]}, index=pd.to_datetime([date]))
            x, rows = splice("WTI", f, pair=pair)
            self.assertEqual(rows[0]["link"], "opening gap")
            self.assertEqual(x.open.iloc[-1], x.close.iloc[0])
            self.assertEqual(x.close.iloc[-1], 13.)
        f.loc[f.index[-1], "open"] = np.nan
        with self.assertRaises(ValueError):
            splice("WTI", f)

    def test_archive_requires_correct_delivery_and_settlement(self):
        t = pd.Timestamp("2014-01-16")
        pair = pd.DataFrame({"CARRY_CONTRACT": [20140200], "CARRY": [90.],
                             "PRICE_CONTRACT": [20140300], "PRICE": [89.],
                             "FORWARD_CONTRACT": [20140400], "FORWARD": [87.]}, index=[t])
        month = pd.Period("2014-03")
        self.assertEqual(archive_link("BRENT", pair, t, month, 90.)[0], -1.)
        self.assertIsNone(archive_link("BRENT", pair, t, month, 90.5))
        self.assertIsNone(archive_link("BRENT", pair, t, month - 1, 90.))

    def test_term_history_uses_the_calendar_pair(self):
        ix = pd.DatetimeIndex(["2016-01-14", "2016-01-15", "2016-01-29", "2016-02-01"])
        self.assertEqual(list(delivery_months("BRENT", ix).astype(str)),
                         ["2016-02", "2016-03", "2016-03", "2016-04"])
        f = candles(ix, [70., 80., 82., 84.], [71., 81., 83., 85.])
        pair = pd.DataFrame({"CARRY_CONTRACT": 20160200, "CARRY": 71.,
                             "PRICE_CONTRACT": 20160300, "PRICE": 81.,
                             "FORWARD_CONTRACT": 20160400, "FORWARD": 84.}, index=ix)
        out = term_history("BRENT", f, pair, {})
        self.assertEqual(list(out.index), list(ix[:2]))
        self.assertEqual(out.second.tolist(), [81., 84.])

    def test_no_filling_between_eia_and_current(self):
        ix = pd.bdate_range("2026-12-21", periods=4)
        f = candles(ix, [70., 80., 82., 84.], [71., 81., 83., 85.])
        pair = pd.DataFrame({"f1": [66.], "f2": [68.]}, index=ix[:1])
        out = term_history("WTI", f, pair, {"2027-03": f.iloc[2:]})
        self.assertEqual(list(out.index), [ix[0], ix[2], ix[3]])
        self.assertEqual(list(out.front), [66., 83., 85.])

    def test_yahoo_dated_prior_settlement(self):
        f = candles(["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"],
                    [80., 83., 84., 84.], [81., 84., 85., 83.])
        leg = f.copy()
        leg.loc[leg.index[0], "close"] = 82.
        x, rows = splice("BRENT", f, dated={"2027-02": leg})
        self.assertEqual(rows[0]["incoming_ohlc_matches_of_3"], 3)
        np.testing.assert_allclose(x.close, [81., 83., 84., 82.])
        leg.loc[leg.index[1], "close"] -= .5
        with self.assertRaises(ValueError):
            splice("BRENT", f, dated={"2027-02": leg})


if __name__ == "__main__":
    unittest.main()
