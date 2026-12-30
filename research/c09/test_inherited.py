"""Coverage checks on original monthly calendars and archived job postings."""
from datetime import date, timedelta

from audit_release import inherited_replay
from inherited import dated_months, postings, start


def test_schedules_keep_latest_reference_and_unverified_month():
    k = 2020*12
    rows = [dict(date=str(start(k+i)), available=str(start(k+max(1+i, 8))),
                 eligible=str(int(i != 2)), vintage="first") for i in range(9)]
    # The first reference is too late for a standalone reading but valid as a lag.
    assert dated_months(rows) == {start(k+8): (start(k+7), 0), start(k+9): (start(k+8), 0)}
    assert not dated_months(rows[:4]+rows[5:])


def test_old_style_and_current_adjusted_paths(tmp_path):
    path = tmp_path/"input.csv"
    stamp = date(2026, 5, 10)
    d = stamp-timedelta(days=1)
    for field, value in (("seasonally_adjusted_pct_chng_feb_1", -5), ("indeed_job_postings_index_SA", 95)):
        path.write_text("date,variable,jobcountry,"+field+f"\n{d},total postings,FR,{value}\n{d},other,FR,1\n")
        assert list(postings(path, "FR", stamp)) == [(d, 95.)]
    path.write_text(f"date,variable,jobcountry,unadjusted\n{d},total postings,FR,3\n")
    assert not list(postings(path, "FR", stamp))


def test_inherited_coverage_accounting():
    inherited_replay()
