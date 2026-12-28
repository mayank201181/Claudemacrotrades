"""Offline tests for publication-time evidence and support selection. No price or response files."""
from datetime import timedelta
import unittest

from c03io import when
from calendar_data import calendar_events
from design import CUTOFF
from forward import attach_public_calendar, sensitivity, size


def calendar(at):
    records = calendar_events(at,14,offline=True)
    return {r["event"]: r for r in attach_public_calendar(records, at)}


def make_grid():
    index = {}
    for i, name in enumerate(["all","pre_only/all","last_3y","prior_3y","hiking",
                              "vix_high","hiking_vix_high","pre_only/hiking_vix_high"]):
        index[name] = dict(regime=name, n="12", n_nonzero="5", slope_1sd=str(i+1), slope_step="0",
                           t_hac="1", t_step_hac="0", r2=".15", max_x_weight=".17", n_raw="13",
                           n_raw_nonzero="5", n_at_consensus="8", mean_abs_at_consensus=".06",
                           event_n="15", mean_abs_event=".1", hit_rate=".5", residual_sd=".13")
    regime = dict(joint="hiking_vix_high", policy="hiking", vix_regime="vix_high")
    return index, regime


class ForwardTests(unittest.TestCase):
    def test_clocked_evidence(self):
        early = calendar(when(CUTOFF))
        self.assertEqual(sum(r["consensus"] is not None for r in early.values()),14)
        self.assertIsNone(early["PH_BSP"]["release_utc"])
        self.assertEqual(early["GB_BOE"]["reported_market_pricing"],[])
        after = calendar(when("2026-12-15T01:10:00Z"))
        self.assertEqual(len(after),18)
        self.assertEqual(sum(r["consensus"] is not None for r in after.values()),18)
        self.assertEqual({e for e,r in after.items() if r["release_utc"] is None},{"ID_BI","JP_BOJ"})
        self.assertEqual(after["PH_BSP"]["release_utc"],"2026-12-17T06:30:00Z")
        self.assertEqual(after["PH_BSP"]["press_conference_utc"],"2026-12-17T07:00:00Z")
        self.assertEqual(after["PH_BSP"]["consensus"],5.75)
        self.assertEqual(after["ID_BI"]["consensus_timing"],"reported_poll")
        self.assertEqual(after["JP_BOJ"]["consensus_timing"],"date_only")
        self.assertEqual(after["NO_NORGES"]["reported_polls"][0]["sample"],10)
        self.assertEqual(after["US_RETAIL"]["consensus"],0)
        self.assertEqual(after["EA_ECB"]["consensus"],2.9)
        self.assertEqual(after["EA_ECB"]["reported_market_pricing"][0]["target"],"deposit_facility")
        self.assertEqual(after["TH_BOT"]["consensus_timing"],"long_lead_calendar")
        self.assertTrue(after["GB_BOE"]["reported_market_pricing"])
        for r in after.values():
            if r["consensus_timing"]=="pre_release":
                self.assertEqual(r["consensus_event_utc"],r["release_utc"])
                self.assertIsNotNone(r["consensus_repo_created_utc"])

    def test_elapsed_bsp(self):
        t = when("2026-12-17T06:30:00Z")
        self.assertIn("PH_BSP",calendar(t))
        self.assertNotIn("PH_BSP",calendar(t+timedelta(seconds=1)))

    def test_minimums_and_fallback(self):
        grid, regime = make_grid()
        def pick():
            return sensitivity(grid,regime,.15)
        self.assertEqual(pick()["working_move_1sd"],7.)
        self.assertEqual(pick()["expected_move_1sd"],7.)
        grid["hiking_vix_high"]["n_nonzero"]="4"
        self.assertEqual(pick()["working_move_1sd"],5.)
        self.assertEqual(pick()["expected_move_1sd"],7.)
        grid["hiking"]["n"]="11"
        self.assertEqual(pick()["working_move_1sd"],6.)
        grid["vix_high"]["slope_1sd"]=""
        self.assertEqual(pick()["working_move_1sd"],1.)
        grid["all"]["n"]="0"
        self.assertIsNone(pick()["working_move_1sd"])
        self.assertEqual(pick()["unavailable_reason"],"insufficient_support")

    def test_zero_and_unknown(self):
        grid, regime = make_grid()
        for sd, reason in [(0.,"zero_sd"),(None,"missing_sd")]:
            q = sensitivity(grid,regime,sd)
            self.assertIsNone(q["expected_move_1sd"])
            self.assertIsNone(q["working_regime"])
            self.assertEqual(q["unavailable_reason"],reason)
            self.assertEqual(q["pooled_move_per_step"],0.)
            self.assertEqual(q["pooled"]["mean_abs_at_consensus"],.06)
        regime["joint"]=regime["policy"]=None
        self.assertEqual(sensitivity(grid,regime,.1)["working_regime"],"vix_high")
        self.assertIsNone(sensitivity(grid,regime,.1)["expected_move_1sd"])

    def test_stale_risk(self):
        grid, regime = make_grid()
        snap=sensitivity(grid,regime,.1,True)
        self.assertIsNone(snap["expected_move_1sd"])
        self.assertIsNone(snap["strict_joint"])
        self.assertEqual(snap["working_regime"],"hiking")
        self.assertEqual(snap["strict_pooled"]["regime"],"pre_only/all")

    def test_scale(self):
        t=when("2026-12-15T01:10:00Z")
        self.assertIsNone(size([],t)["sd_3y"])
        sample=[(t-timedelta(days=i),0.) for i in range(8,0,-1)]
        self.assertEqual(size(sample,t)["sd_3y"],0.)
        self.assertIsNone(size(sample[:7],t)["sd_3y"])
        self.assertEqual(size(sample,t+timedelta(days=1100))["n"],0)
        self.assertEqual(size(sample,t+timedelta(days=1100))["nonzero"],0)


if __name__ == "__main__":
    unittest.main()
