"""Daily release checks use printed dates, exact columns and genuine availability."""
from datetime import date
from decimal import Decimal

from audit_release import slope_replay
from slope_history import DAY, PAIR, asof, fixed_week, read_week, tabular_week


def test_fixed_holiday_column():
    def line(prefix, *cells):
        return prefix.ljust(23)+"".join(str(c).rjust(8) for c in cells)
    raw = "\n".join([
        line("", *([2005]*5))+"  Week Ending", "", line("Instruments", *(["Dec"]*5)),
        line("", "26*", "27", "28", "29", "30"), "Treasury constant maturities",
        line("2-year", "", 1, 2, 3, 4), line("10-year", "", 9, 8, 7, 6)])
    days, fields = fixed_week(raw)
    assert days[0] == date(2005, 12, 26)
    assert fields == [[None, 9, 8, 7, 6], [None, 1, 2, 3, 4]]
    content = ("<title>FRB Selected Interest Rates -- January 3, 2006</title><pre>"+raw+"</pre>").encode()
    issue, monday, pairs, _ = read_week(content)
    assert issue == date(2006, 1, 3) and monday not in pairs
    assert pairs[date(2005, 12, 29)] == (7, 3)


def test_week_stops_before_average_and_real_columns():
    raw = "".join(f'<th id="col{i}">2014<br>Apr<br>{20+i}*</th>' for i in range(1, 6))
    raw += "Treasury constant maturities"
    for term, k in (("10-year", 1), ("2-year", 2), ("10-year", 3)):
        raw += f"<tr><th>{term}</th>"+f"<td>{k}</td>"*5+"<td>9</td>"*3+"</tr>"
    days, fields = tabular_week(raw)
    assert days[-1] == date(2014, 4, 25)
    assert fields == [[1]*5, [2]*5]


def test_delayed_components_do_not_overwrite_timely_direct_spread():
    day = date(2021, 12, 31)
    obs, earlier, data = day-DAY, day-2*DAY, {}
    for code, value in zip(PAIR, (2, 1), strict=True):
        data[code, day] = obs-10*DAY, {earlier: Decimal(1)}
        data[code, day+DAY] = obs-10*DAY, {obs: Decimal(value)}
    data["T10Y2Y", day] = obs-10*DAY, {obs: Decimal(1)}
    visited = set()
    result = asof(data, visited, day, obs, (2, 1))
    assert visited == set(data)
    assert result["pair_last"] == earlier and result["pair_last_positive"] == 0
    assert result["pair_wait_days"] == 1 and result["pair_at_decision"] == 0
    assert result["spread_at_decision"] == result["spread_equal"] == result["spread_positive"] == 1


def test_reconcile_publication_coverage():
    slope_replay()
