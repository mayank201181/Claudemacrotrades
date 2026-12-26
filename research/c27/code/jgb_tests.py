"""Synthetic Japan tests. Does not load the study inputs."""
import unittest

import numpy as np
import pandas as pd

from jgb import (CASH, WINDOWS, bucket_windows, cash_change, clock_label, controls, endpoints,
                 first_cash, fx_change, implementation_dates, summaries, tag_sizes, windows)


def ledger():
    def row(n, d, period, k, timing, delta, cut="yes"):
        return dict(event_id=f"E{n}", date=pd.Timestamp(d), period=period, kind=k,
                    timing=timing, cut=cut, expected="unknown", guidance="unknown",
                    delta_tn=delta, mpm="no")
    return tag_sizes(pd.DataFrame([
        row(1, "2025-03-28", "2025-Q2", "policy", "pre_close", -0.2),
        row(2, "2025-03-31", "2025-Q2", "schedule", "after_close", -0.2),
        row(3, "2025-04-01", "2025-04", "operation", "unknown", -0.2),
        row(4, "2025-07-01", "2025-Q3", "schedule", "pre_close", -0.25),
        row(5, "2025-09-30", "2025-Q4", "schedule", "pre_close", 0, "no"),
        row(6, "2026-12-25", "2027-Q1", "schedule", "after_close", -0.2),
    ]))


class Japan(unittest.TestCase):
    def setUp(self):
        self.r = ledger()
        self.i = pd.to_datetime(["2025-03-27", "2025-03-28", "2025-03-31", "2025-04-01",
                                 "2025-04-02", "2025-06-27", "2025-06-30", "2025-07-01",
                                 "2025-07-02", "2025-09-29", "2025-09-30", "2025-10-01",
                                 "2025-10-02", "2026-12-24"])
        self.m = pd.DataFrame(index=self.i)
        for term, step in zip(["5Y", "10Y", "20Y", "30Y"], [-.01, .01, .02, .04]):
            self.m[term] = .9 + step * np.arange(len(self.i))
        self.m["future_price"] = 100.0 - np.arange(len(self.i)) * .05
        self.m["contract"] = "20250600"
        self.m["future_source"] = "PST"
        self.m.loc[self.i[3]:, "contract"] = "20250900"
        self.fx = pd.Series(100.0 + np.arange(len(self.i)), index=self.i)
        self.rates = {"NY17": self.fx, "H10": self.fx.drop(self.i[3])}

    def test_sessions_and_holiday(self):
        d = self.i[2]
        self.assertEqual(endpoints(self.i, d, "D0"), (self.i[1], self.i[2]))
        self.assertEqual(endpoints(self.i, d, "D1"), (self.i[2], self.i[3]))
        self.assertEqual(endpoints(self.i, d, "D01"), (self.i[1], self.i[3]))
        holiday = pd.Timestamp("2025-03-29")
        self.assertTrue(pd.isna(endpoints(self.i, holiday, "D0")[1]))
        self.assertEqual(endpoints(self.i, holiday, "D1"), (self.i[1], self.i[2]))
        self.assertTrue(pd.isna(endpoints(self.i, holiday, "D01")[1]))
        for w in WINDOWS:
            self.assertTrue(pd.isna(endpoints(self.i, pd.Timestamp("2026-12-25"), w)[1]))

    def test_deltas_signs_units_rolls(self):
        a = cash_change(self.m, self.i[1], self.i[2])
        self.assertEqual([a[k] for k in CASH], [-1, 1, 2, 4, 3])
        self.assertEqual(a["future_points"], -.05)
        self.assertEqual(a["future_contract"], "202506")
        self.assertEqual(cash_change(self.m, self.i[1], self.i[3])["future_status"], "roll")
        self.m.loc[self.i[1], "future_price"] = np.nan
        self.assertTrue(np.isnan(cash_change(self.m, self.i[1], self.i[2])["future_points"]))
        a = fx_change(self.fx, self.i[1], "D01", "x")
        self.assertAlmostEqual(a["x_pct"], 2.0)
        self.fx.loc[self.i[1]] = np.nan
        self.assertTrue(np.isnan(fx_change(self.fx, self.i[1], "D01", "x")["x_pct"]))

    def test_same_expiry_different_source_is_missing(self):
        self.m.loc[self.i[1], "future_source"] = "fork"
        output = cash_change(self.m, self.i[1], self.i[2])
        self.assertEqual(output["future_status"], "source_boundary")
        self.assertTrue(np.isnan(output["future_points"]))
        self.assertEqual(output["10y_bp"], 1)

    def test_after_close_and_other_clocks(self):
        self.assertEqual(clock_label("at_close", "D0"), "at_fix")
        self.assertEqual(clock_label("at_close", "D1"), "first_post")
        self.assertEqual(clock_label("after_close", "D0"), "pre_news")
        self.assertEqual(clock_label("after_close", "D1"), "first_post")
        self.assertEqual(clock_label("unknown", "D0"), "timing_unverified")
        e = windows(self.m, self.rates, self.r)
        x = e[e.event_id.eq("E2") & e.window.eq("D1")].iloc[0]
        self.assertEqual(x.cash_end, self.i[3])
        self.assertEqual(x.h10_end, self.i[4])
        self.assertEqual(x.usdjpy_end, self.i[3])
        first = first_cash(e)
        self.assertEqual(first.event_id.tolist(), ["E1", "E2", "E4", "E6"])
        self.assertEqual(first.window.tolist(), ["D0", "D1", "D0", "D1"])
        self.assertTrue(pd.isna(first.iloc[-1].cash_end))

    def test_sizes(self):
        self.assertEqual(self.r.loc[self.r.near_200bn, "event_id"].tolist(), ["E2", "E4"])
        self.assertEqual(self.r.loc[self.r.exact_200bn, "event_id"].tolist(), ["E2"])
        extra = self.r.iloc[[3]].copy()
        extra["delta_tn"] = -.15
        self.assertTrue(tag_sizes(extra).near_200bn.all())
        extra["delta_tn"] = -.149
        self.assertFalse(tag_sizes(extra).near_200bn.any())

    def test_buckets(self):
        b = self.r.loc[self.r.event_id.isin(["E2", "E4"]), ["date", "period"]].copy()
        for k in ["le1", "gt1_le3", "gt3_le5", "gt5_le10", "gt10_le25", "gt25", "linker"]:
            b[k] = [300, 100 if k == "gt5_le10" else 300]
            b["change_" + k] = b[k].diff()
        b["nominal_total_bn"] = [1800, 1600]
        b["change_nominal_total_bn"] = b.nominal_total_bn.diff()
        e = windows(self.m, self.rates, self.r)
        result = bucket_windows(e, b)
        self.assertEqual(result.nominal_exact_200bn.sum(), 3)
        self.assertTrue(result.iloc[-1].nominal_exact_200bn)
        self.assertAlmostEqual(result.iloc[-1].nominal_minus_headline_bn, 50)

    def test_controls_exclude_intersections(self):
        g = pd.DataFrame([dict(start_date="2025-04-01", period="2025-Q2", before_tn=3,
                               after_tn=2.8, delta_tn=-.2, decision_date="2025-01-01", source_id="s")])
        proxy = implementation_dates(self.m, g)
        self.assertEqual(proxy.iloc[0].date, self.i[2])
        qe = controls(self.m, self.r, proxy).iloc[:3]  # synthetic Q1–Q3 only
        self.assertEqual(qe.no_cut.tolist(), [False, False, True])
        self.assertEqual(qe.no_event.tolist(), [False, False, False])
        self.assertEqual(qe.overlap_cut.tolist(), ["E1|E2|E3", "E4", ""])
        self.r.loc[self.r.event_id.isin(["E1", "E3"]), "expected"] = "yes"
        e, q, p = [windows(self.m, self.rates, o) for o in (self.r, qe, proxy)]
        z = summaries(e, q, p).set_index(["group", "window", "asset"])
        self.assertEqual(z.loc[("cuts", "D0", "10y_bp"), "n"], 4)
        self.assertEqual(z.loc[("cuts", "D0", "10y_bp"), "n_windows"], 5)
        self.assertEqual(z.loc[("near_200bn", "D01", "10s30s_bp"), "median"], 6)
        self.assertEqual(z.loc[("qe_no_event", "D0", "10y_bp"), "n"], 0)
        self.assertEqual(z.loc[("qe_no_cut_pre_exit", "D0", "10y_bp"), "n"], 0)
        self.assertEqual(z.loc[("qe_no_cut_post_exit", "D0", "10y_bp"), "n"], 1)
        self.assertEqual(z.loc[("cut_expected_yes", "D0", "10y_bp"), "n"], 2)
        self.assertEqual(z.loc[("cuts_ex_operation_expected_yes", "D0", "10y_bp"), "n"], 1)
        self.assertEqual(z.loc[("cut_schedule_expected_yes", "D0", "10y_bp"), "n"], 0)
        self.assertEqual(z.loc[("cut_schedule_expected_no", "D0", "10y_bp"), "n_windows"], 0)
        self.assertEqual(z.loc[("cut_schedule_expected_unknown", "D0", "10y_bp"), "n_windows"], 3)
        self.assertEqual(z.loc[("cut_schedule_expected_unknown", "D0", "10y_bp"), "n"], 2)


if __name__ == "__main__":
    unittest.main()
