"""C06 Trend statistics boundaries. The inputs are unitless synthetic values."""
import datetime as dt

from scripts.trendlabels import trend_stats

DAY = dt.datetime.strptime(str(20261216), "%Y%m%d").date()


def record(day, p, s, **kw):
    return {"date": DAY + dt.timedelta(days=day), "primary": p, "short": s,
            "ma20": 1, "ma35": 1, "ma5": 2, "level": 2, "spread_atr": 1, **kw}


def test_bp_differences_have_no_zero_denominator():
    aligned = trend_stats.stats([record(0, 1, 1, ma35=0)], "bp")
    counter = trend_stats.stats([record(0, -1, 1, ma20=0)], "rates")
    assert aligned["gap"] == 2 and counter["close_vs_ma20"] == 200
    assert trend_stats.stats([record(0, 1, 1, ma35=0)], "fx") is None


def test_flat_primary_is_neither_alignment_nor_reversal():
    rows = [record(0, -1, 1), record(1, 0, 1)]
    assert trend_stats.stats(rows, "bp") is None
    rows.append(record(2, -1, 1))
    stats = trend_stats.stats(rows, "bp")
    assert stats["episodes"] == stats["flipped"] == 0
    rows.extend([record(3, 1, 1), record(4, -1, 1)])
    assert trend_stats.stats(rows, "bp")["flipped"] == 1
