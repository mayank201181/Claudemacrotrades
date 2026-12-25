"""Reconcile the dated Q09 presentation with the three locked terminal horizons."""
import csv
from xml.etree import ElementTree

from permit_history import ROOT, outputs


def test_common_calendar_and_rendered_chart():
    for name, content in outputs().items():
        assert (ROOT/name).read_text() == content
    drawing = ElementTree.parse(ROOT/"permit_history.svg")
    assert drawing.find("{http://www.w3.org/2000/svg}desc") is not None
    cells = set(drawing.getroot().itertext())
    with (ROOT/"permit_history.csv").open() as f:
        observations = list(csv.DictReader(f))
    assert len(observations) == 22
    assert all(row["decision"] in cells and row["upturn"] in cells for row in observations)
    assert [row["decision"] for row in observations if
            row["sign_21"] == row["sign_63"] == row["sign_126"] == "-1"] == [
                "1974-07-31", "1976-12-31", "2002-03-28", "2008-08-29", "2022-04-29"]
    assert [row["decision"] for row in observations if row["recent_reversal_only"] == "True"] == [
        "1971-11-30", "1979-04-30"]
    assert sum(row["latest_side"] == "-1" for row in observations) == 9
    assert not any(row["trigger"] == "drawdown" and row["recent_reversal_only"] == "True"
                   for row in observations)
