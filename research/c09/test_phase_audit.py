"""Ties, skipped reference months and vintage-sensitive comparator labels."""
from datetime import date, timedelta

from audit_release import phase_replay
from phase_audit import Point, compare_cli, month, monthly, pick

DAY = timedelta(days=1)


def test_same_day_release_and_absent_reference():
    issue = date(2025, 12, 23)
    refs = [date(2025, m, 28) for m in (7, 10, 11)]
    ledger = {month(d): (d, issue if d.month > 7 else date(2025, 8, 1), d.month) for d in refs}
    points = monthly(ledger)
    assert points[issue].ref == refs[-1] and points[issue].direction is None
    del ledger[month(refs[-1])]
    assert monthly(ledger)[issue].direction == 1


def test_prior_day_and_exact_age():
    d = date(2020, 1, 2)
    data = {k: ([], {}) for k in ("IP", "PMI", "CLI", "EQ")}
    data["IP"] = ([d], {d: Point(d, d, None, None, -1)})
    newer = d+DAY
    data["CLI"] = ([newer], {newer: Point(newer, newer, None, None, 0)})
    assert pick(data, d-DAY)[0] == ""
    assert pick(data, d)[2] == "CLI_absent"
    assert pick(data, d+75*DAY)[0::2] == ("IP-", "CLI_tie")
    assert pick(data, d+76*DAY)[0] == ""
    data["EQ"] = data["IP"]
    data["IP"] = ([], {})
    assert pick(data, d+10*DAY)[0] == "EQ-" and not pick(data, d+11*DAY)[0]


def test_compare_initial_and_current_does_not_replace_either():
    r = Point(date(2023, 3, 31), date(2023, 5, 1), date(2022, 12, 31), date(2023, 2, 1), 1)
    k = month(r.ref)
    table = {r.issue: {k: 3, k-3: 4}, r.prior_issue: {k-3: 2}}
    assert compare_cli(table, r) == (r.issue, -1)
    assert r.direction == 1


def test_public_phase_uses():
    phase_replay()
