"""Boundary checks for the independent replica, using synthetic data only."""
import math
import unittest

import numpy as np
import pandas as pd

if __package__:
    from . import joint_replication as rep
else:
    import joint_replication as rep


class JointReplicaTests(unittest.TestCase):
    def test_release_after_entry_through_expiry(self):
        days = pd.to_datetime(np.arange(4), unit="D")
        releases = pd.DataFrame(dict(available=days, direction=[1, -1, 1, -1],
                                     eligible=[False, True, False, True]))
        bounds = rep.release_bounds(releases, days[:2], days[1:3])
        hits, strict = rep.print_hits(releases, bounds, 1, None)
        np.testing.assert_array_equal(hits, [False, True])
        np.testing.assert_array_equal(strict, [True, False])
        cohort = rep.Eligible(hits, np.arange(2), 1, (releases, bounds), None, days)
        rep.check_publication_dates(cohort, False)
        bounds[0, 0] = 0  # Include the entry-day release.
        with self.assertRaises(ValueError):
            rep.check_publication_dates(cohort, False)

    def test_neff_includes_truncated_edges(self):
        hits = np.repeat([True, False, True], [4, 12, 3])
        p, w = hits.mean(), 4
        edge_counts = np.convolve(hits - p, np.ones(w), mode="full")
        expected = p * (1-p) * len(hits)**2 * w / (edge_counts @ edge_counts)
        self.assertAlmostEqual(expected, rep.effective(hits, w), places=12)
        self.assertTrue(math.isnan(rep.effective(hits[:7], w)))
        self.assertTrue(math.isnan(rep.effective(~hits[4:16], w)))

    def test_wrapped_paired_blocks_truncate_final_draw(self):
        matrix = np.array([[1,1,1,1], [1,0,1,0], [1,1,0,0], [1,0,0,0], [1,1,1,1]])
        summed = rep.blocks(matrix, np.array([[4, 8]], dtype=np.uint64), 3)
        np.testing.assert_array_equal(summed[0], matrix[[4, 0, 1, 3, 4]].sum(axis=0))

    def test_volatility_draws_retain_fixed_strata(self):
        matrix = np.array([[1,1,1,1], [1,1,1,1], [1,1,0,0], [1,0,1,0]])
        bins, selected = np.array([0, 0, 24, 24]), np.array([True, False, False, True])
        outcomes = rep.vol_draws(matrix, selected, bins)
        self.assertEqual(set(map(tuple, outcomes)), {(2, 1, 2, 1), (2, 2, 1, 1)})
        np.testing.assert_array_equal(outcomes, rep.vol_draws(matrix, selected, bins))

    def test_tied_volatility_thresholds_go_to_lower_bin(self):
        ranks = rep.volatility_bins(np.ones(12), 3, False, np.arange(9))
        np.testing.assert_array_equal(ranks, np.zeros(9))

    def test_zero_joint_change_can_have_offsetting_terms(self):
        x = rep.jix([10, 3, 6, 0]) - rep.jix([10, 1, 1, 0])
        self.assertEqual(x[0], 0)
        self.assertGreater(x[1], 0)
        self.assertEqual(x[1], -x[2])
        constant = np.zeros(rep.R)
        self.assertEqual(rep.midrank(constant, 0), 50)
        self.assertEqual(rep.rank_p(constant, 0), 1)

    def test_audit_flags_missing_vs_zero_and_exact_counts(self):
        fields = rep.COUNTS + rep.POINTS + rep.BOOT + rep.NULL + rep.OVERLAP + rep.DETAIL["tail"]
        row = dict.fromkeys(fields + rep.KEY, "0")
        row.update(status="DESCRIPTIVE", grid="tail", event_window="mask", freq="M",
                   series="A", target="B", pair="", instrument="", window="mask",
                   regime="", neff="", joint_lo="")
        observed = dict(row, neff="nan", joint_lo="0", a_cond="1e-13")
        _, errors = rep.inspect_cell(row, observed)
        self.assertEqual(set(errors), {"joint_lo", "a_cond"})


if __name__ == "__main__":
    unittest.main()
