"""Synthetic source-layout, vintage and publication tests. No network calls."""

import numpy as np
import pandas as pd
import pytest

from . import physical as p

T = pd.Timestamp


def test_receipt_verifies_url_content_and_external_path(tmp_path, monkeypatch):
    store = p.Store(tmp_path, False)
    monkeypatch.setattr(store, "_fetch", lambda url: (200, b"test data"))
    url = p.EIA + "synthetic"
    assert store.get("example", url) == b"test data"
    store.log()
    receipt = pd.read_csv(store.root / "receipts.csv").iloc[0]
    assert receipt.url == url and receipt["size"] == 9 and receipt.fetched_utc
    cached = p.Store(tmp_path, True)
    with pytest.raises(ValueError, match="mismatch"):
        cached.get("example", url + "2")
    (cached.raw / "example").write_bytes(b"changed")
    with pytest.raises(ValueError, match="mismatch"):
        cached.get("example", url)
    with pytest.raises(FileNotFoundError):
        cached.get("unknown", url)
    with pytest.raises(ValueError):
        p.Store(p.ROOT, True)
    with pytest.raises(ValueError):
        store.get("../escape", url)


def test_oil_index_uses_posted_dates_for_joint_issues():
    html = b'''
    <a href="/petroleum/supply/weekly/archive/2010/2010_01_08_data/wpsr_a.php">20</a>
    <a href="/petroleum/supply/weekly/archive/2010/2010_01_20/wpsr_b.php">20</a>
    <!-- <a href="/petroleum/supply/weekly/archive/2010/2010_01_27/wpsr_c.php">27</a> -->
    '''
    issues = list(p.oil_issues(html))
    assert len(issues) == 4 and {d for d, *_ in issues} == {T("2010-01-20")}
    assert issues[0][2] == "p1_20100108"


def test_oil_legacy_scales_stocks_and_isolates_crude_exports():
    stocks = b"""STUB_1,1/3/14,12/27/13,Difference
Crude Oil,8,7,1
Commercial (Excluding SPR),0.061,0.065,-0.004
Cushing,0.031,0.022,0.009
"""
    flows = b"""STUB_1,1/3/2014,12/27/2013,Difference
Crude Oil Supply ,(16) Exports,18,20,-2
Crude Oil Supply ,(17) Crude Oil Input to Refineries,20,19,1
Other Supply ,(27) Exports,23,21,2
"""
    assert p.legacy_table(stocks, "p4_x") == (T("2014-01-03"), {"crude": (61, -4), "cushing": (31, 9)})
    assert p.legacy_table(flows, "p1_x") == (T("2014-01-03"), {"crude_exports": (18, -2), "runs": (20, 1)})
    early = b"Stocks (Million Barrels) 01/03/14 Week Year Crude Oil 3.1 -0.1 Gasoline 2.4 0.0"
    assert p.early_table(early)[1] == {"crude": (3100, -100), "gasoline": (2400, 0)}


def test_oil_new_layout_rejects_stale_or_suppressed_values():
    data = b"""Release_Date,Date,Sourcekey,Frequency,Value,Suppression_Flag
2024-03-13,2024-03-08,WCESTUS1,Weekly,12,
2024-03-13,2024-03-08,WCESTUS1,4-Week,7,
"""
    release = T("2024-03-13")
    level, change = p.new_table(data, release)[1]["crude"]
    assert level == 12 and np.isnan(change)
    with pytest.raises(ValueError):
        p.new_table(data.replace(b"03-08", b"03-01"), release)
    with pytest.raises(ValueError):
        p.new_table(data.replace(b"12,", b"12,S"), release)


def test_regional_crude_does_not_take_the_product_row():
    table = b"""STUB_1,1/3/14,12/27/13,Difference
Commercial (Excluding SPR),0.061,0.065,-0.004
Gulf Coast (PADD 3),0.052,0.054,-0.002
Total Motor Gasoline,0.020,0.019,0.001
Gulf Coast (PADD 3),0.012,0.012,0.000
"""
    assert p.legacy_table(table, "p4_example")[1]["gulf"] == (52, -2)


def test_published_rebase_not_visible_earlier():
    s = {
        "rebase": b"official backcasted data with today's WPSR release",
        "p4_20161013": b"STUB_1,10/7/16,9/30/16,Difference,10/9/15,%,10/10/14,%\n"
                       b"Commercial (Excluding SPR),.104,.103,.001,.101,0,.100,0",
    }
    index = pd.to_datetime(["2014-10-10", "2015-10-09", "2016-09-30", "2016-10-07"])
    df = pd.DataFrame({"value": [118, 119, 121, 104],
                       "known": [*list(index[:3] + pd.Timedelta(days=5)), p.REBASE]}, index=index)
    p.oil_basis(s, df, pd.Series([100, 101, 103, 104], index=index))
    assert df.basis_known.eq(p.REBASE).all()
    assert list(df.basis_now) == [100, 101, 103, 104] and df.value.iloc[2] == 121
    with pytest.raises(ValueError, match="anchor"):
        p.oil_basis(s, df, pd.Series([100, 101, 102, 104], index=index))


def test_dated_pdf_fallback_matches_week_and_units():
    text = "6/28/19\n (9) Exports ....... 1,033 1,028 5\n (14) Crude Oil Input to Refineries ... 93 96 -3"
    assert p.july_2019(text, "fix1")[1] == {"crude_exports": (1033, 5), "runs": (93, -3)}
    with pytest.raises(ValueError):
        p.july_2019(text.replace("6/28", "6/21"), "fix1")


def test_survey_units_clocks_and_late_settlement():
    assert p.scaled("-1.2M", "crude") == -1200 and p.scaled("11B", "gas") == 11
    with pytest.raises(ValueError):
        p.scaled("11M", "gas")
    assert p.ny("2025-07-16 22:30", "Asia/Singapore") == T("2025-07-16 10:30")
    assert p.ny("2025-12-19T22:00:00Z") == T("2025-12-19 17:00")
    assert p.available(T("2025-12-19 17:00")) == T("2025-12-22")
    assert p.available(T("2025-07-16 10:30")) == T("2025-07-16")


def test_joint_releases_have_no_duplicate_forecast():
    record = (T("2010-01-20 10:30"), 3, 2, "example")
    rows = [p.row(T(d), 12, T("2010-01-20"), "first", "src", record=record)
            for d in ("2010-01-08", "2010-01-15")]
    df = p.frame(rows)
    assert df.co_release.all() and df.forecast.isna().all()
    with pytest.raises(ValueError, match="Duplicate"):
        p.frame(rows * 2)


def test_storage_revisions_and_reported_changes():
    early = "Total Lower 48 1,661 1,020 62% -12 *1,673"
    assert p.issue_storage(early, T("2002-08-02")) == (1661, -12)
    text = "Storage: Working gas in storage was 912 Bcf. The implied net withdrawal was 17 Bcf."
    assert p.issue_storage(text, T("2005-01-07")) == (912, -17)
    modern = "Working gas in underground storage Stocks Region 2018-08-03 Total 2,417 2,317 R 100 "
    assert p.issue_storage(modern, T("2018-08-03")) == (2417, 100)
    assert np.isnan(p.issue_storage(modern, T("2018-08-10"))[0])


def test_friday_reference_survives_gas_holidays_and_delays():
    week = T("2013-10-11")
    for delay in (5, 6, 7, 10, 11):
        assert p.gas_week(week + pd.Timedelta(days=delay)) == week


def test_monthly_exports_skip_totals_and_wait_for_correction():
    text = "Table 5. U.S. natural gas exports\nYTD  YTD  YTD  July June\nTotal LNG Exports 3 4 5 12,500 6"
    assert p.lng_value(text, T("2012-07-31")) == 12500
    with pytest.raises(ValueError):
        p.lng_value(text, T("2012-06-30"))
    release, updated = p.report_date("Release Date: Sep. 28, 2012 Re-release Date: Oct 5, 2012")
    assert updated and release == T("2012-10-05")
    assert p.row(T("2012-07-31"), 10, release, "revised", "src", later=True)["known"] == T("2012-10-08")


def test_terminal_feeds_exclude_inbound_and_single_terminal_reports():
    header = "For week ending June 10, 2020 | Release date: June 11, 2020 "
    text = header + "LNG pipeline deliveries 9.9 8.8 LNG pipeline receipts 3.1 3.2 "
    text += "LNG-carrying capacity of 23 Bcf departed Sabine Pass "
    assert p.weekly_flows(text, T("2020-06-11"))[1] == {"feedgas": 3.1}
    text += "combined LNG-carrying capacity of 44 Bcf, departed the United States"
    assert p.weekly_flows(text, T("2020-06-11"))[1]["vessels"] == 44
    with pytest.raises(ValueError):
        p.weekly_flows(text, T("2020-06-18"))
    supp = "For the week ending June 10, the capacity of vessels departing U.S. ports was 45 Bcf."
    assert p.supplement_capacity(supp, T("2020-06-10")) == 45
    with pytest.raises(ValueError):
        p.supplement_capacity(supp, T("2020-06-17"))
