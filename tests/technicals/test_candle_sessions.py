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

    def test_missing_friday_never_becomes_fx_weekly_close(self):
        index = pd.bdate_range("2026-11-16", periods=9)
        price = np.arange(len(index)) + 100.0
        frame = pd.DataFrame(
            dict(open=price, high=price + 1, low=price - 1, close=price), index=index
        )
        frame.attrs.update(asset_class="FX G10", asset="EURUSD")
        weekly = weekly_bars(frame, "2026-11-27")
        self.assertListEqual(list(weekly.index), [pd.Timestamp("2026-11-20")])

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


if __name__ == "__main__":
    unittest.main()
