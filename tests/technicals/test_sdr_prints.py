"""Synthetic economic/lifecycle regressions. No public or private market quotes."""
import csv
from datetime import date, timedelta
from io import StringIO
from zipfile import ZipFile

import pytest

from technicals import sdr_prints as sdr


def row(ident, **values):
    base = dict.fromkeys(sdr._REQUIRED, "")
    base.update({
        "Dissemination Identifier": str(ident), "Action type": "NEWT", "Event type": "TRAD",
        "Execution Timestamp": "2026-02-10T17:00:00Z", "Effective Date": "2026-02-12",
        "Expiration Date": "2031-02-12", "UPI FISN": "NA/Swap OIS USD",
        "UPI Underlier Name": "USD-SOFR-OIS Compound", "Unique Product Identifier": "FAKE",
        "Package indicator": "FALSE", "Notional currency-Leg 1": "USD", "Notional currency-Leg 2": "USD",
        "Settlement currency-Leg 1": "USD", "Fixed rate-Leg 1": "0.0123",
        "Notional amount-Leg 1": "100", "Notional amount-Leg 2": "100",
        "Fixed rate payment frequency period-Leg 1": "YEAR",
        "Floating rate payment frequency period-Leg 2": "YEAR",
    })
    base.update(values)
    return base


def report(tmp_path, day, rows):
    path = tmp_path / (day + ".zip")
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=sorted(sdr._REQUIRED))
    writer.writeheader()
    writer.writerows(rows)
    with ZipFile(path, "w") as z:
        z.writestr("CFTC_CUMULATIVE_RATES_" + day.replace("-", "_") + ".csv", stream.getvalue())
    return sdr.parse_archive(path)


def update(ident, parent, kind="CORR", **values):
    return row(ident, **{"Original Dissemination Identifier":str(parent), "Action type":kind,
                         "Event type":"", **values})


def test_disclosed_notional_median_and_unclipped_percentiles(tmp_path):
    trades = [row(i, **{"Fixed rate-Leg 1":str(i / 10000), "Notional amount-Leg 1":n,
                       "Notional amount-Leg 2":n, "Execution Timestamp":"2026-02-10T17:00:00Z"})
              for i,n in [(7,"100"),(12,"300+"),(18,"100"),(20,"100")]]
    doc = report(tmp_path,"2026-02-10",trades)
    bar = sdr.aggregate_archives([doc])["USDSOFR"]["2026-02-10"]
    assert bar == pytest.approx({"print_count":4,"open":7,"close":12,"low":8.5,"high":19.4,"settlement_native":4,"settlement_usd":0,"settlement_undeclared":0})
    assert bar["open"] < bar["low"]
    # Capped notional affects only the median; the tail range counts executions equally.
    assert sdr._bar([(0, 1, -0.5, 1, "native"), (1, 2, 1.5, 1, "native")])["close"] == -.5


def test_lifecycle_replacement_cancellation_revival_and_duplicates(tmp_path):
    first = report(tmp_path, "2026-02-10", [row(1), row(2), row(3, **{"Package indicator":"TRUE"}),
         row(4, **{"Event type":"NOVA"}), row(7)])
    second = report(tmp_path,"2026-02-11",[
        update(11,1,**{"Fixed rate-Leg 1":".01"}), update(12,11,"EROR"),
        update(13,2,**{"Package indicator":"TRUE"}), update(14,3,**{"Fixed rate-Leg 1":".02"}),
        update(15,4,**{"Fixed rate-Leg 1":".03"}), update(16,12,"REVI",**{"Fixed rate-Leg 1":".04"}),
        update(17,7,"TERM"), update(18,17,**{"Fixed rate-Leg 1":".99"}),
        update(19,1,"MODI"), update(20,19,**{"Fixed rate-Leg 1":".99"})])
    bar=sdr.aggregate_archives([second,first])["USDSOFR"]["2026-02-10"]
    assert bar["print_count"]==3
    assert bar["open"]==400 and bar["close"]==200
    with pytest.raises(ValueError,match="Duplicate"):
        sdr.aggregate_archives([first,first])


def test_strict_index_settlement_and_local_date(tmp_path):
    def china(ident, settlement, upi):
        return row(ident, **{"UPI FISN":"NA/Swap Fxd Flt CNY", "UPI Underlier Name":"CNY-Fixing Repo Rate",
                "Notional currency-Leg 1":"CNY","Notional currency-Leg 2":"CNY",
                "Settlement currency-Leg 1":settlement, "Unique Product Identifier":upi,
                "Floating rate reset frequency period-leg 2":"WEEK","Floating rate reset frequency period multiplier-leg 2":"1"})
    rows = [china(1,"USD","BOTH"), china(2,"CNY","BOTH"), china(3,"","BOTH"), china(4,"CNY","NATIVE"),
            china(5,"","NATIVE"),china(6,"USD","OFFSHORE"),china(7,"","OFFSHORE")]
    # UTC session day differs from the Tokyo execution date (Tuesday UTC / Wednesday Tokyo).
    rows.append(row(8,**{"UPI FISN":"NA/Swap OIS JPY","UPI Underlier Name":"JPY-TONA-OIS Compound",
                       "Notional currency-Leg 1":"JPY","Notional currency-Leg 2":"JPY","Settlement currency-Leg 1":"JPY",
                       "Execution Timestamp":"2026-02-04T23:30:00Z", "Effective Date":"2026-02-06",
                       "Expiration Date":"2031-02-06"}))
    doc=report(tmp_path,"2026-02-10",rows)
    bars=sdr.aggregate_archives([doc])
    china_bar = bars["CNYFR007"]["2026-02-11"]
    assert (china_bar["print_count"], china_bar["settlement_native"],
            china_bar["settlement_usd"], china_bar["settlement_undeclared"]) == (7, 2, 2, 3)
    assert len(bars["JPYTONA"])==1 and "2026-02-05" in bars["JPYTONA"]
    assert sdr.aggregate_archives([doc], include_undeclared=False)["CNYFR007"]["2026-02-11"]["print_count"]==4


@pytest.mark.parametrize("overrides", [
    {"Effective Date":"2026-02-17"}, {"Expiration Date":"2032-02-12"},
    {"UPI Underlier Name":"USD-SOFR CME Term"}, {"Amendment indicator":"TRUE"},
    {"Notional currency-Leg 2":"EUR"}, {"Exchange rate basis":"FX"}, {"Settlement currency-Leg 1":"CAD"}, {"Package indicator":"TRUE"}, {"Other payment amount":"1"},
    {"Spread-Leg 2":"0.0001"}, {"Notional amount in effect on associated effective date-Leg 1":"100;50"},
    {"Embedded Option type":"CANC"}, {"Fixed rate-Leg 1":"nan"}, {"Notional amount-Leg 1":"0;100"},
])
def test_reject_nonstandard_contracts(tmp_path,overrides):
    doc=report(tmp_path,"2026-02-10",[row(1,**overrides)])
    assert not any(sdr.aggregate_archives([doc]).values())


def test_5y_tenor_boundaries_and_third_spot_business_day(tmp_path):
    # On 10 February T+3 is Friday 13 February. Use the first/last included
    # integer tenor lengths (365.25 day year), plus a day immediately outside each.
    start=date(2026,2,13)
    rows=[row(k, **{"Effective Date":str(start),"Expiration Date":str(start+timedelta(days=n))})
          for k,n in enumerate([1734,1735,1917,1918],1)]
    bars=sdr.aggregate_archives([report(tmp_path,"2026-02-10",rows)])
    assert bars["USDSOFR"]["2026-02-10"]["print_count"]==2


def test_single_currency_deliverable_market_accepts_undeclared_without_inference(tmp_path):
    blank = {"Settlement currency-Leg 1": ""}
    early = report(tmp_path, "2026-02-10", [row(101, **blank)])
    later = report(tmp_path, "2026-02-11", [row(102)])
    assert sdr.aggregate_archives([early])["USDSOFR"]["2026-02-10"]["print_count"] == 1
    assert sdr.aggregate_archives([early, later])["USDSOFR"]["2026-02-10"]["print_count"] == 2
    assert sdr.aggregate_archives([early, later], include_undeclared=False)["USDSOFR"]["2026-02-10"]["print_count"] == 1


def test_reports_apply_in_publication_order_with_parents_before_children(tmp_path):
    original = report(tmp_path, "2026-02-10", [row(400)])
    # A correction referencing another correction has a smaller numeric ID.
    second = report(tmp_path, "2026-02-11", [
        update(302, 400, **{"Fixed rate-Leg 1": ".01"}),
        update(301, 302, **{"Fixed rate-Leg 1": ".02"}),
    ])
    assert sdr.aggregate_archives([original, second])["USDSOFR"]["2026-02-10"]["close"] == 200
    # Later published reports should supersede older revisions even when both
    # refer directly to the original, and are submitted in reverse file order.
    last = report(tmp_path, "2026-02-12", [update(201, 400, "EROR")])
    assert not sdr.aggregate_archives([last, original, second])["USDSOFR"]


def test_chilean_icp_legacy_name_and_native_currency(tmp_path):
    base = {"UPI FISN": "NA/Swap Fxd Flt CLP", "UPI Underlier Name": "CLP-TNA",
            "Notional currency-Leg 1": "CLP", "Notional currency-Leg 2": "CLP",
            "Settlement currency-Leg 1": "USD"}
    doc = report(tmp_path, "2026-02-10", [
        row(1, **base),
        row(2, **{**base, "UPI FISN": "NA/Swap OIS CLP"}),
        row(3, **{**base, "UPI FISN": "NA/Swap Fxd Flt CLF CLP", "Notional currency-Leg 1": "CLF"}),
    ])
    bar = sdr.aggregate_archives([doc])["CLPICP"]["2026-02-10"]
    assert bar["print_count"] == bar["settlement_usd"] == 2
