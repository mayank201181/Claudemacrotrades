"""UK goods exports, private pay and unit labour costs from the ONS generator (26 Dec 2026)."""
import csv
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "countries" / "mod"))
import eu35_ons as ons

ONS = b'"Title","Trade in Goods"\n"CDID","BOKG"\n"2026","1"\n"2026 Q3","2"\n"2026 SEP","30000"\n"2026 OCT","36000"\n'
FX = b"observation_date,EXUSUK\n2026-08-01,1.30\n2026-09-01,1.25\n2026-10-01,.\n"


def exports():
    return dict(params=dict(cdid="BOKG", freq="M", fx_url="https://fred.example/x"))


def test_sterling_is_converted_only_at_its_own_month():
    row = exports()
    assert ons.discover(ONS, row) == "https://fred.example/x"
    assert ons.parse(FX, row) == [("2026-09-30", 37.5)]


@pytest.mark.parametrize("body", (b"<html>", b"", b"observation_date,EXUSAL\n2026-09-01,0.7\n",
                                  b"observation_date,EXUSUK\n2026-09-01,125\n"))
def test_a_wrong_rate_file_is_refused(body):
    row = exports()
    ons.discover(ONS, row)
    with pytest.raises(ValueError):
        ons.parse(body, row)


def test_a_line_without_a_rate_still_reads_one_file():
    row = dict(params=dict(cdid="BOKG", freq="Q"))
    assert ons.parse(ONS, row) == [("2026-09-30", 2.0)]


def test_the_map_points_at_the_ons_series():
    with (ROOT / "countries" / "source_map.csv").open(encoding="utf-8", newline="") as f:
        rows = {(r["country"], r["indicator"]): r for r in csv.DictReader(f)}
    for line, cdid in (("exports", "BOKG"), ("hourly_earnings_all", "K54V"), ("unit_labour_costs", "LNNL")):
        row = rows["United Kingdom", line]
        assert row["module"] == "eu35_ons" and json.loads(row["params"])["cdid"] == cdid
        assert "/" + cdid.lower() + "/" in row["url"]
    korea = rows["South Korea", "exports__pub"]
    assert korea["splice_into"] == "exports" and korea["unit"] == rows["South Korea", "exports"]["unit"]
    assert json.loads(korea["params"])["reader_params"]["indicator"] == "exports"
