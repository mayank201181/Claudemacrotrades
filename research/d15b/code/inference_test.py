"""Offline exact enumerations on invented tiny panels. No downloaded data are used."""
from itertools import permutations, product
import unittest

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from grade import bh, grade
from payroll_chance import search
from vix_chance import tails, bound


class Inference(unittest.TestCase):
    def test_raw_annual(self):
        pools = [[0, 0, 1], [1, 0], [0, 1, 1, 1]]
        lower, upper = tails([np.mean(v) for v in pools])
        counts = np.array([sum(x) for x in product(*pools)])
        for k in range(4):
            self.assertAlmostEqual(lower[k], np.mean(counts <= k))
            self.assertAlmostEqual(upper[k], np.mean(counts >= k))

    def test_conditional_bound(self):
        cells = pd.DataFrame({'population': [9,10], 'up': [4,6], 'draw_n': [3,5]})
        for alpha in [.01, .05, .11, .25, 1/6]:
            mass = bound(cells, alpha)
            for i, (M, K, n) in enumerate(cells.values):
                ns = np.arange(n+1)
                dist = hypergeom(M, K, n)
                extreme = np.minimum(dist.cdf(ns), dist.sf(ns-1)) <= alpha+1e-13
                self.assertAlmostEqual(mass[i], dist.pmf(ns)[extreme].sum())

    def test_shared_ranks(self):
        # Repeat all permutations. Test nested eligibility and both directions.
        u = np.array(list(permutations(range(5))))
        a = np.array([True, False, True, False, True])
        b = np.array([False, False, True, True])
        groups = {(0, 1, 2, 3, 4): {(0, 2, a.tobytes()), (0, 3, a.tobytes())},
                  (0, 2, 3, 4): {(1, 3, b.tobytes()), (3, 4, (~b).tobytes())}}
        p = search(groups, u)
        for j, v in enumerate(u):
            got = []
            for idx, tests in groups.items():
                for start, stop, bits in tests:
                    y = np.frombuffer(bits, dtype=bool)
                    k = y[np.argsort(v[list(idx)])[start:stop]].sum()
                    got.append(hypergeom.sf(k-1, len(idx), y.sum(), stop-start))
            self.assertAlmostEqual(min(got), p[j])

    def test_bh_and_strict_thresholds(self):
        np.testing.assert_allclose(bh([.6,.04,.03]), [.6,.06,.06])
        np.testing.assert_allclose(bh([.04,.8,.9]), [.12,.9,.9])
        self.assertEqual(grade(1, True, .049, .1), 'A')
        self.assertEqual(grade(1, True, .05, .1), 'B')
        self.assertEqual(grade(1, False, .05, .1), 'C')
        self.assertEqual(grade(-1, True, .001, .003), 'D')
        self.assertEqual(grade(0, True, .001, .003), 'C')


if __name__ == '__main__':
    unittest.main()
