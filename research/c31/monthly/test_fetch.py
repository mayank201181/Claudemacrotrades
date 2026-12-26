"""Synthetic validation of the supplemental source clocks and parsing."""
import json

import pytest

from . import fetch as f


def test_lags_and_cut():
    assert f.observation("kr_bok_hh", "2024-02", 0, "x")["available"] == "2024-04-29"
    assert f.observation("tw_foreign_monthly", "2023-12", -2, "x")["available"] == "2024-01-07"
    assert f.observation("in_rbi_fpi", "2026-08", 1, "x") is None
    assert f.observation("kr_bok_hh", "2026-10", 1, "x") is None
    assert f.observation("in_fpi_equity_monthly", "2026-12", 1, "x") is None
    with pytest.raises(ValueError):
        f.observation("kr_bok_hh", "2024-02", float("nan"), "x")


def twse(legs):
    return {
        "stat": "OK", "title": "2020/02/01 to 2020/02/27 Trading Value of Foreign & Other Investors",
        "date": "20200203", "params": {"type": "month", "monthDate": "20200201"},
        "fields": ["Item", "Total Buy", "Total Sell", "Difference"], "hints": "(NT$)",
        "data": legs,
    }


def test_twse_combined_and_split_are_distinct():
    name = f.sources.TWSE_FOREIGN
    assert f.taiwan(twse([[name, "4", "6", "-2"]]), "2020-02") == -2
    main = [name + "(Foreign Dealers excluded)", "4", "6", "-2"]
    dealer = ["Foreign Dealers", "3", "2", "1"]
    assert f.taiwan(twse([main, dealer]), "2020-02") == -1
    with pytest.raises(ValueError):
        f.taiwan(twse([main]), "2020-02")
    with pytest.raises(ValueError):
        f.taiwan(twse([main, dealer]), "2020-03")
    with pytest.raises(ValueError):
        f.taiwan(twse([[name, "1", "2", "1"]]), "2020-02")


def report(year=2026):
    if year >= 2024:
        labels = ["Equity", "Debt-General Limit", "Debt-VRR", "Debt-FAR", "Hybrid", "Equity",
                  "Debt", "Hybrid", "Solution Oriented", "Other", "AIF"]
        values = [-7, 8, -2, 3, 0, 1, 44, 0, 0, 0, 2, 49]
    elif year < 2017:
        labels = ["Equity", "Debt", "Total"]
        values = [-7, 8, 1]
    else:
        labels = ["Equity", "Debt", "Debt-VRR", "Hybrid", "Total"]
        values = [-7, 8, -2, 3, 2]
    page = (f'<div id="rpt"><table><tr>Monthly FPI Net Investments (Calendar Year - {year})'
            " INR Crores<tr>" + "".join(f"<th>{c}</th>" for c in labels))
    for i, name in enumerate(f.calendar.month_name[1:], 1):
        if i == 12 and year == 2026:
            name += " **"
        page += "<tr>" + "".join(f"<td>{c}</td>" for c in [name, *values])
    return page + (f"<tr><td>Total - {year}</td>"
                   + "".join(f"<td>{x*12}</td>" for x in values) + "</table>")


def test_yearwise_does_not_add_funds_or_partial_month():
    page = report()
    values = f.yearwise(page, 2026)
    assert values["2026-01"] == (-7, 9, 49)
    assert "2026-12" not in values
    assert f.yearwise(report(2013), 2013)["2013-04"] == (-7, 8, 1)
    assert f.yearwise(report(2021), 2021)["2021-09"] == (-7, 6, 2)
    for damaged in (
        page.replace("Debt-VRR", "Other debt"),
        page.replace("INR Crores", "Dollar millions"),
        page.replace("<td>8</td>", "<td>-</td>", 1),
        page.replace("<td>96</td>", "<td>95</td>"),
        page.replace("January", "March"),
    ):
        with pytest.raises(ValueError):
            f.yearwise(damaged, 2026)


def test_unverified_nsdl_does_not_zero_fill():
    raw = [{"equity_inr": 4, "debt_inr": 8, "nsdl_v2": True},
           {"equity_inr": -5, "debt_inr": 7}]
    with pytest.raises(ValueError):
        f.state_legs(raw)
    with pytest.raises(ValueError):
        f.state_legs([])
    raw[1]["nsdl_v2"] = True
    assert f.state_legs(raw) == (-1, 15)


def test_rbi_inward_is_distinct_from_total():
    data = dict(month="2020:06(JUN)", fpis=-12, gdrsAdrs=3, offshoreFunds=1,
                portfolioByIndia=2, netPortfolioInvestment=-10)
    table = dict(reportTitle="Foreign Investment Inflows - Monthly",
                 unit="US $ Millions", data=[data])
    assert f.rbi(table) == {"2020-06": -12}
    data["netPortfolioInvestment"] = 0
    with pytest.raises(ValueError):
        f.rbi(table)


def test_download_rejects_changed_cache(tmp_path):
    url = f.TWSE.format("20230101")
    path = tmp_path / "twse" / "20230101.json"
    path.parent.mkdir()
    path.write_bytes(b"{}")
    path.with_suffix(".meta").write_text(json.dumps({"url": url, "sha256": "changed"}))
    with pytest.raises(ValueError, match="hash"):
        f.download(tmp_path, url, True)


def test_rbi_revision_retains_last_value_and_marks_source():
    def capture(n):
        item = dict(month="2021:03(MAR)", fpis=n, gdrsAdrs=0, offshoreFunds=0,
                    portfolioByIndia=0, netPortfolioInvestment=n)
        table = dict(reportTitle="Foreign Investment Inflows - Monthly",
                     unit="US $ Millions", data=[item])
        return f.gzip.compress(json.dumps(table).encode())

    files = {"RBI-DBIE": capture(12), "RBI-20260823": capture(10), "RBI-20260929": capture(12)}
    [row] = f.rbi_observations(files)
    assert row["flow"] == 12
    assert row["source"] == "RBI-DBIE revised"


def test_receipt_verification_ignores_fetch_time_but_checks_bytes(tmp_path):
    path = tmp_path / "receipts.csv"
    row = {"id": "a", "url": "example", "sha256": "known", "captured_utc": "first"}
    f.write_csv(path, [row])
    f.verify([dict(row, captured_utc="second")], path)
    with pytest.raises(ValueError):
        f.verify([dict(row, sha256="other")], path)
    with pytest.raises(ValueError):
        f.verify([], path)


def test_publisher_check_records_signed_difference_and_rejects_outliers():
    row = f.check_record("test", "2020-07", 10, -0.1, "INR crore", 0.5)
    assert row["daily_less_monthly"] == -0.1
    with pytest.raises(ValueError):
        f.check_record("test", "2020-07", 10, 1.01, "INR crore", 0.5)


def test_indian_legacy_check_requires_two_categories_and_annual_identity():
    year = dict(months=[dict(month=m, equity=2, debt_general=-1, total=1)
                        for m in f.calendar.month_name[1:]],
                total=dict(equity=24, debt_general=-12, total=12))
    doc = dict(source="NSDL Yearwise.aspx (Calendar Year)", years={str(i): year for i in range(2005, 2017)})
    assert f.historical_categories(json.dumps(doc))["2005-01"] == (2, -1, 1)
    year["total"]["debt_general"] = 0
    with pytest.raises(ValueError, match="annual"):
        f.historical_categories(json.dumps(doc))
    year["months"][0]["hybrid"] = 1
    with pytest.raises(ValueError, match="categories"):
        f.historical_categories(json.dumps(doc))


def test_earliest_twse_boundary_is_explicit():
    no_data = {"stat": "Search date less then 2004/03/31, please retry!"}
    assert f.taiwan(no_data, "2004-03") is None
    with pytest.raises(ValueError, match="TWSE"):
        f.taiwan(no_data, "2004-05")
