"""Offline checks for the Asia flows supplement."""
from datetime import date, timedelta

import numpy as np
import pytest

from asiaflows import build
from asiaflows import history as h


def test_seed_stops_before_live_and_does_not_repair_a_gap():
    flow = h.join_rows("kr_foreign_kospi", [("2019-01-02", 1., "2019-01-02")], "Naver")
    assert len(flow.days) == 3464
    assert h.iso(flow.days[0]) == "2005-01-03"
    assert np.isnan(flow.values).sum() == 13
    assert flow.values[0] == 96.85
    assert h.iso(flow.days[-2]) == "2018-12-28"
    day = h.iso(flow.days[-2])
    overlap = h.join_rows("kr_foreign_kospi", [(day, None, day)], "Naver")
    assert len(overlap.days) == 3463 and np.isnan(overlap.values[-1])
    with pytest.raises(ValueError):
        h.join_rows("test", [(day, 1, "2001-01-01")], "test")


@pytest.mark.parametrize("weekly,span,minimum,width", [(False, 250, 120, 5), (True, 52, 30, 4)])
def test_scale_before_window_and_limited_to_trailing_slots(weekly, span, minimum, width):
    values = [1.] * (minimum + width - 1) + [-3.] * width
    amounts, size = h.window(values, width, weekly)
    assert np.isnan(size[-2]) and size[-1] == 3
    assert amounts[-1] == -3 * width
    more = h.window(values + [1e6] * 10, width, weekly)
    np.testing.assert_equal(more[1][:len(size)], size)
    assert h.window([1e6] + [1] * (span + width - 1) + [-3] * width, width, weekly)[1][-1] == 3
    values[width] = None
    assert np.isnan(h.window(values, width, weekly)[1][-1])
    assert np.isnan(h.window([0] * (minimum + width) + [1] * width, width, weekly)[1][-1])


@pytest.mark.parametrize("freq", list(h.WINDOWS))
def test_sums_match_tab_and_no_window_can_jump_a_missing_report(freq):
    values = [round((i % 23 - 11) / 17, 2) for i in range(576)]
    values[311] = None
    for w in h.WINDOWS[freq]:
        sums, size = h.window(values, w, freq == "weekly")
        np.testing.assert_equal(sums, np.asarray(build.rolling(values, w), dtype=float))
        assert np.isnan(size[311:311+w]).all()
        assert np.isfinite(size[311+w])


def test_prior_only_same_side_midrank_and_minimum():
    a = np.array([1.] * 90 + [-1.] * 20 + [-2.] * 20 + [-4.] * 20 + [-2.])
    assert h.percentile(a, a) == (50, 60)
    assert h.percentile(a, a, 91) == (None, 59)
    assert h.percentile(-a, -a) == (50, 60)
    ratio = np.full(len(a), 1.)
    ratio[-1] = 1.01
    assert h.percentile(ratio, a) == (100, 60)
    ratio[-2] = np.nan
    assert h.percentile(ratio, a) == (None, 59)
    a[-1] = 0
    assert h.percentile(a, a) == (None, 0)


def test_exact_edges_disjoint_times_and_episode_peaks():
    sizes = np.array([.1, .5, 1, 2, 3] * 2 + [0., np.nan])
    a = np.array([-1.] * 5 + [1.] * 5 + [0., 1.])
    assert h.bands(a, sizes).tolist() == [*range(10), -1, -1]
    assert h.separate([0, 1, 4, 5, 8, 9, 14], 5).tolist() == [0, 5, 14]
    a = np.array([-1., -1., 1., -1., 1., -1., 1.])
    assert h.episodes(a, np.array([2., 3., 4., 3., .4, 5., 10.]), 3) == [[5, 4], [2, 1]]
    assert h.episodes(a, np.array([2., 3., 4., 3., .4, .1, 10.]), 3) == [[2, 1], [1, 3]]
