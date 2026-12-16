"""Boundary tests for the retrospective weekly loss screen."""
import numpy as np
import pandas as pd

from analogs.summary import _choose


def test_unusable_candidate_cannot_block_the_first_complete_episode():
    days = pd.bdate_range(end=pd.to_datetime(str(20261216)), periods=340)
    # The break before index 80 invalidates the first 60-close risk
    # window. A complete window starts after the break for the next candidate.
    days = days.delete(slice(80, 100))
    path = pd.Series(np.linspace(1., 2., len(days)), index=days)
    sd = np.ones(len(path))
    five = np.ones(len(path))
    twenty = five.copy()
    five[[120, 160, -1]] = [-2., -2., -1.]
    twenty[[120, 160, -1]] = [-2., -2., -1.]
    picks, sample, _ = _choose(path, sd, five, twenty, 25)
    assert (picks, sample) == ([160], "BOTH")
