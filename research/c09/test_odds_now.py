"""Read the one-page snapshot against the two published odds tables."""
import csv
from xml.etree import ElementTree

import pytest

from odds_chart import ROOT, signed, snapshot


def load(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def test_snapshot_includes_every_flag_and_uses_the_correct_analogue():
    now, order = load("odds_now.csv"), load("odds_map.csv")
    svg = (ROOT / "odds_now.svg").read_text()
    assert snapshot(order, now) == svg
    text = list(ElementTree.fromstring(svg).iter("{http://www.w3.org/2000/svg}text"))
    onset = {r["id"]: signed(float(r["lift_pp"])) for r in order}
    for r in now:
        q = r["id"]
        row, = [t for t in text if t.text == q]
        line = [t.text for t in text if t.attrib["y"] == row.attrib["y"]]
        i = line.index(q)
        assert line[i+1] == r["grade"]
        if r["switched_on"] == "True":
            matched = float(r["analogue_matched"])
            k, n = int(r["analogue_hits"]), int(r["analogue_n"])
            assert line[-3:] == [onset[q], signed(100*(k/n-matched)), f"{k} / {n}"]
        else:
            assert (int(row.attrib["x"]) > 600) == (r["switched_on"] == "")
    with pytest.raises(AssertionError):
        snapshot(order, [dict(r, switched_on="False") if r["id"] == "Q15" else r for r in now])


def test_dated_qualifications_and_missing_inputs():
    now = {r["id"]: r for r in load("odds_now.csv")}
    assert now["Q09"]["leg1_qualifying_age_days"] == "120"
    assert now["Q09"]["latest_turn_still_opposite"] == "True"
    assert now["Q09"]["prior_state_met"] == "False"
    assert [now["Q12"][key] for key in ("analogue_n", "analogue_runs", "run_month_number",
                                         "analogue_runs_reaching_age")] == ["259", "23", "28", "2"]
    for q in ("Q02", "Q05", "Q14"):
        assert (now[q]["leg1_reports"], now[q]["min_assessments"]) == ("4", "7")
    assert (now["Q11"]["leg2_reports"], now["Q11"]["min_assessments"]) == ("4", "5")
    assert (now["Q15"]["leg1_reports"], now["Q15"]["min_assessments"]) == ("6", "7")
    for q, leg in (("Q07", 1), ("Q07", 2), ("Q11", 2), ("Q20", 1)):
        assert now[q][f"leg{leg}_stale"] == "True"
    assert all(now[q]["state_met"] == "False" for q in ("Q08", "Q13", "Q04"))
    for q, leg in (("Q03", 1), ("Q08", 1), ("Q17", 1), ("Q06", 2)):
        assert not now[q][f"leg{leg}_qualifying_turn"]
