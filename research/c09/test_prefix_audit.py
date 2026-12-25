"""A cutoff includes only released, finished reference months."""
import pandas as pd

from audit_prefix import prefixes
from audit_release import publication_prefixes
from signals import calculate, regular


def history(dates):
    return pd.DataFrame(dict(
        date=pd.date_range("2024-01-01", periods=len(dates), freq="MS"),
        available=pd.to_datetime(dates), value=range(len(dates)), eligible=1))


def test_common_publication_and_explicit_hole():
    x = history(["2024-02-09", "2024-04-05", "2024-04-05", "2024-05-07", "2024-06-10"])
    x = x.drop(index=3)
    checks = list(prefixes(x, pd.Timestamp("2024-01-01")))
    assert len(checks) == 3
    assert [len(t) for d, t, rebuilt in checks] == [1, 3, 5]
    assert pd.isna(checks[-1][1].iloc[3].value)
    for d, t, rebuilt in checks:
        assert not rebuilt
        # Padding a later missing month can promote whole numbers to floats.
        # Values, dates and the actual calculated signs must still match.
        rebuilt_table = regular(x, pd.Timestamp("2024-01-01"), d)
        pd.testing.assert_frame_equal(t, rebuilt_table, check_dtype=False)
        pd.testing.assert_frame_equal(calculate(t, "level", "50", end=d),
                                      calculate(rebuilt_table, "level", "50", end=d))


def test_out_of_order_release_excludes_pending_month():
    x = history(["2024-02-09", "2024-04-15", "2024-04-05"])
    checks = list(prefixes(x, pd.Timestamp("2024-01-01")))
    assert all(rebuilt for d, t, rebuilt in checks)
    assert pd.isna(checks[1][1].iloc[1].value)
    assert checks[1][1].iloc[2].value == 2
    assert checks[2][1].iloc[1].value == 1


def test_incomplete_month_does_not_enter_early():
    x = history(["2024-01-28", "2024-02-29"])
    first, last = prefixes(x, pd.Timestamp("2024-01-01"))
    assert first[2] and first[1].empty and not last[2] and len(last[1]) == 2


def test_each_clock_linked_to_original_inventory():
    publication_prefixes()
