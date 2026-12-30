"""Run offline with python -m pytest research/c29/sources/dividends_test.py."""
import csv
import importlib.util
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

spec = importlib.util.spec_from_file_location("dividends", Path(__file__).with_name("dividends.py"))
dv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dv)


def test_daily_cutoffs_and_cash_units():
    assert dv.roc("109年1月16日") == "2020-01-16"
    assert dv.roc("2020/10/15") == "2020-10-15"
    assert dv.friday("2026-08-11") == date(2026, 8, 7)
    assert dv.friday("2026-08-14") == date(2026, 8, 7)
    assert dv.local_day("2026-12-18T18:00:00+00:00", 7) == "2026-12-19"
    assert dv.ownership(dv.number("1.5"), 20, 9, 18) == ("27", "0.4500000000", "gross")
    assert dv.ownership(dv.number("1.5"), 20, 9) == ("14", "0.4500000000", "foreign")
    assert dv.ownership(dv.number("1.5"), 0, 0) == ("", "", "none")
    assert dv.ownership(dv.number("1.5"), 20, 25, 18) == ("27", "", "gross")


def test_release_date_takes_priority_over_meeting_day():
    sample = dict(as_of_date="2021-03-15", pay_date="2021-04-12", source_url="",
                  source_type="company_release", note="", loc="AGMS held 15 Mar 2021")
    assert dv.notice_day(sample) == ""
    sample["loc"] += ", summary dated 17 March 2021"
    assert dv.notice_day(sample) == "2021-03-17"
    sample["loc"] = "KSEI notice KSEI-4374/JKU/0321 dated 17 Mar 2021"
    assert dv.notice_day(sample) == "2021-03-17"


def test_idx_snapshot_path_is_the_one_used_in_the_commit():
    by_id = {r["event_id"]: r for r in read()}
    initial = by_id["div_idr_bjtm_20170302"]
    assert initial["source"].endswith("/jkse/dividends/BJTM..csv")
    assert initial["knowledge"] == "post"
    assert "BBRI.csv" in by_id["div_idr_bbri_20270115"]["source"]


def read():
    with (dv.HERE / "dividends.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_issuer_dates_and_provenance():
    rows = read()
    assert set(rows[0]) == set(dv.FIELDS)
    assert len({r["event_id"] for r in rows}) == len(rows)
    assert {r["ccy"] for r in rows} == {"TWD", "KRW", "JPY", "INR", "IDR", "MYR", "THB"}
    for r in rows:
        assert r["family"] == r["kind"] == "dividend"
        assert r["sign"] == "-1"
        assert dv.day(r["date"]) <= dv.day(dv.LAST)
        if r["known_date"]:
            assert dv.day(r["known_date"]) <= dv.day(dv.CUT)
            assert (r["knowledge"] == "post") == (r["known_date"] > r["date"])
        else:
            assert r["knowledge"] == "unknown"
        if r["foreign_share"]:
            assert 0 < dv.number(r["foreign_share"]) <= 1
        if r["amount"]:
            assert dv.number(r["amount"]) > 0 and r["unit"] in {r["ccy"], "USD"}
        if r["scale_basis"] in {"foreign", "gross"}:
            assert r["amount"] and r["known_date"]
            assert dv.day(r["known_date"]) <= dv.day(r["metric_known"]) <= dv.day(dv.CUT)
        assert r["source"]
        for url in filter(None, (r["source"] + "|" + r["known_source"]).split("|")):
            link = urlsplit(url)
            assert link.scheme == "https" and link.hostname in {"www.twse.com.tw", "raw.githubusercontent.com"}
            if link.hostname == "raw.githubusercontent.com":
                assert len(link.path.split("/")[3]) == 40


def test_forward_calendar_uses_payment_and_publication_dates():
    by_id = {r["event_id"]: r for r in read()}
    tsmc = by_id["div_twd_2330_20270107"]
    assert tsmc["known_date"] == "2026-08-11" and tsmc["metric_known"] == "2026-12-16"
    assert tsmc["scale_basis"] == "gross" and tsmc["amount"] == "181526590469"
    assert tsmc["foreign_share"] == f"{dv.number(17471115532) / 25932364970:.10f}"
    assert dv.units(17471115532 * dv.number("7.00000137")) in tsmc["note"]
    otc = by_id["div_twd_4749_20261228"]
    assert otc["metric_known"] == "2026-11-27" and otc["foreign_share"] == "0.1399"
    assert otc["amount"] == dv.units(dv.number("4.5") * 94732865)
    assert by_id["div_idr_bbri_20270115"]["known_date"] == "2026-12-18"
    assert by_id["div_idr_bmri_20270115"]["known_date"] == "2026-12-18"
    assert by_id["div_idr_gems_20261230"]["unit"] == "USD"
    sk = by_id["div_krw_000660_20261229"]
    assert round(dv.number(sk["amount"]) * dv.number(sk["foreign_share"]), -6) == 6979900000000
    hyundai = by_id["div_krw_005380_20261230"]
    assert hyundai["known_date"] == "2026-10-29" and hyundai["amount"] == "656885882500"
    assert not hyundai["foreign_share"]
    assert not by_id["div_thb_fpt_20270212"]["amount"]
    assert by_id["div_jpy_7050_20270115"]["amount"] == "327000000"
    park = by_id["div_jpy_4666_20270129"]
    assert park["amount"] == "11097000000" and park["foreign_share"] == "0.417"
    assert park["metric_known"] == "2026-12-15"
    assert by_id["div_jpy_4503_20260603"]["foreign_share"] == "0.429"
    assert by_id["div_jpy_4503_20261201"]["foreign_share"] == "0.454"


def test_source_counts_before_entry_filters():
    rows = read()
    prior = [r for r in rows if r["knowledge"] in ("exact", "by")
             and r["known_date"] < r["date"] <= dv.CUT]
    fwd = [r for r in rows if r["date"] >= "2026-12-28"]
    assert len(rows) == 23258 and len(prior) == 10611
    assert len({r["date"] for r in prior}) == 1377
    assert len(fwd) == 93
    assert all(r["knowledge"] in ("exact", "by") and r["known_date"] <= dv.CUT for r in fwd)
    assert sum(bool(r["amount"]) for r in fwd) == 92
    assert sum(bool(r["foreign_share"]) for r in fwd) == 19
    assert sum("Ordinary gross proxy." in r["note"] for r in fwd) == 21
    assert sum("Bank credit day unverified." in r["note"] for r in fwd) == 4
    # A broad calendar is much larger than the population with size evidence.
    with_cash = [r for r in prior if r["scale_basis"] != "none"
                 and r["metric_known"] and r["metric_known"] < r["date"]]
    assert len(with_cash) == 8118
    assert sum(bool(r["foreign_share"]) or r["scale_basis"] == "foreign"
               for r in with_cash) == 2836


def test_peak_audit_never_ranks_a_future_update_as_gross(monkeypatch):
    monkeypatch.syspath_prepend(str(dv.HERE))
    import dividends_coverage as audit
    rows = read()
    assert audit.counts(rows) == (23258, 10611, 1377, 1270, 8118, 2836, 93, 92, 19)
    jp = audit.peak_payments([r for r in rows if r["ccy"] == "JPY"])
    assert len(jp) == 3082
    assert jp["7203"]["date"] == "2026-11-26"
    kr = audit.peak_payments([r for r in rows if r["ccy"] == "KRW"])
    assert set(kr) == {"005930", "000660", "005380", "017670", "035720"}
    idr = audit.peak_payments([r for r in rows if r["ccy"] == "IDR"])
    assert len(idr) == 14 and "GEMS" not in idr


def test_size_clock_covers_holdings_and_revisions():
    stated_date = (r"(?:foreign incl mainland |Pre-ex foreign |annual report |Terms updated |"
                   r"Rate update |filed |EDINET filing |PDF p (?:10|19), )(\d{4}-\d{2}-\d{2})")
    for r in read():
        if not r["foreign_share"] or r["scale_basis"] == "none":
            continue
        assert r["amount"] and r["metric_known"]
        for published in re.findall(stated_date, r["note"]):
            assert published <= r["metric_known"]
        if r["ccy"] == "IDR":
            # KSEI month end was Nov 30. The snapshot first appeared on Dec 6.
            assert r["metric_known"] >= "2026-12-06"


def test_rescheduled_and_repriced_taiwan_payments():
    by_id = {r["event_id"]: r for r in read()}
    rate = by_id["div_twd_6196_20180725"]
    assert rate["known_date"] == "2018-05-31" and rate["metric_known"] == "2018-07-04"
    revised = by_id["div_twd_1210_20191002"]
    assert revised["known_date"] == "2019-09-30" and "Replaces" in revised["note"]
    unverified = by_id["div_twd_3056_20150929"]
    assert not unverified["known_date"] and unverified["scale_basis"] == "none"


def test_overlapping_korean_issuer_and_aggregate():
    samsung = [r for r in read() if r["ccy"] == "KRW" and r["date"] == "2026-11-27"]
    assert {r["event_id"] for r in samsung} == {"div_krw_005930_20261127", "div_krw_kcif_20261127"}
    sized = [r for r in samsung if r["scale_basis"] != "none"]
    assert len(sized) == 1 and sized[0]["scale_basis"] == "foreign"
    assert sized[0]["known_date"] == "2026-11-25"
    assert sized[0]["amount"] == "15800000000000"


def test_agm_as_upper_bound_and_later_size():
    by_id = {r["event_id"]: r for r in read()}
    final = by_id["div_inr_mrf_20170811"]
    assert final["knowledge"] == "by" and final["known_date"] == "2017-08-04"
    assert final["amount"] == str(54 * 4241143)
    assert "2018.pdf" in final["known_source"] and "2017.pdf" in final["source"]
    assert by_id["div_inr_mrf_20170223"]["knowledge"] == "post"
    tcs = by_id["div_inr_tcs_20260612"]
    assert tcs["known_date"] < tcs["date"] < tcs["metric_known"]


def test_japan_one_payment_and_corrections():
    by_id = {r["event_id"]: r for r in read()}
    assert "div_jpy_7270_20260624" not in by_id
    subaru = by_id["div_jpy_7270_20260625"]
    assert subaru["amount"] == "41876000000"
    assert "Legal effective 2026-06-24" in subaru["note"]
    assert "div_jpy_4762_20261201" not in by_id
    assert by_id["div_jpy_4762_20261130"]["known_date"] == "2026-11-27"
    # Filing 5721 assigns a report date to the payment tag in error.
    assert "div_jpy_5721_20260630" not in by_id
    assert "div_jpy_9206_20260626" not in by_id
    assert "Ordinary nil." in by_id["div_jpy_9206-pref_20260626"]["note"]
    toyota = by_id["div_jpy_7203_20261126"]
    assert toyota["amount"] == str((14594987460 - 2816740147) * 50)
    assert toyota["foreign_share"] == "0.2280408402"
    assert toyota["metric_known"] == "2026-11-05"
    assert "Ordinary gross proxy" in toyota["note"]
    earlier = by_id["div_jpy_7203_20260526"]
    assert earlier["date"] < earlier["metric_known"]
    assert earlier["amount"] == "651697000000"
    assert "Ordinary gross proxy" not in earlier["note"]


def test_tdnet_columns_and_annual_total(monkeypatch):
    monkeypatch.syspath_prepend(str(dv.HERE))
    import dividends_tdnet as jp
    assert jp.iso_day("令和８年11月３日") == "2026-11-03"
    prior = "配当金の総額 ― 491百万円\n効力発生日 ― 2026年1月14日"
    assert jp.distribution(prior) is None
    two = ("基準日 2026年10月31日\n配当金総額 327 百万円 105 百万円\n"
           "効力発生日\n2027 年１月 15 日 ―\n（支払開始日）")
    assert jp.distribution(two)[:2] == ("2027-01-15", "327000000")
    template = """<data>
      <item name="DividendPayableDateAsPlanned" contextRef="CurrentYearInstant">2026年6月3日</item>
      <item name="DividendPerShare" unitRef="JPYPerShares"
       contextRef="CurrentYearDuration_YearEndMember_NonConsolidatedMember_ResultMember">25</item>
      <item name="DividendPerShare" unitRef="JPYPerShares"
       contextRef="CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember">{annual}</item>
      <item name="TotalDividendPaidAnnual" unitRef="JPY" scale="6"
       contextRef="CurrentYearDuration_AnnualMember_NonConsolidatedMember_ResultMember">320</item>
      </data>"""
    assert jp.xml_fields(template.format(annual=25))["annual"] == "320000000"
    assert not jp.xml_fields(template.format(annual=50))["annual"]
    assert not jp.xml_fields(template.format(annual=25))["visible"]
    sample = template.replace("<data>", "<data>配当支払開始予定日：2026 年 6 月 3 日")
    assert jp.xml_fields(sample.format(annual=25))["visible"] == "2026-06-03"
