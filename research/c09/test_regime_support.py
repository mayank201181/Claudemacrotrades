"""Check that dates and weights explain the registered splits without reassignment."""

from fractions import Fraction
from xml.etree import ElementTree

from audit_release import regime_checks
from regime_picture import chart
from regime_support import HERE, build, detail, encode


def point(day, hit, fresh=True, state="1", turn="1", trend="bear"):
    return dict(
        date=day,
        hit=str(hit),
        phase="IP-",
        trend=trend,
        fed="pause",
        vix="high_vix",
        status="fresh" if fresh else ("continuing" if state == turn == "1" else "off"),
        state=state,
        releases=turn,
    )


def test_comparing_two_cases_with_each_other_cannot_explain_net_lift():
    group = [point("2000-02-29", 1), point("2001-02-28", 0)]
    assert all(r["contribution_pp"] == 0 and not r["variable"] for r in detail(group, group, 2))
    extra = point("2002-02-28", 0, False, "0", "1", "bull")
    a, b = detail(group, [*group, extra], 2)
    assert a["different_dates"] == extra["date"] and b["different_dates"] == ""
    assert a["contribution_pp"] == a["turn_only_pp"] == a["opposite_trend_pp"] == Fraction(100, 6)
    assert a["variable"] == b["variable"] == 1 and not a["both_spare_signs"]
    assert b["contribution_pp"] == 0


def test_free_same_outcome_dates_and_absent_spare_dates_are_distinct():
    case = point("2001-02-28", 1)
    other = point("2002-02-28", 1, False)
    (only,) = detail([case], [case], 1)
    (same,) = detail([case], [case, other], 1)
    assert not only["spare"] and same["spare"] == 1
    assert not only["variable"] and not same["variable"]
    assert only["contribution_pp"] == same["contribution_pp"] == 0


def test_miss_and_opposite_controls():
    r = point("2012-03-30", 0)
    pool = [
        r,
        point("2013-03-28", 0, False),
        point("2014-03-31", 1, False, "0", "0"),
        point("2015-03-31", 1, False, "1", "0"),
        point("2016-03-31", 1, False),
    ]
    (rec,) = detail([r], pool, 1)
    assert rec["both_spare_signs"] == rec["variable"] == 1
    assert rec["neither_pp"] == rec["state_only_pp"] == rec["repeat_pp"] == -20
    assert rec["contribution_pp"] == -60 and rec["opposite_trend_pp"] == 0


def test_public_weights_and_cases():
    regime_checks()
    outputs = build()
    for name, values in zip(("regime_support", "regime_cases", "regime_weights"), outputs, strict=True):
        assert encode(values) == (HERE / (name + ".csv")).read_bytes()
    active = [r for r in outputs[0] if r["regime"] == "high_vix"]
    assert sum(r["spare"] >= 5 for r in active) == 4
    assert {r["id"] for r in active if r["variable"] >= 5} == {"Q01", "Q18"}
    assert not any(r["both_spare_signs"] >= 5 for r in active)
    assert [sum(r[k] for r in active) for k in ("episodes", "spare", "variable", "both_spare_signs")] == [
        72,
        53,
        37,
        19,
    ]


def test_chart_and_dates():
    svg = chart()
    assert svg == (HERE / "regime_q09.svg").read_text()
    labels = [r.text for r in ElementTree.fromstring(svg).findall(".//{*}text")]
    assert labels.count("+10 pp") == 2 and labels.count("0 pp") == 3
    assert {"Aug 1997", "Aug 2007", "Feb 2018, Feb 2025", "2 / 5", "4/5   80.0%"} <= set(labels)
