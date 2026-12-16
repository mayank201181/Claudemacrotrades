"""Series inventory, timing and limits at each pinned build. No trading inference."""
from collections import Counter
import csv
from datetime import date, datetime, time, timedelta
import json
from zoneinfo import ZoneInfo

from access import ALT, DAY, FLOWS, HERE


ASIA_ECON={"CHN","KOR","TWN","SGP","HKG","VNM","MYS","IDN"}
ALT_SCOPE={
    "tsa":("TSA","US holiday offsets","Throughput can precede monthly airport counts","Weather and cancellations affect checkpoints. Fares and spending unobserved"),
    "jet":("jet","W-Fri","Product supplied precedes monthly EIA balances","Includes non-passenger use. Inventory timing and cargo matter"),
    "gasoline":("jet","W-Fri","Product supplied precedes monthly EIA balances","Inventory and efficiency confound miles travelled"),
    "claims":("claims","W-Sat","Initial claims can arrive before monthly payroll reports","Filings differ from layoffs, payroll employment and hiring"),
    "wei":("WEI_publisher","W-Sat","Coincident composite on a four-quarter GDP growth scale","Shared inputs limit independent corroboration. No forward GDP estimate"),
    "hk_mainland":("HK_arrivals","Lunar and Golden Week","Border counts precede monthly visitor and retail data","Same-day returns, repeat entries and trip mix affect spending per arrival"),
    "dts_withheld":("DTS","W-Fri","Deposit receipts can precede payroll and personal-income reports","Nominal tax receipts depend on remittance dates, rates and the Feb 2023 splice"),
}
FLOW_SCOPE={
    "kr_foreign_kospi":("KR","100m KRW","KOSPI foreign + other foreign investor net","Settlement and hedge share unobserved"),
    "kr_foreign_kosdaq":("KR","100m KRW","KOSDAQ foreign + other foreign investor net","Separate venue universe from KOSPI"),
    "kr_retail_kospi":("KR","100m KRW","KOSPI domestic individual net","No direct measure of overseas purchases or FX"),
    "kr_inst_kospi":("KR","100m KRW","KOSPI institutions net, excludes other corporations","No direct measure of offshore allocations"),
    "tw_foreign":("TW","TWD","TWSE foreign net including foreign dealers and mainland investors","Listed shares only. OTC activity and exporter conversion absent"),
    "hk_southbound":("HK","HKD mn","Shanghai and Shenzhen southbound buy less sell","Mainland purchases of HK stocks. Currency and financing choices unobserved"),
    "vn_foreign":("VN","VND","HOSE foreign value bought less sold","Excludes other Vietnamese venues and currency conversion"),
    "ph_foreign":("PH","PHP thousand","PSE daily net foreign purchases","Daily dates arrive in weekly batches. No same-day publication inference"),
    "in_fpi_equity":("IN","USD mn","NSDL FPI equity subtotal including primary and exchange trades","Reporting date follows trade. USD conversion by NSDL"),
    "in_fpi_debt":("IN","USD mn","NSDL FPI debt combines General, VRR and FAR","Reporting date follows trade. USD conversion by NSDL"),
    "jp_nonres_equity":("JP","100m JPY","Non-resident purchases of Japanese equity and fund shares","Net acquisition. Fund classification changed in January 2014"),
    "jp_nonres_bonds":("JP","100m JPY","Non-resident net acquisition of long-term Japanese debt","Includes debt beyond JGBs and excludes money market instruments"),
    "jp_res_equity":("JP","100m JPY","Resident purchases of foreign equity and fund shares","Positive is outward. Fund classification changed in January 2014"),
    "jp_res_bonds":("JP","100m JPY","Resident purchases of foreign long-term debt","Positive is outward. Hedge ratio and currency mix unobserved"),
}
DUE={"KR":time(19,30),"TW":time(16,30),"HK":time(17,30),"VN":time(17),"PH":time(19),"IN":time(21),"JP":time(9)}
HEAD=["tab","id","as_of","due_or_max_lag","state_at_build","desk_source_as_labelled","publisher_check","unit_at_input",
      "basis","publication_sequence","limits","flow_observations","flow_backlog"]


def alt_timing(p):
    key=p["id"]
    if key in ALT_SCOPE:
        return ALT_SCOPE[key]
    if key.startswith("indeed_"):
        return ("Indeed","7-day trailing total postings SA","Can appear before vacancy surveys",
                "Platform coverage and revisions change the level. Vacancies differ from hires")
    if key.startswith("pw_cp_"):
        return ("PortWatch","364d","AIS counts describe passage before later shipping statistics",
                "Ships differ in size and cargo. Rerouting can move several passages for one voyage")
    assert key.startswith(("pw_exp_","pw_imp_"))
    calendar="Lunar and Golden Week" if p["country"] in ASIA_ECON else "364d"
    return ("PortWatch",calendar,"AIS tonnes may precede monthly customs detail",
            "Revision-prone physical estimate. Bulk mix, prices, land and air shipments can break the link to total value")


def flow_timing(source,basis):
    if source=="JP":
        return "Thursday after Saturday close",basis+" · designated reporters","Prior-week securities transactions"
    if source=="PH":
        return "Friday report",basis+" · trade date","Trade week released in arrears"
    if source=="IN":
        return "daily report",basis+" · report date","Generally reports prior trading day"
    if source=="KR":
        basis+=" · KRX plus NXT from 4 Mar 2025"
    return "session",basis+" · trade date","Observed trading precedes any later balance-of-payments release"


def expected(src):
    """The pinned Asian build was on an open weekday after all same-day cutoffs."""
    now=datetime.fromisoformat(FLOWS["built_at"]).astimezone(ZoneInfo("Asia/Singapore"))
    assert now.date()==DAY and now.time()>DUE[src] and DAY.weekday()<5
    if src=="JP":
        return DAY-timedelta(days=(DAY.weekday()-3)%7+5)
    if src=="PH":
        return DAY-timedelta(days=(DAY.weekday()-4)%7)
    return DAY


def main():
    status=json.loads((HERE/"access.json").read_text())["publishers"]
    rows=[]
    for p in ALT["series"]:
        source,basis,lead,lim=alt_timing(p)
        flag=status[source]["status"]
        if flag=="accessible":
            flag="release + calculations matched"
        if source=="jet":
            flag="historical workbook matched, release table source_blocked"
        rows.append(["Alt",p["id"],p["as_of"],f'{p["max_lag"]}d',p["state"],p["source"],flag,p["unit"],basis,lead,lim,"",""])
    for p in FLOWS["series"]:
        src,unit,definition,lim=FLOW_SCOPE[p["id"]]
        due,basis,timing=flow_timing(src,definition)
        assert str(expected(src))==p["expected"]==p["as_of"] and p["state"]=="current"
        flag=status[src]["status"]
        if src=="JP":
            flag="latest matched, missing historical weeks"
        elif src=="TW":
            flag="latest dealer-inclusive net matched"
        pending=str(p["backlog"])+(" weeks" if src=="PH" else " days") if p["backlog"] else ""
        rows.append(["Asia flows",p["id"],p["as_of"],f"{due} {DUE[src]:%H:%M} SGT",p["state"],p["source"],
                     flag,unit,basis,timing,lim,p["n_obs"],pending])
    with (HERE/"coverage.csv").open("w",newline="") as fh:
        w=csv.writer(fh,lineterminator="\n")
        w.writerows([HEAD]+rows)
    print(Counter((r[0],r[6]) for r in rows))


if __name__=="__main__":
    main()
