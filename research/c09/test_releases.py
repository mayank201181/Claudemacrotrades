"""Synthetic publication-date and missing-data tests for the source replay."""
from datetime import date
import gzip

from replay_releases import DAY, Print, assessments, end, missing_claims, month, start, vintage

FIRST = month(date(2019, 1, 1))
LEVEL = dict(freq="M", transform="level", orientation=1)


def issue(i, x, *, known=None, quality=True, live=True):
    t = FIRST + i
    return Print(start(t), known or end(t)+DAY, x, quality, live)


def test_catch_up_issue_once_and_no_propagation_past_seven_months():
    d = end(FIRST+7)+DAY
    series = [issue(i, x, known=d if i == 6 else None, quality=i != 6)
              for i, x in enumerate([6, 5, 4, 3, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])]
    history = assessments(series, LEVEL)
    assert len(history) == 7 and history[d] == (start(FIRST+7), 1, 0)
    assert history[max(history)][2] == 1
    assert assessments(series[:8], LEVEL) == {d: history[d]}


def test_revised_denominator_counts_in_quality_and_clock():
    d = end(FIRST+18)+16*DAY
    figures = [issue(i, i+1, known=d if i == 0 else None, quality=i != 0) for i in range(19)]
    history = assessments(figures, dict(LEVEL, transform="yoy"))
    assert list(history) == [d] and history[d][2] == 0
    assert not assessments(figures[1:], dict(LEVEL, transform="yoy"))


def test_stop_at_unpublished_and_prelaunch_prints():
    assert not assessments([issue(i, i, live=i != 5) for i in range(7)], LEVEL)
    late = end(FIRST+6)+126*DAY
    assert not assessments([issue(i, i, known=late if i == 0 else None) for i in range(7)], LEVEL)


def test_release_gap_only_affects_current_and_year_earlier_paths(tmp_path):
    with gzip.open(tmp_path/"alt_inputs.csv.gz", "wt") as f:
        f.write("path,method\ndol011118.txt,public_text\n")
    captures = {"claims": [Print(date(2018, 1, 6), date(2018, 1, 11), 1, True)],
                "continuing": []}
    omissions = missing_claims(tmp_path, captures)
    pos = month(date(2017, 12, 1))
    assert not omissions["claims"]
    assert set(omissions["continuing"]) == {pos+j+k for j in (0, 12) for k in range(7)}


def test_first_issue_left_censor_and_denominator(tmp_path):
    files = {"dates/27.txt": tmp_path/"27.txt", "fred/PERMIT.csv": tmp_path/"PERMIT.csv"}
    files["dates/27.txt"].write_text("2020-03-04\n2020-04-09\n")
    files["fred/PERMIT.csv"].write_text("observation_date,PERMIT\n")
    for stamp in ("2020-03-04", "2020-04-09"):
        path = tmp_path/(stamp+".csv")
        files["PERMIT/"+path.name] = path
        body = ("observation_date,PERMIT_"+stamp.replace("-", "")+"\n"
                "2019-01-01,10\n2019-02-01,10\n2019-03-01,10\n2020-01-01,12\n")
        body += "2020-02-01,15\n" if stamp.endswith("04") else "2020-02-01,19\n2020-03-01,20\n"
        path.write_text(body)
    records, clock = vintage(files, "PERMIT", 27, 60)
    assert list(clock) == [date(2020, 2, 1), date(2020, 3, 1)]
    assert [t.x for t in records] == [50, 100]
