"""Public dates, inclusive endpoints, transitive first fires and linked anchors."""
from datetime import date

from alarm_dates import DAY, HERE, WORK, alarm, chains, event_link, render

D = date(2000, 1, 1)


def test_first_release_precedes_exclusions():
    assert list(chains([])) == []
    cluster = [D, D+270*DAY, D+540*DAY]
    assert list(chains(cluster+[D+811*DAY])) == [cluster, [D+811*DAY]]
    covered = {D+i*DAY for i in range(30, 271)}
    for d in (30, 270):
        target = D+d*DAY
        assert alarm(D, "IP+", covered, [D+29*DAY, target]) == (True, "hit", target)
    assert alarm(D, "IP+", covered, [D+29*DAY, D+271*DAY]) == (True, "false", None)
    assert alarm(D, "", set(), []) == (False, "no_phase", None)
    assert alarm(D, "IP+", covered-{D+170*DAY}, [D+30*DAY]) == (False, "incomplete", None)


def test_event_eligibility_and_previous_day():
    reports = sorted(D-j*DAY for j in [30, 60, 90, 120, 150, 180, 270])
    reports.extend([D-29*DAY])
    dates = [D-10*DAY, D]
    periods = ["IP-", ""]
    episodes = [{"event": "1999-12-31", "cluster_end": "2000-01-01"}]
    assert event_link(D, reports, dates, periods, episodes) == (7, "later_in_cluster", "1999-12-31")
    assert event_link(D, reports[1:], dates, periods, episodes) == (6, "few_reports", "")
    assert event_link(D, reports, dates, periods[::-1], episodes) == (7, "no_phase", "")
    assert event_link(None, reports, dates, periods, episodes) == ("", "", "")


def test_every_original_assignment():
    assert render(WORK) == (HERE/"alarm_dates.csv").read_bytes()
