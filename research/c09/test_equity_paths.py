"""Matched terminal frequencies, move sizes and path signs remain distinct."""
from math import dist
from xml.etree import ElementTree

import pandas as pd
import pytest

from equity_paths import ROOT, load, locations, render
from evidence import move_sizes


@pytest.mark.parametrize("side", [1, -1])
def test_contributions_have_the_underlying_sign(side):
    rows = pd.DataFrame(dict(sample="discovery", unit="pct", decision=["d1", "d2", "d3"],
                             sign=side, hit=[True, True, False], change=[side, 2*side, -6*side],
                             adverse_extreme=[-1, 0, -6], favourable_extreme=[1, 2, 3]))
    result = move_sizes(rows)
    assert result["hit_contribution_pct"] == side
    assert result["miss_contribution_pct"] == -2*side
    assert result["move_mean"] == -side
    assert result["hits_with_opposite_close"] == result["misses_with_favourable_close"] == 1
    assert result["hit_opposite_move_median"] == -.5*side
    assert result["miss_favourable_move_median"] == 3*side


def test_five_distributions_use_every_published_episode():
    chart = (ROOT/"equity_paths.svg").read_text()
    assert render() == chart
    assert ElementTree.fromstring(chart).find("{http://www.w3.org/2000/svg}desc") is not None
    _, groups = load()
    for trial in groups.values():
        coords = list(locations(trial))
        assert len(coords) == len(trial)
        assert all(dist(a[:2], b[:2]) >= 11 for i, a in enumerate(coords) for b in coords[:i])
        assert all(abs(y) <= 44 for _, y, _, _ in coords)
