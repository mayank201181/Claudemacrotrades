"""Keep endpoint coverage and sign distinct from whether the original alarm was right."""

from collections import Counter
from xml.etree import ElementTree

from primary_picture import HERE, chart, classify, collect, margin


def test_three_closes_require_three_matches():
    assert classify({"role": "insufficient", "in_direction": "1"}) == "U"
    assert classify({"role": "missing", "in_direction": ""}) == "M"
    assert classify({"role": "case", "in_direction": "0"}) == "N"
    assert classify({"role": "case", "in_direction": "1"}) == "Y"


def test_complete_sequences_preserve_missing_dates():
    items, forward, totals = collect()
    assert Counter(x["complete"] for x in items) == {0: 72, 1: 141}
    assert sum(margin(q) > 0 for q in forward.values()) == 2
    assert totals["SPX_RV63", "false"] == (5, 12)
    assert totals["SP500TR", "hit"] == (4, 9)
    assert totals["US10Y-US2Y", "hit"] == (5, 17)
    sequences = [x for x in items if x["leg"] == "DXY" and x["alarm"] == "hit"]
    assert sum(x["s21"] == x["s63"] == x["s126"] == "N" for x in sequences) == 7
    assert sum(x["s21"] == x["s63"] == x["s126"] == "Y" for x in sequences) == 2


def test_event_and_alarm_denominators_remain_separate():
    _, fwd, totals = collect()
    svg = chart(fwd, totals)
    assert svg == (HERE / "primary_readout.svg").read_text()
    labels = {n.text for n in ElementTree.fromstring(svg).findall(".//{*}text")}
    assert {
        "22/27",
        "22/46 followed by the event",
        "16/20",
        "16/29 followed by the event",
        "13/16",
        "14/33 followed by the event",
    } <= labels
