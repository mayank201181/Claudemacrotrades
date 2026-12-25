"""Date-only tests on the original forward comparisons."""
from datetime import date, timedelta
from fractions import Fraction

import pytest

from alarm_windows import attribution, covered, match, overlaps, span
from audit_release import alarm_replay


def weekdays(n):
    start = date(2001, 1, 1)
    return [start+timedelta(days=i) for i in range(2*n) if i % 7 < 5][:n]


def test_market_starts_strictly_after_report_and_rv_requires_history():
    seq = weekdays(200)
    assert span(seq, seq[1], 63, False) == (seq[2], seq[2], seq[65])
    assert span(seq, seq[61], 21, True) is None
    assert span(seq, seq[62], 21, True) == (seq[0], seq[63], seq[84])
    assert span(seq, seq[73], 126, False) is None
    assert span(seq, seq[0]-timedelta(days=8), 21, False) is None
    assert not covered(seq[:50]+seq[56:], 0, 100)
    assert not covered(seq[::2], 0, 63)
    assert covered(seq, 0, 100)


def test_touching_ends_have_no_return_in_common():
    m = dict(from_date=10, end=31)
    assert not overlaps(m, dict(from_date=31, end=52))
    assert overlaps(m, dict(from_date=30, end=51))
    assert overlaps(m, dict(from_date=9, end=11))


def test_control_mass_and_drop_with_too_few_dates():
    def release(i, alarm):
        return dict(release=date(2001+i, 1, 10), phase="IP+", eligible=1, fresh=int(bool(alarm)),
                    required_turn=int(bool(alarm)), alarm=alarm)
    seq = weekdays(1800)
    items = [release(i, alarm) for i, alarm in enumerate(("hit", "false", "", "", ""))]
    rows = match(items, seq, "US2Y", 63)
    assert all(r["weight"] == Fraction(2, 3) and r["false_weight"] == Fraction(1, 3) for r in rows[2:])
    assert {r["role"] for r in match(items[:3], seq, "US2Y", 63)} == {"insufficient"}


def test_recover_counts_by_subtraction_without_prices():
    r = dict(n_matched=10, n_false_matched=6, expected_direction="down",
             matched_directional_share=.4, false_matched_directional_share=.5,
             control_directional_share=.2, false_control_directional_share=.25, directional_delta_pp=20)
    parts = attribution(r)
    assert parts["hits_in_direction"] == 1 and parts["hits_expected"] == .5
    assert parts["hits_contribution_pp"] == 5 and parts["false_contribution_pp"] == 15
    with pytest.raises(AssertionError):
        attribution(dict(r, matched_directional_share=.49))


def test_forward_windows_reconcile():
    alarm_replay()
