"""Offline clock, cost, split, control and missing-data checks with synthetic data."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import yen


class YenCases(unittest.TestCase):
    def setUp(self):
        self.day = pd.Timestamp("2019-01-11")
        self.times = pd.date_range("2019-01-11 08:30", "2019-01-11 17:00", freq="min")
        self.quotes = pd.DataFrame(100., index=self.times, columns=["high", "low", "close"])
        self.quotes.loc[self.times[0]] = 101.
        self.quotes.loc[self.times[60], ["high", "low"]] = [108., 94.]
        self.quotes.loc[self.times[61], ["high", "low"]] = [102., 99.]
        self.quotes.loc[self.times[65]] = 100.25
        self.quotes.loc[self.times[-1]] = 100.50

    def test_entry_bar_excluded_both_directions(self):
        for sign, expected in ((1, (-101, 199, 49)), (-1, (-201, 99, -51))):
            result = yen.excursions(self.quotes, self.times[60], self.times[-1], 100.50, sign, "")
            self.assertEqual((result["worst_pips"], result["best_pips"], result["net_pips"]), expected)
            self.assertEqual(result["missing_min"], 0)
        late = yen.excursions(self.quotes, self.times[65], self.times[-1], 100.50, 1, "")
        self.assertEqual((late["worst_pips"], late["best_pips"], late["net_pips"]), (-26, 24, 24))

    def test_missing_minutes(self):
        days = pd.Series([100.5], index=[self.day])
        roster = pd.DataFrame([dict(release="Payrolls", surprise=-50, start=self.times[0])],
                              index=days.index)
        for omit, expected in [([], True), ([0], False), ([60], False),
                               (range(1, 16), True), (range(1, 17), False), ([65], True)]:
            data = self.quotes.drop(self.times[list(omit)])
            with patch.object(yen, "marks", return_value=(data, days, pd.Series("OANDA", index=days.index))):
                q, _ = yen.events(yen.USD, roster)
            self.assertEqual(q.case.iloc[0], expected)
            if 65 in omit:
                self.assertTrue(q.delay_entry.isna().all())
                self.assertEqual(q.now_missing_min.iloc[0], 1)

    def test_match_and_boundary(self):
        events = pd.DataFrame({
            "date": pd.date_range("2019-01-10", periods=9),
            "release": ["Payrolls"] * 9,
            "surprise": [-50, 0, 1, 2, 3, -90, 50, 4, np.nan],
            "h1_bp": [-50, -52, -48, -51, -51, -100, 20, 0, -50],
            "rest_bp": [0, 5, -6, 7, 2, 0, -20, 0, 3],
            "fed": ["cut", "cut", "cut", "hold", "cut", "cut", "cut", "cut", "cut"],
            "pre_ma200_pct": [1, 2, 3, 4, -1, 1, 1, 1, 1]})
        pairs = yen.matched(events)
        self.assertEqual(pairs.control_date.iloc[0], events.date.iloc[1])
        self.assertTrue(pd.isna(pairs.control_date.iloc[1]))
        self.assertEqual(yen.summary("raw", yen.by_group(events))["rule_hits"], 0)
        self.assertEqual(yen.summary("mirror", yen.by_group(events, mirror=True), -1)["rule_hits"], 1)


if __name__ == "__main__":
    unittest.main()
