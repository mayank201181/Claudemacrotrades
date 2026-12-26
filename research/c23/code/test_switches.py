"""Post-freeze data fix. No network calls or public data required."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import numpy as np
import pandas as pd

import roll_cards
import switches
from card_groups import groups
from test_card_groups import fixture


class RollTests(TestCase):
    def test_dates_on_the_boundary(self):
        gaps = ("2014-10-28", "2014-10-30", "2014-11-04")
        self.assertEqual(list(switches.touches(gaps, "2014-10-28", "2014-10-30")), ["2014-10-30"])
        self.assertFalse(switches.touches(gaps, "2014-10-30", "2014-10-30"))
        self.assertFalse(switches.touches(gaps, None, "2014-10-30"))

    def test_abs_gap_and_splice(self):
        ix = pd.bdate_range("2014-10-28", periods=5)
        x = pd.DataFrame(dict(close=[100., 100., 96., 96., 100.],
                              value=[100., 100., 100., 100., 101.],
                              high=[101., 101., np.nan, 97., 101.], segment="Yahoo"), index=ix)
        with patch.object(switches, "_expiry_days", return_value=ix[[1, 3]]):
            first, second = list(switches.switch_rows(x, "BRENT"))
        self.assertEqual(first["whole_change_removed"], 1)
        self.assertEqual(first["no_usable_range"], 1)
        self.assertEqual(first["gap_pct"], -4)
        self.assertEqual(second["gap_pct"], 3.125)
        self.assertTrue(first["abs_gap_gt_3"] and second["abs_gap_gt_3"])
        self.assertNotEqual(first["primary"], "raw")

    def test_scales_are_path_specific_and_segments_do_not_leak(self):
        ix = pd.bdate_range("2000-05-01", periods=160)
        raw = np.arange(len(ix)) % 7 + 100.
        edited = raw.copy()
        edited[:100] += 8.
        x = pd.DataFrame(dict(value=raw, close=raw, value_adjusted=edited,
                              segment=["LBMA"]*20+["Yahoo"]*140), index=ix)
        result = switches.moves(x, "SILVER_FUT")
        self.assertTrue(np.isnan(result.raw_move2_pct.iat[18]))
        self.assertTrue(np.isnan(result.raw_s5.iat[79]))
        for i in (98, 100, 110):
            for path, name in [(raw, "raw"), (edited, "adjusted_check")]:
                dz = path[i+5]-path[i]
                sd = np.diff(path[i-60:i+1]).std(ddof=1)
                self.assertAlmostEqual(result[f"{name}_s5"].iat[i], dz/sd/np.sqrt(5))
                self.assertAlmostEqual(result[f"{name}_move5_pct"].iat[i], 100*dz/raw[i])
        self.assertNotEqual(result.raw_daily_sd_pct.iat[105], result.adjusted_check_daily_sd_pct.iat[105])

    def test_flag_volume_and_outcome_separately(self):
        x = fixture("BRENT", klass="Commodity")
        tp = replace(x, brent_dates=(x.days[40], x.days[41], x.days[100], x.days[103], x.days[121]))
        out = roll_cards.exposure(tp, 100)
        self.assertEqual(out["scale60"], [tp.days[41], tp.days[100]])
        self.assertNotIn("move2", out)
        self.assertEqual(out["move5"], [tp.days[103]])
        self.assertEqual(out["move20"], [tp.days[103]])
        g = groups({"BRENT": tp}, "BRENT", "252", "low", 5)
        self.assertTrue(g["brent_switch_flag"])
        r = next(p for p in g["brent_switches"] if p["anchor"] == "reached")
        self.assertEqual(r["affected"]["move60"], [tp.days[103], tp.days[121]])

    def test_brent_flag_does_not_overwrite_later_price_hits(self):
        from regime_views import case_rows
        sample = fixture("BRENT", klass="Commodity")
        tp = replace(sample, brent_dates=(sample.days[69], sample.days[103]))
        cases = list(case_rows([tp], "252", .5, 1, 5))
        self.assertEqual([r["anchor"] for r in cases], ["last_inside", "confirmation", "reached"])
        self.assertEqual(cases[0]["brent_move5"], tp.days[69])
        self.assertEqual(cases[2]["brent_move5"], tp.days[103])
        self.assertEqual(cases[2]["date"], tp.days[100])

    def test_retained_adjusted_comparison_uses_the_same_date(self):
        tp = fixture("GOLD_FUT", klass="Commodity")
        raw = tp.values.copy()
        bars = [{"value_adjusted": z+4*(i < 103)} for i, z in enumerate(raw)]
        roll_cards.prepare(tp, bars)
        cases = {"GOLD_FUT": tp}
        g = groups(cases, "GOLD_FUT", "252", "low", 5)
        roll_cards.annotate_group(g, cases, "GOLD_FUT", "252", "low", 5, False, .5, None)
        old = g["adjusted_check"]["reached"]
        self.assertEqual(g["reached"]["n"], old["n"])
        case = g["reached"]["cases"][0]
        self.assertEqual(case["moves"]["5"], 4.)
        self.assertAlmostEqual(case["moves_adjusted_check"]["5"], 0.)
        self.assertEqual(old["from_age"]["5"]["mean"], 0.)
        self.assertEqual(tp.values, raw)
