"""Recompute public paths from ECB data and compare OECD business surveys. No price exports."""
from calendar import monthrange
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from functools import lru_cache
import io
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ecb import ROOT, OUT, OECD, IND, table, fetch

CACHE = Path(os.environ["C06_CACHE"]) / "countries"
LEDGER = {(r["country"],r["indicator"]):r
          for r in csv.DictReader((OUT.parents[1]/"g4/ledger.csv").open())
          if r["shown"]=="1" and r["source_status"]=="source_blocked"
          and r["endpoint"] in ("ec.europa.eu", "economy-finance.ec.europa.eu")}
MAPPING = {(r["country"],r["indicator"]):r for r in csv.DictReader((ROOT/"countries/source_map.csv").open())}
SNAP = json.loads((CACHE/"snapshot.json").read_bytes(),parse_float=D)["series"]
EA = "Euro area"
SINCE = "2024-10"
HOUSES = "Q.DE+FR+IT+ES+U2+CH._T.N._TR.TVAL.4D0.TB.N.IX"
INDUSTRY = "M.FR+IT+ES+DE+U2+I10.Y....."
EMP = "Q.Y.I10.....EMP+ULC_HW......"
EMP20 = "Q.Y.I9.W2.S1.S1._Z.EMP+ULC_HW.._T...."
OECD_URL = OECD+"DEU+FRA+ITA+ESP.M.BCICP+DE+SP+OB.PB.GTU+C.Y._Z..N?startPeriod=2024-10&format=csvfile"
CHECKS = []
SOURCES = {}
SENSITIVITY = []
DIFFERENCES = []
CONTROLS = []


def save(name, rows):
    with (OUT/name).open("w",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def month(period):
    yr, tail = period.split("-")
    return int(yr)*12 + (int(tail[1:])*3 if tail.startswith("Q") else int(tail))


def stamp(idx):
    year, m = divmod(idx-1,12)
    return date(year,m+1,monthrange(year,m+1)[1]).isoformat()


def panel(country, field):
    path = CACHE / "hist" / (country.lower().replace(" ","_")+".json")
    return {month(t[:7]):D(str(v)) for t,v in json.loads(path.read_bytes(),parse_float=D)[field]["p"] if v is not None}


@lru_cache(maxsize=None)
def load(flow, query):
    rows,meta = table(flow,query,startPeriod=SINCE)
    return rows,meta


def fetchkey(query, key):
    flow = key.split(".")[0]
    records,meta = load(flow,query)
    chosen = [r for r in records if r["KEY"]==key]
    assert chosen, key
    return chosen,meta


def levels(records):
    values = {month(r["TIME_PERIOD"]):D(r["OBS_VALUE"]) for r in records if r["OBS_VALUE"]}
    assert len(values)==len(records)
    return values


def transform(block, lag, digits):
    def rounded(x):
        return x.quantize(D("1").scaleb(-digits), rounding=ROUND_HALF_UP)
    return {d: rounded((v/block[d-lag]-1)*100 if lag else v)
            for d,v in block.items() if not lag or block.get(d-lag)}


def compare(country, field, authority, key, records, meta, lag, digits, adjustment):
    source = LEDGER[country,field]
    target = country+"/"+field
    points = panel(country,field)
    pinned = SNAP[target]
    obs = month(pinned["observation_date"][:7])
    assert max(points)==obs and stamp(obs)==pinned["observation_date"]==source["observation"]
    assert points[obs]==pinned["value"]
    xs = levels(records)
    official = transform(xs,lag,digits)
    dates = sorted(set(official).intersection(points))
    assert obs in dates
    status = {month(r["TIME_PERIOD"]):r["OBS_STATUS"] for r in records}
    assert all(status[t] in ("A","P","E","B") for t in dates)
    count = sum(official[d]==points[d] for d in dates)
    verdict = "match" if official[obs]==points[obs] else "different"
    if max(official)>obs:
        verdict += "_updated"
    digest = meta["sha256"]
    SOURCES[digest] = meta
    for t in dates:
        if official[t]!=points[t]:
            DIFFERENCES.append(dict(key=target,period=stamp(t),original_minus_alt_pp=points[t]-official[t],
                                    alternate_status=status[t],sha256=digest))
    CHECKS.append(dict(key=target,mapped_host=source["endpoint"],role=authority,alternate=key,
                       original=stamp(obs),alternate_latest=stamp(max(official)),status=status[obs],
                       result=verdict,history_from=stamp(dates[0]),overlap=len(dates),matches=count,
                       lag_months=lag,places=digits,adjustment=adjustment,sha256=digest))


def ecb():
    for geo,country in dict(DE="Germany",ES="Spain",FR="France",IT="Italy",U2=EA).items():
        key = f"RESR.Q.{geo}._T.N._TR.TVAL.4D0.TB.N.IX"
        rows,meta = fetchkey(HOUSES,key)
        assert all(r["UNIT_INDEX_BASE"]=="2025=100" and "All dwelling types, new and existing" in r["TITLE_COMPL"]
                   for r in rows)
        compare(country,"house_prices_quarterly","Eurostat via ECB",key,rows,meta,12,4,"NSA")
    for geo,country,query in [("U2",EA,"M.U2.N.041000.4D0.ANR"),
                              ("IT","Italy","M.I10+IT.N.000000+XEF000+041000.4D0.ANR+INX+MOR")]:
        key = f"HICP.M.{geo}.N.041000.4D0.ANR"
        rows,meta = fetchkey(query,key)
        assert all(r["UNIT"]=="PCCH" and r["COMPILING_ORG"]=="4D0" for r in rows)
        compare(country,"rent_cpi","Eurostat via ECB",key,rows,meta,0,1,"NSA")
    for field,code,concept in [
            ("capital_goods_output","Y.PROD.NS0050","MIG Capital Goods Industry"),
            ("industrial_production","Y.PROD.NS0020","Total Industry (excluding construction)"),
            ("nominal_retail_sales","Y.TOVT.2G4700","Retail trade including fuel"),
            ("retail_sales","Y.TOVV.2G4700","Retail trade including fuel"),
            ("ppi","N.PRIN.NS0020","Producer Price Index, domestic sales")]:
        key = f"STBS.M.I10.{code}.4D0.N.IX"
        rows,meta = fetchkey(INDUSTRY if code[0]=="Y" else "M.I10.N.....",key)
        assert all(concept in r["TITLE_COMPL"] and r["DISS_ORG"]=="4D0" for r in rows)
        compare(EA,field,"Eurostat via ECB",key,rows,meta,12,4,"SCA" if code[0]=="Y" else "NSA")
    for connector,query,labels in [
            ("B.B1GQ._Z._Z._Z.EUR.LR.N","Q.Y.I10.....B1GQ......",[("real_gdp_qoq",3,1),("real_gdp_yoy",12,1)]),
            ("_Z.EMP._Z._T._Z.PS._Z.N",EMP,[("employment_change",3,1),("employment",12,4)])]:
        key = "MNA.Q.Y.I10.W2.S1.S1."+connector
        rows,meta = fetchkey(query,key)
        assert all(r["COMPILING_ORG"]=="4D0" and "Calendar and seasonally adjusted" in r["COMMENT_TS"]
                   for r in rows)
        for field,lag,digits in labels:
            compare(EA,field,"Eurostat via ECB",key,rows,meta,lag,digits,"SCA")
    for field,query,key,concept,adj in [
            ("government_debt_gdp","Q.N.I10..S13.............",
             "GFS.Q.N.I10.W0.S13.S1.C.L.LE.GD.T._Z.XDC_R_B1GQ_CY._T.F.V.N._T","Maastricht debt","NSA"),
            ("budget_balance_gdp","Q.Y.I10..S13.............",
             "GFS.Q.Y.I10.W0.S13.S1._Z.B.B9._Z._Z._Z.XDC_R_B1GQ._Z.S.V.N._T","Net lending","SCA"),
            ("unemployment","M.I10.S....","LFSI.M.I10.S.UNEHRT.TOTAL0.15_74.T","European Labour Force Survey","SA")]:
        rows,meta = fetchkey(query,key)
        assert all(concept in (r.get("TITLE_COMPL") or r.get("COMMENT_TS")) for r in rows)
        compare(EA,field,"ECB equivalent",key,rows,meta,0,1,adj)


def households():
    raw,meta = load("QSA","Q.Y.DE+FR+ES+IT+I10..S1M....B6G+D8+B8G.........")
    for area,country in dict(DE="Germany",FR="France",IT="Italy",I10=EA).items():
        rows = [r for r in raw if r["REF_AREA"]==area]
        assert all(r["COMPILING_ORG"]=="4D0" and r["UNIT_MULT"]=="6" for r in rows)
        ratios = []
        for t in sorted({r["TIME_PERIOD"] for r in rows}):
            period = [r for r in rows if r["TIME_PERIOD"]==t]
            tab = {r["STO"]+r["ACCOUNTING_ENTRY"]:D(r["OBS_VALUE"])
                   for r in period if r["UNIT_MEASURE"]=="XDC"}
            pension = tab["D8B"] if area=="I10" else tab["D8C"]-tab["D8D"]
            rate = 100*tab["B8GB"]/(tab["B6GB"]+pension)
            if area=="I10":
                direct = next(r for r in period if r["UNIT_MEASURE"]=="XDC_R_B6GA")
                assert abs(rate-D(direct["OBS_VALUE"]))<D("0.000005")
            assert len({r["OBS_STATUS"] for r in period})==1
            ratios.append(dict(TIME_PERIOD=t,OBS_STATUS=period[0]["OBS_STATUS"],OBS_VALUE=str(rate)))
        compare(country,"household_saving_rate","Eurostat via ECB",
                f"QSA.Q.Y.{area}.W0.S1M.S1 B8G / (B6G + net D8)",ratios,meta,0,2,"SCA")
    # Spain publishes D8 receivable, with no debit in the ECB feed. Cross-check
    # through the gross saving plus individual consumption identity instead.
    spanish,meta = load("QSA","Q.Y.ES..S1M.............")
    ratios = []
    for t in sorted({r["TIME_PERIOD"] for r in spanish}):
        period = [r for r in spanish if r["TIME_PERIOD"]==t and r["STO"] in ("B8G","P31","B6G","D8")]
        assert all(r["COMPILING_ORG"]=="4D0" and r["UNIT_MULT"]=="6" and r["UNIT_MEASURE"]=="XDC"
                   for r in period)
        assert len({r["OBS_STATUS"] for r in period})==1
        vals = {r["STO"]+r["ACCOUNTING_ENTRY"]:D(r["OBS_VALUE"]) for r in period}
        total = vals["B8GB"]+vals["P31D"]
        assert total==vals["B6GB"]+vals["D8C"]-vals.get("D8D",0)
        ratios.append(dict(TIME_PERIOD=t,OBS_STATUS=period[0]["OBS_STATUS"],OBS_VALUE=str(100*vals["B8GB"]/total)))
    compare("Spain","household_saving_rate","Eurostat via ECB",
            "QSA.Q.Y.ES.W0.S1M.S1 B8G / (B8G + P31)",ratios,meta,0,2,"SCA")


def oecd():
    raw, meta = fetch(OECD_URL)
    series = defaultdict(list)
    fields = {("BCICP","C","_Z"):"manufacturing_confidence",
              ("BCICP","GTU","_Z"):"services_confidence",
              ("SP","C","FT"):"manufacturing_selling_prices_survey",
              ("DE","GTU","T"):"services_demand_survey",
              ("OB","C","C"):"manufacturing_order_books"}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        which = r["MEASURE"],r["ACTIVITY"],r["TIME_HORIZ"]
        if which not in fields:
            continue
        field = fields[which]
        country = dict(DEU="Germany",FRA="France",ITA="Italy",ESP="Spain")[r["REF_AREA"]]
        if (country,field) not in LEDGER:
            continue
        assert r["UNIT_MEASURE"]=="PB" and r["ADJUSTMENT"]=="Y" and r["METHODOLOGY"]=="N"
        key = ".".join(r[k] for k in ("REF_AREA","FREQ","MEASURE","UNIT_MEASURE","ACTIVITY",
                                       "ADJUSTMENT","TRANSFORMATION","TIME_HORIZ","METHODOLOGY"))
        series[country,field,key].append(r)
    for (country,field,key),rows in sorted(series.items()):
        compare(country,field,"OECD survey control","DF_BTS/"+key,rows,meta,0,2,"SA balance vs OECD Y")
        if field=="services_demand_survey":
            actual = panel(country,field)
            other = [r for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
                     if r["REF_AREA"]==rows[0]["REF_AREA"] and r["ACTIVITY"]=="GTU"
                     and r["MEASURE"]=="DE" and r["TIME_HORIZ"]=="FT"]
            expectations = levels(other)
            overlap = sorted(actual.keys() & expectations.keys())
            count = sum(actual[t]==expectations[t] for t in overlap)
            CONTROLS.append(dict(key=country+"/"+field,candidate=key.replace(".T.",".FT."),
                            reason="Future rather than past demand",observed=stamp(max(expectations)),
                            agreement=f"{count}/{len(overlap)}",sha256=meta["sha256"]))


def exclusions():
    for country,item in [("I10","000000"),("U2","000000"),("U2","XEF000")]:
        key = f"HICP.M.{country}.N.{item}.4D0.ANR"
        query = ("M.I10+IT.N.000000+XEF000+041000.4D0.ANR+INX+MOR" if country=="I10"
                 else "M.U2.N.000000+XEF000.4D0.ANR+INX")
        rows,meta = fetchkey(query,key)
        last = max(rows,key=lambda r:r["TIME_PERIOD"])
        SOURCES[meta["sha256"]]=meta
        field = "cpi_yoy" if item=="000000" else "core_cpi_yoy"
        reason = ("Changing membership" if country=="U2" else "Fixed perimeter available only to prior month")
        CONTROLS.append(dict(key=EA+"/"+field,candidate=key, reason=reason,
                        observed=stamp(month(last["TIME_PERIOD"])),agreement="excluded",sha256=meta["sha256"]))
    raw,meta = fetch(IND+"DEU+ITA+ESP+FRA+CHE.M+Q..IX..Y._Z._Z.N?startPeriod=2024-10&format=csvfile")
    SOURCES[meta["sha256"]]=meta
    offers={r["MEASURE"]+"/"+r["ACTIVITY"] for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))}
    if "TOVM/G47" in offers:
        CONTROLS.append(dict(key="DE FR IT ES CH/nominal_retail_sales",candidate="DF_INDSERV TOVM G47",
                        reason="Volume cannot validate nominal turnover",observed="",agreement="excluded",
                        sha256=meta["sha256"]))


def gaps():
    for field,suffix,org in [("hours_worked","EMP._Z._T._Z.HW._Z.N","4D0"),
                             ("unit_labour_costs","ULC_HW._Z._T._Z.IX.D.N","4F0"),
                             ("employment","EMP._Z._T._Z.PS._Z.N","4D0")]:
        source = MAPPING[EA,field]
        params = parse_qs(urlsplit(source["url"]).query)
        selected = json.loads(source["params"]).get("keys",{}).get("geo",params["geo"][0])
        assert selected==("EA21" if field=="employment" else "EA")
        assert selected in params["geo"] and params["s_adj"]==["SCA"]
        assert params["na_item"]==(["NULC_HW"] if suffix.startswith("ULC_") else ["EMP_DC"])
        expected = {"hours_worked":"THS_HW","employment":"THS_PER","unit_labour_costs":"I20"}
        assert params["unit"]==[expected[field]]
        if field=="hours_worked":
            assert params["nace_r2"]==["TOTAL"]
        key = "MNA.Q.Y.I10.W2.S1.S1._Z."+suffix
        rows, meta = fetchkey(EMP,key)
        assert all(r["COMPILING_ORG"]==org and "Total economy, Total - All activities" in r["COMMENT_TS"]
                   and "Calendar and seasonally adjusted" in r["COMMENT_TS"] for r in rows)
        assert all(r["UNIT_MULT"]==("0" if org=="4F0" else "3") for r in rows)
        if org=="4F0":
            assert all("2020)" in r["DATA_COMP"] for r in rows)
        old, vintage = fetchkey(EMP20,key.replace(".I10.",".I9."))
        for m in (meta,vintage):
            SOURCES[m["sha256"]]=m
        fixed, prior = levels(rows), levels(old)
        calculated = transform(fixed,12,4)
        dashboard = panel(EA,field)
        obs = max(dashboard)
        for t in sorted(set(calculated).intersection(dashboard)):
            # Start at the December immediately before the most recent observation year.
            if t < ((obs-1)//12)*12 or t-12 not in prior or t>obs:
                continue
            combined = transform({t:fixed[t],t-12:prior[t-12]},12,4)[t]
            SENSITIVITY.append(dict(key=EA+"/"+field,period=stamp(t),geo=selected,
                alternate=key,compiler=org,desk_minus_fixed_pp=dashboard[t]-calculated[t],
                desk_minus_mixed_pp=dashboard[t]-combined if t%12 else "",ea20_tail=stamp(max(prior)),
                ea21_sha256=meta["sha256"],ea20_sha256=vintage["sha256"]))


if __name__=="__main__":
    ecb()
    households()
    oecd()
    exclusions()
    gaps()
    assert len({r["key"] for r in CHECKS})==len(CHECKS)
    save("matches.csv", sorted(CHECKS,key=lambda x:x["key"]))
    save("composition.csv",SENSITIVITY)
    save("controls.csv",CONTROLS)
    with (OUT/"differences.csv").open("w",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=["key","period","original_minus_alt_pp","alternate_status","sha256"],
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(DIFFERENCES)
    save("sources.csv", sorted(SOURCES.values(),key=lambda x:x["url"]))
    print(Counter((r["role"],r["result"]) for r in CHECKS))
    for role in sorted({r["role"] for r in CHECKS}):
        block=[r for r in CHECKS if r["role"]==role]
        print(role, sum(r["matches"] for r in block), "of",sum(r["overlap"] for r in block))
