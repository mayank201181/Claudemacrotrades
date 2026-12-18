"""Checks for post-scan timing, overlap attribution and the freshness window."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c13.outcomes import Tape, day_num, iso
from . import h4


def _fixture(date="2014-03-18"):
    i = 70
    base = day_num(date) - i
    prices = np.linspace(81., 122., 100) + 1.2*np.sin(np.arange(100))
    tape = Tape(np.arange(base, base+100), prices, "%")
    row = SimpleNamespace(entry_date=iso(tape.days[i]), sd60=tape.sd[i-1],
                          **{f"r{h}": 100*(prices[i+h]/107. - 1.) for h in h4.HORIZONS})
    return tape, i, row


def test_delayed_entry_clock_and_risk():
    tape, i, row = _fixture()
    result = h4.timing(tape, row)
    v = tape.values
    for h in h4.HORIZONS:
        def move(l, r, risk):
            return 100.*(v[i+r]/v[i+l] - 1.) / (np.sqrt(h)*tape.sd[i+risk])

        assert result[f"bar{h}"] == pytest.approx(getattr(row, f"r{h}") / np.sqrt(h) / row.sd60)
        assert result[f"close{h}"] == pytest.approx(move(0, h, 0))
        assert result[f"close_fixed{h}"] == pytest.approx(move(0, h, -1))
        assert result[f"next{h}"] == pytest.approx(move(1, h+1, 1))
        assert result[f"next_fixed{h}"] == pytest.approx(move(1, h+1, -1))
        assert result[f"residual{h}"] == pytest.approx(move(1, h, -1))
    assert result["next_date"] == "2014-03-19"
    assert result["exit10"] == "2014-03-28"


def test_reject_wrong_scale_shifted_market_year_and_mismatched_endpoints():
    tape, _, row = _fixture()
    row.sd60 *= 1.1
    with pytest.raises(ValueError, match="risk"):
        h4.timing(tape, row)
    tape, _, row = _fixture()
    row.r5 += .05
    with pytest.raises(ValueError, match="endpoints"):
        h4.timing(tape, row)
    tape, _, row = _fixture("2012-12-31")
    with pytest.raises(ValueError, match="market-year"):
        h4.timing(tape, row)


def test_connected_intervals_include_transitive_overlap_and_nested_exits():
    starts = pd.Series(list("abcfil"))
    exits = pd.Series(list("dceijk"))
    with pytest.raises(ValueError):
        h4.episodes(starts, exits)
    exits = pd.Series(list("dcejkm"))
    assert h4.episodes(starts, exits).tolist() == [1, 1, 1, 2, 2, 3]
    assert h4.episodes(pd.Series(list("ace")), pd.Series(list("ceg"))).tolist() == [1, 1, 1]
    with pytest.raises(ValueError):
        h4.episodes(starts[::-1], exits)


def test_ideal_publication_overlap_respects_local_date_and_exact_expiry():
    start = pd.Timestamp("2020-01-01 22:07Z")
    assert h4.morning_possible(start, start + pd.Timedelta(minutes=1))
    assert not h4.morning_possible(start - pd.Timedelta(hours=4), start)
    assert h4.morning_possible(start - pd.Timedelta(hours=4), start + pd.Timedelta(seconds=1))
    later = start + pd.Timedelta(minutes=34)
    assert not h4.morning_possible(later, later + pd.Timedelta(hours=4))
    assert h4.morning_possible(later, later + pd.Timedelta(days=1))


def test_half_boundary_preserves_tied_dates_and_missing_paths():
    events = pd.DataFrame(dict(entry_date=["a", "b", "b", "b", "c"],
                               bar2=[3., -3., -2., -1., 2.], bar5=[1., -2., 3., 2., 0.],
                               bar10=[1., 2., 3., np.nan, np.nan]))
    report = h4.stats(events, "bar")
    assert report["n10"] == 3 and report["dates10"] == 2
    assert report["first_median5"] == 1. and report["second_median5"] == 1.
    assert report["median2"] == -1. and report["date_median2"] == 2.
    assert (report["up5"], report["down5"]) == (3, 1)
