import datetime as dt

from cftc_live.build import expected_report, pct_rank, zscore


def test_pct_rank_ends():
    assert pct_rank([1, 2, 3, 4, 5]) == 100.0
    assert pct_rank([5, 4, 3, 2, 1]) == 0.0
    assert pct_rank([1, 3, 2]) == 50.0


def test_zscore():
    assert zscore([0] * 9 + [1]) == 2.85
    assert zscore([0] * 8 + [1]) is None  # fewer than 10 points
    assert zscore([1] * 12) is None


def test_expected_report():
    # Friday 11 Dec 2026 21:00 UTC: the Tue 8 Dec report is out.
    assert expected_report(dt.datetime(2026, 12, 11, 21, 0, tzinfo=dt.timezone.utc))[0] == '2026-12-08'
    # Friday 11 Dec 2026 19:00 UTC: not yet, the previous Tuesday.
    assert expected_report(dt.datetime(2026, 12, 11, 19, 0, tzinfo=dt.timezone.utc))[0] == '2026-12-01'
