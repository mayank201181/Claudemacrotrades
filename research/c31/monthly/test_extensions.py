"""Small invented source tables. No study inputs or network required."""
import csv
import datetime as dt
import io
import json

import pytest

from . import extensions as e


def data(rows):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def test_krx_requires_other_corporations_and_both_boards():
    rows = [dict(date=dt.datetime(2010, 1, 5), market=board, investor=kind, net_value=value)
            for board in ("KOSPI", "KOSDAQ")
            for kind, value in zip(("개인", "기관합계", "기타법인", "외국인합계"), (2, -4, 5, -3))]
    assert e.krx_table(rows)["kospi"]["2010-01-05"]["외국인합계"] == -3
    for bad in (rows[:-4], rows + rows[:1], rows[:-1], rows[:-1] + [dict(rows[-1], net_value=0)]):
        with pytest.raises(ValueError):
            e.krx_table(bad)


def test_tw_sources_change_only_on_stated_dates():
    assert e.tw_source("2012-12-31") == ("TW-old", 500)
    assert e.tw_source("2013-01-02") == ("TW-ex", 0)
    assert e.tw_source("2017-12-29") == ("TW-ex", 0)
    assert e.tw_source("2018-01-02") == ("TW-all", 500_000)


def test_twse_calendar_distinguishes_saturday_and_closure():
    days = ["2024-01-02", "2024-01-04", "2024-01-05", "2024-01-06", "2024-01-08"]
    table = dict(stat="OK", date="20240131", title="2024/01 Highlights of Daily Trading",
                 fields=["Date"], data=[[d.replace("-", "/")] for d in days])
    rows = [e.observation(e.TW, d, 1, "fake") for d in days]
    calendar = list(e.calendar_gaps(rows, {"twse": {"2024-01-09": {}}},
                                    lambda name, url: json.dumps(table)))
    assert [(r["date"], r["kind"]) for r in calendar] == [
        ("2024-01-03", "verified_closed"), ("2024-01-06", "verified_open")]
    for bad in (dict(table, date="20240201"), dict(table, data=table["data"] * 2)):
        with pytest.raises(ValueError):
            e.twse_dates(bad, "2024-01")


def test_india_labels_trade_before_report_and_does_not_invent_missing_sessions():
    rows = [e.observation(e.EQUITY, d, -1, "fake") for d in ("2023-12-21", "2023-12-26")]
    assert rows[1]["known"] == "2023-12-26" and rows[1]["date"] == "2023-12-22"
    raw = {"nsdl": {"2023-12-27": {}}}
    gaps = list(e.calendar_gaps(rows, raw, None))
    assert len(gaps) == 1
    assert gaps[0]["kind"] == "missing_report" and gaps[0]["date"] == "2023-12-21"
    with pytest.raises(ValueError, match="multiple reports"):
        list(e.calendar_gaps(rows + rows[:1], raw, None))
    with pytest.raises(ValueError, match="overlaps"):
        list(e.calendar_gaps(rows, {"nsdl": {"2023-12-26": {}}}, None))


def test_old_equity_uses_both_routes_without_debt():
    row = {"reporting_date": "03-Jan-2011", "Debt_Total_Net_Investment_USD_million": 999}
    for key, buy, sell in (("Stock_Exchange", 9, 1), ("Primary_market_and_others", 3, 5)):
        prefix = "Equity_" + key + "_"
        row.update({prefix + "Gross_Purchases_Rs_Crore": buy, prefix + "Gross_Sales_Rs_Crore": sell,
                    prefix + "Net_Investment_Rs_Crore": buy - sell,
                    prefix + "Net_Investment_USD_million": (buy - sell) / 4})
    assert e.early_equity(data([row])) == {"2011-01-03": (6, 1.5)}
    row["Equity_Primary_market_and_others_Net_Investment_Rs_Crore"] = -3
    with pytest.raises(ValueError, match="purchases"):
        e.early_equity(data([row]))


def test_debt_keeps_vrr_far_excludes_funds_and_subcomponents():
    rows = [dict(date="2024-09-02", category=category, route="Sub-total", gross_purchase=amount,
                 gross_sales=0, net_rs_crore=amount, net_usd_million=amount / 8, rate=80, source="NSDL")
            for category, amount in (("Equity", 16), ("Debt-General Limit", 8), ("Debt-VRR", 16),
                                     ("Debt-FAR", 24), ("AIF", 999), ("MF-Debt", 999), ("Hybrid", 999))]
    rows.append(dict(rows[1], route="Stock Exchange"))
    equity = {"2024-09-02": (16, 2)}
    assert e.daily_debt(data(rows), equity, [])["2024-09-02"] == (48, 6)
    for bad in (rows[:2] + rows[3:], rows[:3] + rows[4:], rows + rows[:1],
                [dict(rows[0], rate=82)] + rows[1:]):
        with pytest.raises(ValueError):
            e.daily_debt(data(bad), equity, [])


def test_explicit_mirror_exception_is_not_a_general_tolerance():
    rows = []
    e.compare(rows, e.TW, "test", "state", "TWD", {"a": 0, "b": 10}, 1, ("b",))
    assert rows[0]["n"] == 2 and rows[0]["exceptions"] == "b"
    with pytest.raises(ValueError):
        e.compare([], e.TW, "test", "state", "TWD", {"a": 10, "b": 10}, 1, ("b",))
