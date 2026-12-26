"""Run with python -m unittest discover -s research/c23/code -p 'test_stay.py'."""
from datetime import date, timedelta
import json
import math
import unittest

import stay


def dates(prices):
    start = date(2000, 1, 1)
    return [((start + timedelta(days=i)).isoformat(), p) for i, p in enumerate(prices)]


class RangeTests(unittest.TestCase):
    def test_inclusive_window_and_flat(self):
        close = [2, 1, 1, 3, 2, 2, 2, -1, 3]
        self.assertEqual(stay.positions(close, 3), [None, None, 0, 1, .5, 0, None, 0, 1])

    def test_deques_agree_with_direct_windows(self):
        close = [math.sin(i / 23) if i % 5 else -1 for i in range(1400)]
        for n in stay.LENGTHS:
            pos = stay.positions(close, n)
            self.assertTrue(all(p is None for p in pos[:n - 1]))
            for i in range(n - 1, len(close), 13):
                window = close[i + 1 - n:i + 1]
                expected = (close[i] - min(window)) / (max(window) - min(window))
                self.assertAlmostEqual(pos[i], expected)

    def test_reference_gaps_confirm_and_date_exit(self):
        pos = [.5, .8, .5, .1, .9, .5, .1, .11, .11, .11, 0, .21, .22]
        self.assertEqual(stay.episodes(pos, 1), [(3, 6, 9), (10, 10, None)])
        self.assertEqual(stay.episodes([1 - p for p in pos], -1), [(3, 6, 9), (10, 10, None)])
        self.assertEqual(stay.episodes(pos[:9], 1), [(3, 6, None)])
        self.assertEqual(stay.episodes(pos + [.23], 1), [(3, 6, 9), (10, 10, 13)])

    def test_reference_left_censor_and_later_unknown(self):
        # Two observed misses never certify a fresh entry after a gap.
        pos = [None, .4, .4, 0, .4, .5, .6, 0, .5, None, .2, .4, 0, .3, .3, .3, 0]
        self.assertEqual(stay.episodes(pos, 1), [(16, 16, None)])

    def test_an_inside_margin_day_resets_clearance(self):
        pos = [.5, .5, .5, .1, .18, .18, .15, .18, .18, .1, .18, .18, .18]
        atr = [.05] * len(pos)
        self.assertEqual(stay.episodes(pos, 1, atr_fraction=atr, m=.5), [(3, 3, 6), (9, 9, 12)])
        # The close at exactly 10% plus one full range breaks the sequence.
        self.assertEqual(stay.episodes(pos, 1, atr_fraction=atr, m=1), [(3, 9, 12)])
        mirror = [1-p for p in pos]
        self.assertEqual(stay.episodes(mirror, -1, atr_fraction=atr, m=1), [(3, 9, 12)])
        atr[0] = None
        self.assertEqual(stay.episodes(pos, 1, atr_fraction=atr, m=1), [])
        with self.assertRaises(ValueError):
            stay.episodes(pos, 1, m=1)

    def test_calendar_suspension_restarts_even_price_range(self):
        rows = dates(range(100))[:80]
        rows.append(("2001-01-01", 100))
        row = stay.card_facts(rows)
        self.assertIsNone(row["positions"]["63"])
        self.assertIsNone(row["rsi"]["value"])
        self.assertIsNone(row["ma5"]["side"])

    def test_segment_censors_prior_and_requires_observed_clearance(self):
        pos = [.5, .5, .5, .1, .5, .5, .1, .5, .5, .5, 0]
        seg = ["a"] * 4 + ["b"] * 7
        self.assertEqual(stay.episodes(pos, 1, segments=seg), [(10, 10, None)])

    def test_buffer_is_inclusive_but_exit_is_strict(self):
        pos = [None, .2, .1, .25, .26, .1, .25, .1, .251, .101, 0, .21]
        self.assertEqual(stay.range_runs(pos, 1), [(5, 8), (10, None)])
        mirror = [1 - p if p is not None else None for p in pos]
        self.assertEqual(stay.range_runs(mirror, -1), [(5, 8), (10, None)])
        self.assertEqual(stay.range_runs(pos, 1, .05), [(10, None)])

    def test_flat_window_interrupts_spells(self):
        pos = [.5, .02, None, .03, .1, .27, .04, .5]
        self.assertEqual(stay.range_runs(pos, 1), [(6, 7)])

    def test_left_censored_today_has_no_false_rank(self):
        facts = stay.card_facts(dates(range(300)))
        row = facts["zones"]["252"]
        self.assertTrue(row["left_censored"])
        self.assertEqual(row["side"], "high")
        self.assertIsNone(row["age"])
        self.assertIsNone(row["rank"])
        self.assertIsNone(row["strict_age"])


class IndicatorTests(unittest.TestCase):
    def test_wilder_seed_and_no_intraday_proxy(self):
        close = [i % 2 for i in range(15)] + [1]
        obs = stay.oscillators(close)
        self.assertIsNone(obs["rsi"][13])
        self.assertEqual(obs["rsi"][14], 50)
        self.assertAlmostEqual(obs["rsi"][15], 100 * 7.5 / 14)
        self.assertEqual(stay.oscillators([2] * 20)["rsi"][-1], 50)
        self.assertEqual(stay.oscillators(list(range(20)))["rsi"][-1], 100)
        self.assertEqual(stay.oscillators(list(range(20, 0, -1)))["rsi"][-1], 0)
        self.assertIsNone(stay.oscillators(list(range(800)))["macd_atr"][-1])

    def test_simple_true_range_and_proxy_fallback(self):
        close = list(range(31))
        days = [(date(2010, 1, 1) + timedelta(days=i)).isoformat() for i in close]
        high, low = [i + 1 for i in close], [i - 1 for i in close]
        high[15] = None
        atr, proxy, method = stay.simple_atr(days, close, high, low, [0]*31)
        self.assertEqual(method, "market_since_2006")
        self.assertIsNone(atr[13])
        self.assertFalse(proxy[14])
        self.assertTrue(proxy[15])
        self.assertTrue(proxy[28])
        self.assertFalse(proxy[29])
        self.assertEqual(atr[14:], [2.0] * 17)
        uncalibrated = stay.card_facts(dates(close))
        self.assertEqual(uncalibrated["atr_method"], "uncalibrated_mean_absolute_change")
        self.assertTrue(uncalibrated["atr_proxy_today"])
        supplied = stay.card_facts(dates(close), atr_ratio=1.5)
        self.assertEqual(supplied["atr_method"], "supplied")

    def test_macd_sma_seeds_and_atr_restart(self):
        close = list(range(1000))
        high, low = [x + 1 for x in close], [x - 1 for x in close]
        high[100] = None
        low[110:112] = [None] * 2
        low[120:123] = [None] * 3
        obs = stay.oscillators(close, high, low)
        self.assertIsNone(obs["macd_atr"][24])
        self.assertAlmostEqual(obs["macd_atr"][25], 3.5)
        self.assertIsNone(obs["signal_atr"][32])
        self.assertAlmostEqual(obs["signal_atr"][33], 3.5)
        self.assertIsNone(obs["macd_atr"][100])
        self.assertAlmostEqual(obs["macd_atr"][101], 3.5)
        self.assertIsNone(obs["macd_atr"][111])
        self.assertAlmostEqual(obs["macd_atr"][112], 3.5)
        self.assertIsNone(obs["macd_atr"][135])
        self.assertAlmostEqual(obs["macd_atr"][136], 3.5)
        self.assertEqual(obs["macd_side"][-1], 0)

    def test_rates_with_no_highs_or_lows(self):
        rates = list(range(-600, 200))
        card = stay.card_facts(dates(rates))
        self.assertFalse(card["macd"]["available"])
        self.assertIsNone(card["macd"]["macd_atr"])
        self.assertEqual(card["rsi"]["side"], "high")
        self.assertEqual(card["zones"]["252"]["side"], "high")

    def test_past_only_cutoffs_and_missing_observations(self):
        values = list(range(756)) + [90000]
        low, high = stay._cutoffs(values)
        self.assertIsNone(high[755])
        self.assertEqual(low[756], 755 * .05)
        self.assertEqual(high[756], 755 * .95)
        values[:75] = [None] * 75
        self.assertAlmostEqual(stay._cutoffs(values)[0][-1], 75 + 680 * .05)
        values[75] = None
        self.assertIsNone(stay._cutoffs(values)[0][-1])

    def test_gaps_by_side_and_age_in_sessions(self):
        flags = [1, 0, 0, 1, -1, 1, 0, 0, 0, 1]
        self.assertEqual(stay._ages(flags), [1, 0, 0, 4, 1, 6, 0, 0, 0, 1])
        self.assertEqual(list(stay._indicator_runs(flags, 1)), [(0, 5, 8), (9, 9, None)])
        self.assertEqual(list(stay._indicator_runs(flags, -1)), [(4, 4, 7)])

    def test_inclusive_thresholds_and_tied_tail(self):
        self.assertEqual(stay._side(30, 30, 70), 1)
        self.assertEqual(stay._side(70, 30, 70), -1)
        self.assertEqual(stay._side(5, 5, 5), 0)


class CardTests(unittest.TestCase):
    def setUp(self):
        # Prior durations 4 and 3, current age 3. First entry at age >=3
        # occurs on day 4 because days 2 and 3 were both outside.
        self.closes = ([50] * 60 + [100, 0, 50, 50, 50] + [0, 80, 99, 0, 50, 50, 50]
                       + [0, 60, 9, 50, 50, 50] + [1, 20, 2])
        self.rows = dates(self.closes)

    def test_rank_counts_ties_and_one_case_per_stay(self):
        row = stay.card_facts(self.rows)["zones"]["63"]
        self.assertEqual((row["age"], row["strict_age"], row["side"]), (3, 1, "low"))
        self.assertEqual((row["rank"], row["n_including_current"]), (2, 3))
        self.assertEqual((row["prior_n"], row["prior_reached"]), (2, 2))
        self.assertEqual(row["start"], self.rows[78][0])
        a, b = row["history"]
        self.assertEqual((a["start"], a["end"], a["length"]),
                         (self.rows[65][0], self.rows[68][0], 4))
        self.assertEqual(a["confirmed_on"], self.rows[71][0])
        self.assertEqual((a["entry"], a["entry_age"]), (self.rows[68][0], 4))
        self.assertEqual((b["entry"], b["entry_age"]), (self.rows[74][0], 3))
        self.assertIsNone(b["next_10"])
        self.assertIsNone(b["record_held_60"])

    def test_margin_alternatives_and_outside_count(self):
        prices = [50]*60 + [100, 0, 50, 50, 50, 1, 18, 18, 15, 18, 18, 1]
        proxy = [False] * len(prices)
        proxy[69] = True
        card = stay.card_facts(dates(prices), atr=[5] * len(prices), is_proxy=proxy)
        main = card["zones"]["63"]
        check = card["one_margin"]["zones"]["63"]
        self.assertEqual((main["age"], main["closes_outside"]), (1, 0))
        self.assertEqual((check["age"], check["closes_outside"]), (7, 5))
        self.assertFalse(main["proxy_used"])
        self.assertTrue(check["proxy_used"])
        self.assertFalse(card["atr_proxy_today"])

    def test_no_case_on_first_or_second_close_outside(self):
        for extra in ([50], [50, 50]):
            self.assertNotIn("63", stay.card_facts(dates(self.closes + extra))["zones"])
        after = stay.card_facts(dates(self.closes + [50, 50, 2]))["zones"]["63"]
        self.assertEqual(after["age"], 6)
        self.assertEqual(after["prior_reached"], 0)
        self.assertEqual(after["history_basis"], "five_longest")
        self.assertEqual([r["length"] for r in after["history"]], [4, 3])
        self.assertTrue(all(r["entry"] is None and r["next_10"] is None for r in after["history"]))

    def test_opposite_side_has_own_rank(self):
        row = stay.card_facts(dates([100 - x for x in self.closes]))["zones"]["63"]
        self.assertEqual((row["age"], row["prior_reached"], row["side"]), (3, 2, "high"))
        self.assertEqual(row["history"][0]["end_type"], "third_outside")

    def test_cut_does_not_see_future_or_mutate_inputs(self):
        future = dates(self.closes + [999] * 120)
        before = list(future)
        actual = stay.card_facts(future, as_of=self.rows[-1][0])
        self.assertEqual(actual, stay.card_facts(self.rows))
        self.assertEqual(future, before)
        self.assertEqual(json.loads(json.dumps(actual, allow_nan=False)), actual)

    def test_stale_and_short(self):
        data = stay.card_facts(dates([1, 2, 3, 4, 5, 6]), as_of="2000-01-09")
        self.assertEqual(data["stale_by_days"], 3)
        self.assertEqual(data["ma5"], {"side": "above", "since": "2000-01-05"})
        self.assertFalse(data["extreme"])
        self.assertIsNone(data["macd"]["age"])
        self.assertTrue(all(p is None for p in data["positions"].values()))

    def test_segment_resets_clocks_and_keeps_warm_range(self):
        seg = ["old"] * (len(self.rows) - 4) + ["new"] * 4
        row = stay.card_facts(self.rows, segments=seg)
        self.assertIsNone(row["ma5"]["since"])
        self.assertFalse(row["rsi"]["available"])
        self.assertIsNone(row["zones"]["63"]["age"])
        self.assertAlmostEqual(row["positions"]["63"], .02)
        self.assertIsNone(stay._direction(self.closes, 70, 10, seg))

    def test_bad_or_ambiguous_inputs(self):
        for bad in ([], self.rows[::-1], self.rows * 2, dates([1, None]),
                    dates([float("nan")]), dates([float("inf")])):
            with self.assertRaises(ValueError):
                stay.card_facts(bad)
        with self.assertRaises(ValueError):
            stay.card_facts(self.rows, highs=[1])
        with self.assertRaises(ValueError):
            stay.card_facts(self.rows, as_of="1999-12-31")


if __name__ == "__main__":
    unittest.main()
