"""The archive clock must keep late changes, withdrawals and initial gaps distinct."""

from datetime import date, timedelta
from decimal import Decimal

from audit_release import revision_checks
from revision_path import CUT, HERE, chart, differences, extra_url, narrow, summarize
from survey_vintages import index

CASE = dict(
    id="Q11",
    series="GACDFSA066MSFRBPHI",
    signal="938",
    decision="2022-04-29",
    scheduled="2022-01-07",
    reference="2021-12-01",
    end="2022-05-31",
    sealed_sign="1",
    same_side_dates="",
)
SCHED = date.fromisoformat(CASE["scheduled"])
DECIDE = date.fromisoformat(CASE["decision"])
END = date.fromisoformat(CASE["end"])
DAY = timedelta(days=1)


def test_initial_turn_can_vanish_before_schedule():
    signs = {SCHED - 2 * DAY: None, SCHED - DAY: 1, SCHED: 0, DECIDE: 0, END: 0, CUT: 1}
    path = summarize(CASE, signs)
    assert path["first_seen"] == SCHED - DAY
    assert path["first_stage"] == "later" and path["first_from_schedule"] == CUT
    assert path["switches"] == 2
    assert path["seen_through_cut_from"] == CUT


def test_temporary_turn_and_no_final_copy():
    signs = {SCHED: 0, DECIDE: 0, END: 1, CUT: 0}
    path = summarize(CASE, signs)
    assert path["first_stage"] == "by_end" and path["seen_through_cut_from"] is None
    signs[END] = 0
    assert summarize(CASE, signs)["first_stage"] == "unseen"
    signs[DECIDE] = 1
    assert summarize(CASE, signs)["first_stage"] == "by_decision"


def test_switch_can_precede_the_reporting_day():
    ref = date.fromisoformat(CASE["reference"])
    days = [SCHED + i * DAY for i in range(32)]
    extra = {}
    for i, d in enumerate(days):
        panel = {index(ref) - 6 + k: Decimal(i >= 11) * v for k, v in enumerate((1, 1, 0, 0, 0, 1, 1))}
        extra[CASE["series"], d, ref] = extra_url(CASE, d), "", panel
    anchors = {days[0]: 0, days[-1]: 1}
    partial, plan = narrow(CASE, anchors, {})
    assert partial == anchors and plan == [extra_url(CASE, days[-2])]
    refined, plan = narrow(CASE, anchors, extra)
    assert list(differences(refined)) == [(days[10], days[11])]
    assert len(plan) < 8


def test_reconcile_archived_turns():
    revision_checks()


def test_displayed_signs_and_lift():
    from xml.etree import ElementTree

    svg = chart()
    assert (HERE / "revision_path.svg").read_text() == svg
    root = ElementTree.fromstring(svg)
    assert len(root.findall(".//{*}circle")) == 14 + 13 + 14 + 13 + 23 + 6
    dates = [n.text for n in root.findall(".//{*}text") if n.text and n.text.startswith("2003-06-06")]
    assert len(dates) == 3
