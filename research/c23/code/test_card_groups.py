"""Independent synthetic checks for the two duration groups and their clocks."""
from datetime import date, timedelta
import json
import unittest

import numpy as np

from card_groups import (FIELDS, OFF, RegimeRows, Tape, _measurements, _summary, groups,
                         neighbors, past, relatives)
from today import CUT, _outcomes, evidence, priority, seasonal, sentence
from stay import mark


def fixture(market="A", direction=1, unit="%", klass="FX"):
    dates = [(date(1999, 10, 3) + timedelta(days=t)).isoformat() for t in range(300)]
    blocks = [0] * len(dates)
    flags = [0] * len(dates)
    for i in (65, 66, 95, 96, 100, 101, 102, 295, 299):
        flags[i] = direction
    runs = {direction: [(65, 66, 71), (95, 102, 106), (295, 299, None)], -direction: []}
    close = [101 + direction * (t % 3) for t in range(len(dates))]
    for i, dx in ((65, -2), (66, -3), (71, 4), (76, 6), (100, -1), (101, -3), (102, -5),
                  (105, 3), (110, 10), (120, -3)):
        close[i] = 101 + direction * dx
    move, sigma, hits, divisor = _measurements(close, close, unit, False, blocks)
    fake_tag = [tuple(d if field.endswith("_date") else "sample" for field in FIELDS) for d in dates]
    reg = RegimeRows(fake_tag)
    paired = {(dates[i-1], dates[i]): close[i]-close[i-1] for i in range(1, len(dates)-1)}
    proxy = [False] * len(dates)
    proxy[70] = True  # after last inside, before confirmation
    return Tape(market, {"asset_class": klass}, unit, {}, {("252", .5): (flags, runs)},
                dates, close, close, reg, paired, move, sigma, hits, divisor, "US", ["Test"]*300,
                blocks, proxy, "supplied")


class SplitTests(unittest.TestCase):
    def test_own_controls_and_no_lookahead_from_unfinished_stay(self):
        from card_controls import compare
        tape = fixture()
        panel = groups({"A": tape}, "A", "252", "low", 5)
        bins = np.zeros(len(tape.days), int)
        out = compare(tape, bins, panel, None)["5"]
        self.assertEqual(out["reached_with_match"]["n"], 1)
        self.assertEqual(out["qualifying_days"]["n"], 3)
        self.assertEqual(out["reached_with_match"]["mean"], 4)
        self.assertLess(out["matched"]["n"], out["normal"]["n"])
        bins[100] = -1
        missing = compare(tape, bins, panel, None)["5"]
        self.assertIsNone(missing["matched"]["bounce"])
        self.assertEqual(missing["qualifying_days"]["n"], 3)

    def test_two_samples_and_two_exit_times(self):
        tapes = {"A": fixture()}
        full = groups(tapes, "A", 252, "low", 5)
        before, reached = full["ended_before"], full["reached"]
        self.assertEqual(full["start_year"], 1999)
        self.assertEqual(full["completed"], 2)  # open stay never enters history
        self.assertEqual((before["n"], before["share"], before["using_proxy"]), (1, .5, 1))
        self.assertAlmostEqual(before["from_last_inside_ex_post"]["5"]["median"], 100*(105-98)/98)
        self.assertAlmostEqual(before["from_third_outside"]["5"]["mean"], 100*(107-105)/105)
        self.assertEqual((reached["n"], reached["using_proxy"]), (1, 0))
        self.assertEqual(reached["cases"][0]["entry"], tapes["A"].days[100])
        self.assertEqual(reached["cases"][0]["entry_age"], 6)
        self.assertEqual(reached["cases"][0]["regime"]["vix_date"], tapes["A"].days[100])
        self.assertAlmostEqual(reached["from_age"]["5"]["median"], 4)
        self.assertAlmostEqual(reached["further_to_extreme"]["median"], -4)
        odds = full["conditional_on_reaching"]["5"]
        self.assertEqual(odds["bounce_share"], 1)
        self.assertEqual(odds["ended"]["count"], 1)
        self.assertEqual(odds["confirmed"]["count"], 0)
        self.assertEqual(odds["new_record"]["count"], 1)
        recent = groups(tapes, "A", 252, "low", 5, since=2000)
        self.assertEqual(recent["completed"], 1)
        self.assertEqual(recent["ended_before"]["n"], 0)
        json.dumps(full, allow_nan=False)

    def test_high_side_and_bp_do_not_reverse_the_quote(self):
        tapes = {"A": fixture(direction=-1, unit="bp", klass="Rates")}
        full = groups(tapes, "A", 252, "high", 5)
        self.assertEqual(full["unit"], "bp")
        self.assertEqual(full["reached"]["from_age"]["5"]["mean"], -4)
        self.assertEqual(full["conditional_on_reaching"]["5"]["bounce_share"], 1)
        self.assertEqual(full["reached"]["further_to_extreme"]["worst"], 4)
        self.assertEqual(_summary(np.array([-7, 1, 3]), -1)["worst"], 3)

    def test_shorter_stays_cannot_receive_age_entry_or_regime(self):
        own = fixture()
        cases, basis = past(own, ("252", .5), "low", 10)
        self.assertEqual(basis, "five_longest")
        self.assertEqual([r["length"] for r in cases], [8, 2])
        self.assertTrue(all(r["entry"] is None and r["regime"] is None for r in cases))
        self.assertEqual(cases[0]["confirmation_regime"]["vix_date"], own.days[106])
        self.assertTrue(all(x is None for r in cases for x in r["moves"].values()))

    def test_class_uses_one_unit_and_excludes_other_asset_classes(self):
        own = fixture()
        tapes = dict(A=own, B=fixture("B"), C=fixture("C", unit="bp"),
                     D=fixture("D", klass="Equity"), E=fixture("E", direction=-1))
        cls = groups(tapes, "A", "252", "low", 5, by_class=True)
        self.assertEqual((cls["completed"], cls["reached"]["n"]), (4, 2))
        self.assertEqual(cls["reached"]["effective_n"], 1)
        peers = relatives(tapes, neighbors(tapes, own), ("252", .5), "low", 5)
        self.assertEqual([p["market"] for p in peers], ["B"])

    def test_segment_break_excludes_crossing_moves_and_barriers(self):
        close = [100 + (i % 3) for i in range(300)]
        blocks = [0] * 150 + [1] * 150
        move, sig, hits, _ = _measurements(close, close, "%", False, blocks)
        self.assertTrue(np.isnan(move[10][140]))
        self.assertTrue(np.isfinite(move[10][150]))
        self.assertTrue(np.isnan(sig[10][150]))
        self.assertEqual(hits[10][145], OFF)
        self.assertEqual(hits[60][100], OFF)
        self.assertEqual(hits[60][150], OFF)

    def test_first_hit_is_the_first_close_in_either_direction(self):
        # Nonzero SD at entry. Changes over the first ten sessions stay small.
        x = [100 + i % 2 for i in range(61)] + [100] * 100
        x[71], x[72] = 110, 80
        _, _, hits, _ = _measurements(x, x, "%", False, [0]*len(x))
        self.assertEqual(hits[10][60], 0)
        self.assertEqual(hits[60][60], 1)
        x[63] = 90
        _, _, hits, _ = _measurements(x, x, "%", False, [0]*len(x))
        self.assertEqual(hits[10][60], -1)
        self.assertEqual(hits[60][60], -1)
        self.assertEqual(hits[60][110], OFF)

    def test_source_break_blocks_scaled_but_retains_native_outcome(self):
        tp = fixture()
        tp.blocks = [0]*90 + [1]*210
        tp.move, tp.sigma, tp.hits, tp.divisor = _measurements(tp.close, tp.values, tp.unit, False, tp.blocks)
        stats = groups({"A": tp}, "A", 252, "low", 5)
        self.assertEqual(stats["reached"]["from_age"]["5"]["n"], 1)
        self.assertEqual(stats["conditional_on_reaching"]["5"]["n"], 0)
        self.assertIsNone(stats["conditional_on_reaching"]["5"]["bounce_share"])
        self.assertEqual(stats["conditional_on_reaching"]["first_hit_10"]["n"], 0)

    def test_futures_move_uses_front_denominator(self):
        close = [100+i for i in range(150)]
        value = [200+i for i in range(150)]
        move, _, _, _ = _measurements(close, value, "%", True, [0] * len(close))
        self.assertAlmostEqual(move[10][0], 10)


class EvidenceTests(unittest.TestCase):
    def test_card_keeps_flats_and_separates_the_no_match_fallback(self):
        self.assertIn("9 were up, 9 down and 1 flat", _outcomes(19, 9, 9))
        self.assertIn("one was up and one down", _outcomes(2, 1, 1))
        row = dict(market="A", name="Example", past=[dict(next_10=None)],
                   analogs=dict(n=5, up=4, down=1),
                   seasonality={"10": dict(n=20, up=8, down=12)})
        wording = sentence(row)
        self.assertIn("60 sessions after 4 of the 5 closest price patterns", wording)
        self.assertIn("ten sessions around 24 December", wording)
        self.assertIn("fell in 12 of 20 years", wording)

    def test_both_seasonal_thresholds_are_inclusive(self):
        r = dict(season10_n=20, season10_up=13, season10_down=7, season10_median=.25)
        self.assertEqual(seasonal(r, 10)["direction"], "up")
        self.assertIsNone(seasonal(dict(r, season10_median=.249), 10)["direction"])
        self.assertIsNone(seasonal(dict(r, season10_n=9, season10_up=8, season10_down=1), 10)["direction"])
        r.update(season10_up=7, season10_down=13, season10_median=-.25)
        self.assertEqual(seasonal(r, 10)["direction"], "down")

    def test_evidence_rejects_mixed_clocks_and_mismatched_case_counts(self):
        meta = {"group": "FX"}
        raw = dict(date=CUT, analog_n=1, analog_dates="2020-12-01", analog_outcomes="down",
                   peers=0, peer_ids=[], peer_observed=9, cftc_release="2026-12-21")
        self.assertEqual(evidence(meta, raw)["analogs"]["outcomes"], ["down"])
        for alteration in (dict(date="2026-12-23"), dict(cftc_release="2026-12-25"),
                           dict(peers=1), dict(analog_n=2), dict(analog_dates=CUT)):
            with self.subTest(alteration=alteration), self.assertRaises(ValueError):
                evidence(meta, dict(raw, **alteration))


class RarityGateTests(unittest.TestCase):
    def test_gate_reads_only_full_one_year_history(self):
        row = dict(market="A", zones={"252": dict(side="high", prior_n=10, prior_reached=2)})
        self.assertEqual(mark(row)[0], "yes")
        before = priority(row)
        row["zones"]["63"] = dict(side="low", prior_n=999, prior_reached=0)
        row["future"] = "strong"
        self.assertEqual(priority(row), before)
        row["zones"]["252"]["prior_reached"] = 3
        self.assertEqual(mark(row)[0], "no")
        row["zones"].pop("252")
        self.assertEqual(mark(row)[0], "no")


if __name__ == "__main__":
    unittest.main()
