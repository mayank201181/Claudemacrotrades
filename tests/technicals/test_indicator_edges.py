"""Regression tests for unavailable and degenerate candle inputs."""

import unittest

import numpy as np
import pandas as pd

from technicals.indicators import evaluate, latest


def bars(closes, spread=0.25):
    values = np.asarray(closes, dtype=float)
    dates = pd.bdate_range("2010-01-04", periods=len(values))
    return pd.DataFrame(
        {"open": values, "high": values + spread, "low": values - spread, "close": values},
        index=dates,
    )


class IndicatorEdges(unittest.TestCase):
    def test_countdown_cannot_bridge_an_unobserved_candle(self):
        frame = bars(np.r_[np.arange(8), np.arange(6, -32, -1) - 0.125])
        baseline, _ = evaluate(frame, "D")
        gap = np.flatnonzero(baseline["td_count_buy"].to_numpy() == 5)[0]
        frame.loc[frame.index[gap], ["high", "low"]] = np.nan
        private, tapes = evaluate(frame, "D")
        self.assertFalse(tapes["td"].flags["buy13"].iloc[gap:].any())
        self.assertTrue(private["td_count_buy"].iloc[gap:].eq(0).all())
        self.assertEqual(private["td_setup_buy"].iloc[gap], 9)

    def test_close_only_preserves_close_studies_and_withholds_ranges(self):
        t = np.arange(320)
        frame = bars(100 + 0.1 * t + np.sin(t / 10))
        full = latest(frame, "D")
        frame.loc[:, ["open", "high", "low"]] = np.nan
        close_only = latest(frame, "D")
        for study in ("rsi", "bollinger", "momentum12"):
            self.assertEqual(full[study], close_only[study])
        for study in ("macd", "sma50200", "sma535", "ema2050", "stretch200"):
            self.assertIsNone(close_only[study]["reading"])
            for key in ("state", "flags", "ages", "duration"):
                self.assertEqual(close_only[study][key], full[study][key])
        for study in ("outside", "contraction", "donchian20", "ichimoku", "sar", "supertrend"):
            self.assertIsNone(close_only[study]["reading"])
            self.assertIsNone(close_only[study]["state"])
            self.assertEqual(close_only[study]["flags"], [])

    def test_flat_range_respects_native_and_normalized_conventions(self):
        cells = latest(bars(np.full(400, 100), spread=0), "D")
        for study in ("rsi", "stochastic", "adx", "cci", "willr"):
            self.assertEqual(cells[study]["reading"], 0)
        for study in ("macd", "donchian20", "donchian55", "bollinger", "ichimoku", "stretch200"):
            self.assertIsNone(cells[study]["reading"])
            self.assertEqual(cells[study]["state"], "neutral")
        self.assertEqual(cells["contraction"]["flags"], [])
        self.assertIsNone(cells["bollinger"]["ages"]["squeeze_on"])

    def test_touch_is_not_a_break_and_one_bar_can_break_both_prior_extremes(self):
        frame = bars(np.full(65, 100), spread=1)
        start = latest(frame, "D")["donchian55"]
        self.assertEqual((start["reading"], start["state"], start["flags"]), (50, "neutral", []))
        frame.loc[frame.index[-1], ["high", "low", "close"]] = [103, 98, 102]
        after = latest(frame, "D")["donchian55"]
        self.assertEqual(after["reading"], 100)
        self.assertEqual(after["flags"], ["new_high", "new_low"])
        self.assertEqual(after["ages"], {"new_high": 0, "new_low": 0})


if __name__ == "__main__":
    unittest.main()
