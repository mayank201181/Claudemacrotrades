"""As-of spread audit with synthetic series and the public provenance records."""
from datetime import date, timedelta
from decimal import Decimal

from audit_release import curve_replay
from curve_vintages import agreement, sign, supplement, window
from h15_issues import numeric, tabular

ISSUE = date(2013, 8, 7)


def test_preserve_signed_neutralities_and_missing_months():
    x = [4, 3, 2, 1, 2, 3, 4]
    assert sign(x, 1) == 1 and sign(x, -1) == -1
    assert sign([1]*7, 1) == 0
    dates = window(ISSUE)
    assert dates[0] == date(2013, 1, 1) and dates[-1] == date(2013, 7, 1)
    data = dict(zip(dates, x, strict=True))
    partial = dict(list(data.items())[:-1])
    assert agreement(partial, data, dates, 1) == (6, "", "")
    assert agreement({**data, dates[0]: 5}, data, dates, 1) == (7, 6, 1)


def test_no_backfill_from_a_later_edition():
    code = "GS2"
    ref = window(ISSUE)[-1]
    records = {(code, ISSUE): {}}
    def board(delta, value):
        return {ISSUE: (ISSUE+timedelta(days=delta), ref, {code: value})}
    assert not supplement(ISSUE, code, records, board(1, 4))
    assert not supplement(ISSUE, code, records, board(-1, None))
    assert supplement(ISSUE, code, records, board(0, 4)) == {ref: 4}


def test_monthly_column_and_nominal_before_real():
    assert numeric("n.a.") is None and numeric("") is None
    header = '<th id="col8">2013<br>Jul</th>Treasury constant maturities'
    def row(name, value):
        return f"<tr><th>{name}</th>"+"<td>0</td>"*7+f"<td>&nbsp;{value}</td></tr>"
    t, values = tabular(header+row("3-month", 1)+row("2-year", 3)+row("10-year", 2)+
                        row("10-year", 9)+row("Baa", "n.a."))
    assert t == date(2013, 7, 1)
    assert values == {"GS3M": Decimal(1), "GS2": Decimal(3), "GS10": Decimal(2), "BAA": None}


def test_dated_records():
    curve_replay()
