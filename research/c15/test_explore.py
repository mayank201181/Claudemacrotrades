"""Offline reader joins, strict shuffle boundary and safe inline JSON."""
import csv
import json

import pytest

from . import explore


def write(root, name, fields, rows):
    with (root / (name + ".csv")).open("w", newline="", encoding="utf-8") as file:
        out = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)


def fixture(root, *, change=None, follow=None, panel=None):
    lead = dict(series="7", cut="46", test="all", label="gt25", family="vix",
                sample="regime", cohort="extreme", tab="technicals", n5=21,
                dates2=20, dates5=20, dates10=20, both_halves=True, dates20=True,
                comparable=True, consistent="reversal", draws=500, beats=476, beats5=484,
                assessment="worth a look", metric="</script><script>bad()</script>σ")
    other = dict(lead, series="8", test="i2", beats=475, assessment="chance level",
                 comparable=False)
    write(root, "consistent", explore.FIELDS, [dict(lead, **(change or {})), other])
    common = explore.KEY + ("n5", "dates5", "label", "family")
    write(root, "diagnostics", common + explore.DIAGNOSTICS, [dict(lead, path_set="xyz")])
    write(root, "phase", common + ("phase_pct",), [dict(lead, phase_pct=99, **(follow or {}))])
    reg = dict(scope="positive", sample="regime", cohort="extreme", mode="all_modes",
               cells=201, observed=1, expected=0.002, draws=500, draws_at_least_observed=1)
    write(root, "nominal_chance", explore.STATS + ("mode",), [
        dict(reg, **(panel or {})), dict(reg, scope="comparable", cells=135),
        dict(reg, scope="comparable", sample="period", observed=0),
        dict(reg, mode="inclusive", observed=0)])


def test_reader_roundtrip_and_strict_threshold(tmp_path):
    fixture(tmp_path)
    explore.build(tmp_path)
    page = (tmp_path / "explorer.html").read_text(encoding="utf-8")
    assert "/*RESULTS*/" not in page and "<script>bad()" not in page
    script = page.split('<script type="application/json" id="results">')[1].split("</script>")[0]
    data = json.loads(script)
    assert data == explore.pack(tmp_path)
    assert len(data["panels"]) == 3
    lead, other = data["rows"]
    assert lead["metric"] == "</script><script>bad()</script>σ"
    assert lead["assessment"] == "worth a look" and lead["comparable"] is True
    assert lead["phase_pct"] == "99" and lead["path_set"] == "xyz"
    assert other["assessment"] == "chance level" and other["comparable"] is False
    assert "phase_pct" not in other and "path_set" not in other


@pytest.mark.parametrize(("edits", "reason"), [
    (dict(change=dict(draws=499)), "shuffle count"),
    (dict(change=dict(beats=501)), "shuffle count"),
    (dict(change=dict(beats=475)), "assessment"),
    (dict(change=dict(dates10=19)), "date count"),
    (dict(change=dict(both_halves=False)), "assessment"),
    (dict(change=dict(both_halves="unknown")), "Invalid both_halves"),
    (dict(follow=dict(dates5=19)), "follow-up"),
    (dict(follow=dict(test="i3")), "follow-up"),
    (dict(panel=dict(observed=0)), "count mismatch"),
    (dict(panel=dict(cells=1)), "count mismatch"),
    (dict(panel=dict(scope="other")), "Missing count"),
])
def test_malformed_and_stale_results(tmp_path, edits, reason):
    fixture(tmp_path, **edits)
    with pytest.raises(ValueError, match=reason):
        explore.build(tmp_path)
    assert not (tmp_path / "explorer.html").exists()


@pytest.mark.parametrize(("rows", "reason"), [
    ("series,cut,test,test\n", "duplicate headers"),
    ("series,cut,test\n1,2,all\n1,2,all\n", "duplicate"),
    ("series,cut,test\n1,2\n", "Malformed"),
    ("series,cut,test\n1,2,all,unused\n", "Malformed"),
])
def test_malformed_csv(tmp_path, rows, reason):
    path = tmp_path / "bad.csv"
    path.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        explore.read(path)
