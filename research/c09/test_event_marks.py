"""Only synthetic prices and the published date checks."""

from datetime import date, timedelta
import math
import statistics

from audit_release import event_marks
from event_marks import dollar, previous, scale, stock

DAY = timedelta(days=1)


def test_stock_strict_recovery_last_tied_low_and_first_breach():
    days = [date(2002, 1, 1) + i * DAY for i in range(24)]
    series = dict(zip(days, [10.0] + [9.8] * 18 + [9, 9, 9.2, 9.8, 9.81], strict=True))
    p, b, bottom = days[0], days[19], days[20]
    assert stock(series, days, p, b, bottom) == "same"
    assert stock(series, days, p, b, b) == "trough"
    series[days[-2]] = 9.81
    assert stock(series, days, p, b, bottom) == "earlier"
    series[days[8]] = 10
    assert stock(series, days, p, b, bottom) == "high_or_breach"


def test_dollar_confirmation_before_or_after_cancellation():
    days = [date(2002, 1, 1) + i * DAY for i in range(24)]
    s, t = days[0], days[21]
    series = dict(zip(days, [1.0] * 21 + [1.2, 1.18, 1.13], strict=True))
    assert dollar(series, days, s, t, 21, 0.01) == ("same", None)
    series[days[-2]] = 1.2
    assert dollar(series, days, s, t, 21, 0.01) == ("cancelled", days[-2])
    series[days[-2]] = 1.14
    assert dollar(series, days, s, t, 21, 0.01) == ("earlier", days[-2])
    assert dollar(series, days, s, t, 21, 0.03) == ("size", None)


def test_dollar_scale_uses_only_adjacent_original_weekdays():
    end = date(2024, 1, 8)
    assert previous(end) == date(2024, 1, 5)
    dates = [end - i * DAY for i in range(370, -6, -1) if (end - i * DAY).weekday() < 5 and i != 7]
    series = {d: math.exp((n % 4) / 100) for n, d in enumerate(dates)}
    expected = [
        math.log(series[b] / series[a])
        for a, b in zip(dates, dates[1:])
        if end - 365 * DAY < b <= end and (b - a).days == (3 if b.weekday() == 0 else 1)
    ]
    assert math.isclose(scale(series, dates, end), statistics.stdev(expected), abs_tol=1e-15)


def test_covered_extremes_in_release():
    event_marks()
