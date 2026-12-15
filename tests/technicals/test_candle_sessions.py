"""Test source/calendar edge cases without a network or market history."""

from __future__ import annotations

import unittest
import numpy as np
import pandas as pd

from technicals.data import clean, ny_daily, weekly_bars
from technicals.feeds import yahoo_matches


class TestSessions(unittest.TestCase):
    def roll(self, evening):
        first = pd.Timestamp(evening, tz="America/New_York").tz_convert("UTC")
        index = pd.date_range(first, periods=24, freq="h")
        price = np.arange(24) + 100.0
        return pd.DataFrame(
            dict(open=price, high=price + 0.5, low=price - 0.5, close=price + 0.1),
            index=index,
        )

    def test_sunday_roll_uses_dst_and_requires_all_hours(self):
        for evening, expected in [
            ("2026-03-08T17:00", "2026-03-09"),
            ("2026-11-01T17:00", "2026-11-02"),
        ]:
            hours = self.roll(evening)
            cut = hours.index[-1] + pd.Timedelta(hours=1)
            complete = ny_daily(hours, "EURUSD", cut, [])
            self.assertEqual(complete.index[0], pd.Timestamp(expected))
            self.assertAlmostEqual(complete.iloc[0].open, 100)
            self.assertAlmostEqual(complete.iloc[0].close, 123.1)
            self.assertTrue(
                ny_daily(hours.drop(hours.index[5]), "EURUSD", cut, []).empty
            )
            self.assertTrue(
                ny_daily(hours, "EURUSD", cut - pd.Timedelta(seconds=1), []).empty
            )

    def test_third_stale_close_does_not_rewrite_previous_days(self):
        index = pd.bdate_range("2020-01-06", periods=5)
        price = np.array([-3, -2, -2, -2, -1.0])
        frame = pd.DataFrame(
            dict(open=price, high=price + 1, low=price - 1, close=price), index=index
        )
        complete, _ = self.cleaned(frame)
        first, _ = self.cleaned(frame.iloc[:3])
        pd.testing.assert_frame_equal(complete.loc[: index[2]], first, check_freq=False)
        self.assertNotIn(index[3], complete.index)

    def cleaned(self, frame):
        log = []
        return clean(frame, "DE10Y", log), log

    def test_fx_bar_with_foreign_price_is_dropped_and_logged(self):
        # USDCNH Dukascopy Dec 2025: a session high printed at a Brent-like 62 next to a 7.05 close.
        index = pd.bdate_range("2025-11-03", periods=40)
        price = 7.10 - np.arange(40) * 0.001
        frame = pd.DataFrame(
            dict(open=price, high=price + 0.01, low=price - 0.01, close=price), index=index
        )
        frame.iloc[30, frame.columns.get_loc("high")] = 62.0
        log = []
        out = clean(frame, "USDCNH", log, fx=True)
        self.assertNotIn(index[30], out.index)
        self.assertEqual(len(out), 39)
        self.assertLess(out.high.max(), 7.2)
        self.assertTrue(any("fx_price_outside" in str(e) for e in log))
        # Not an FX asset: the guard does not run.
        self.assertIn(index[30], clean(frame, "DE10Y", [], fx=False).index)
        # Prefix stable: cleaning the first 31 bars drops the same bar and keeps the rest identical.
        pd.testing.assert_frame_equal(
            out.loc[: index[29]], clean(frame.iloc[:31], "USDCNH", [], fx=True), check_freq=False
        )

    def test_missing_friday_never_becomes_fx_weekly_close(self):
        index = pd.bdate_range("2026-11-16", periods=9)
        price = np.arange(len(index)) + 100.0
        frame = pd.DataFrame(
            dict(open=price, high=price + 1, low=price - 1, close=price), index=index
        )
        frame.attrs.update(asset_class="FX G10", asset="EURUSD")
        weekly = weekly_bars(frame, "2026-11-27")
        self.assertListEqual(list(weekly.index), [pd.Timestamp("2026-11-20")])

    def test_later_fixing_cannot_rewrite_an_incomplete_native_week(self):
        # Monday start from the existing fixture's schedule. Omit a
        # Tuesday, then append a close-only observation in a later week.
        d = pd.bdate_range("2026-11-16", periods=25)
        x = np.arange(len(d), dtype=float)
        bars = pd.DataFrame(dict(open=x, high=x+1, low=x-1, close=x), index=d).drop(d[6])
        bars.attrs.update(asset="US10Y", asset_class="Rates")
        before = weekly_bars(bars.iloc[:-5], d[-6])
        self.assertNotIn(d[9], before.index)
        bars.loc[d[-1], ["open", "high", "low"]] = np.nan
        after = weekly_bars(bars, d[-1])
        pd.testing.assert_frame_equal(before, after.iloc[:-1], check_freq=False)
        self.assertEqual(after.index[-1], d[-1])
        self.assertEqual(after.iloc[-1].close, bars.iloc[-1].close)
        self.assertTrue(after.iloc[-1][["open", "high", "low"]].isna().all())

    def test_yahoo_alias_requires_identity(self):
        self.assertTrue(
            yahoo_matches("USDJPY", dict(symbol="JPY=X", shortName="USD/JPY"))
        )
        self.assertFalse(
            yahoo_matches("USDJPY", dict(symbol="JPY=X", shortName="EUR/JPY"))
        )
        self.assertFalse(
            yahoo_matches("EURJPY", dict(symbol="JPY=X", shortName="USD/JPY"))
        )

    def test_mixed_week_fix_invalidates_only_potentially_affected_proofs(self):
        from technicals.indicator_retention import spec_hash
        from technicals.sovereign_tail import FALLBACK
        self.assertTrue(all(spec_hash(s) == spec_hash() for s in ("DE2Y", "DE10Y")))
        self.assertTrue(all(spec_hash(s) != spec_hash() for s in FALLBACK))


if __name__ == "__main__":
    unittest.main()
