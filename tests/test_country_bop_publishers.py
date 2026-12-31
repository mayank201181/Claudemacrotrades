"""Balance of payments lines read ahead of the IMF copy since 31 Dec 2026: Korea (OECD), China (SAFE), Switzerland (SNB)."""
import csv
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "countries"))
sys.path.insert(0, str(ROOT / "countries" / "mod"))
import ch35_external  # noqa: E402
import detail_micro  # noqa: E402

with open(ROOT / "countries/source_map.csv", encoding="utf-8", newline="") as f:
    MAP = {(r["country"], r["indicator"]): r for r in csv.DictReader(f)}
LINES = [("South Korea", "current_account"), ("South Korea", "portfolio_bop"), ("China", "portfolio_bop"),
         ("Switzerland", "portfolio_bop")]


@pytest.mark.parametrize("country,line", LINES)
def test_feeds_join_an_existing_line_in_the_same_unit(country, line):
    feed, base = MAP[country, line + "__pub"], MAP[country, line]
    assert feed["splice_into"] == line and feed["status"] == base["status"] == "PASS"
    assert (feed["unit"], feed["block"], feed["frequency"]) == (base["unit"], base["block"], base["frequency"])


def test_korean_rows_pick_their_own_measure_in_usd_billion():
    head = "REF_AREA,COUNTERPART_AREA,MEASURE,ACCOUNTING_ENTRY,FS_ENTRY,FREQ,UNIT_MEASURE,ADJUSTMENT,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MULT"
    rows = [f"KOR,WXD,{m},{e},T,Q,USD_EXC,N,2026-Q3,{v},A,6"
            for m, e, v in (("CA", "B", 1000), ("CA", "N", 5), ("FA_P_F", "N", -2500), ("FA_P_F", "B", 7))]
    body = "\n".join([head, *rows]).encode()
    read = lambda i: detail_micro.parse(body, {"params": json.loads(MAP["South Korea", i + "__pub"]["params"])})
    assert read("current_account") == [("2026-09-30", 1.0)]
    assert read("portfolio_bop") == [("2026-09-30", -2.5)]


def test_chinese_outflow_is_positive():
    p = json.loads(MAP["China", "portfolio_bop__pub"]["params"])["reader_params"]
    assert (p["line"], p["sign"]) == ("2.2.1.2 Portfolio investment", -1)


def test_snb_table_without_a_second_dimension():
    p = json.loads(MAP["Switzerland", "portfolio_bop__pub"]["params"])["reader_params"]
    row = {"params": p}
    body = b'"CubeId";"bopoverq"\r\n\r\n"Date";"D0";"Value"\r\n"2026-Q3";"S11";"-96"\r\n"2026-Q3";"S9";"19018"\r\n'
    assert ch35_external.discover(body, row) == p["fx_url"]
    assert row["_franc_millions"] == {"2026-Q3": -96.0}
