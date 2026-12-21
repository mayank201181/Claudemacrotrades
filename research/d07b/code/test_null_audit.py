"""Check the independent finite-population calculation against exhaustive tiny pools."""
from itertools import combinations, product

import numpy as np
import pytest

from null_audit import cell_size, distribution, exact_tail, grid_tail


@pytest.mark.parametrize('bins,k', [([-4, -1, 1, 1, 7], 1), ([-4, -1, 1, 1, 7], 3),
                                    ([3, 3, 3, 3], 3), ([0, 2, 3, 3, 4], 5), ([-2, 6], 4)])
def test_subset_mass(bins, k):
    lo, pmf = distribution(np.array(bins), k)
    groups = combinations(bins, k) if k <= len(bins) else product(bins, repeat=k)
    hist = np.bincount([sum(g)-lo for g in groups], minlength=len(pmf))
    assert hist.sum() == cell_size(bins, k)
    np.testing.assert_allclose(pmf, hist/hist.sum(), rtol=1e-12, atol=1e-13)


def test_tail_with_ties_and_replacement():
    xs = [np.array([-.0144, .0019, .0037, .005, .005]), np.array([-.0026, .0001])]
    groups = [(xs[0], 2), (xs[1], 3)]
    ref = np.array([sum(l)+sum(r) for l in combinations(xs[0], 2) for r in product(xs[1], repeat=3)])
    for t in np.append(ref[::7], [-1., 0., 1.]):
        n = exact_tail(groups, t)
        assert n == sum(ref >= t-1e-10)
        lo, hi = grid_tail(groups, t)
        assert lo - 1e-12 <= n/len(ref) <= hi + 1e-12
