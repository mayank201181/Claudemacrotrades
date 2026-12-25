"""Philippines trade lines read PSA's open data service, not the blocked website."""
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "countries"))
from mod import cc_sea  # noqa: E402

BODY = (b'"Year","Month","Exports"\n"2026","Sep",10.5\n"2026","Oct",11.25\n'
        b'"2026","Nov",..\n"2026","Dec",..\n"2026","Total",21.75\n')


def rows():
    with open(ROOT / "countries/source_map.csv", newline="") as f:
        return [r for r in csv.DictReader(f)
                if r["country"] == "Philippines" and r["indicator"] in ("exports", "trade_balance")]


def test_months_only_and_blank_months_skipped():
    got = cc_sea.parse(BODY, {"params": json.loads(rows()[0]["params"])})
    assert [(str(d)[:10], v) for d, v in got] == [("2026-09-30", 10.5), ("2026-10-31", 11.25)]


def test_each_line_asks_for_its_own_column():
    ask = {r["indicator"]: json.loads(r["payload"])["query"][2]["selection"]["values"] for r in rows()}
    assert ask == {"exports": ["0"], "trade_balance": ["2"]}
    assert all(r["url"].startswith("https://openstat.psa.gov.ph/") for r in rows())
