"""Preannounced dates remain distinct from revised schedules and early finishes."""
from datetime import date

from research.c14.calendar_boj import boj


def test_boj_forward_notices_are_vintaged():
    rows, windows = [], []
    boj(lambda *args: rows.append(args), lambda *args: windows.append(args))
    assert windows == [("JP", "meeting", "2006-07-01", "2015-12-17")]
    assert len(rows) == 136  # 133 original slots, two replacement dates and July 2020
    table = {row[3]: row for row in rows}
    assert len(table) == len(rows)
    for cc, kind, known, day, label, source, *_ in rows:
        assert cc == "JP" and kind == "meeting" and source.startswith("BoJ-")
        assert known < day and date.fromisoformat(day).weekday() < 5
    assert table["2010-11-16"][6] == "2010-10-29"
    assert table["2010-11-05"][2] == "2010-10-29"
    assert table["2011-03-15"][6] == "2011-03-15"
    assert "2011-03-14" not in table
    assert "2011-08-04" not in table
    assert "2020-07-22" not in table
    assert table["2020-07-15"][2] == "2019-12-20"
