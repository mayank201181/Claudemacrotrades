"""Annual UK comparators for the historical BoE archive. No joined histories."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import argparse
import json

import pandas as pd
import numpy as np
import requests

OECD = "https://sdmx.oecd.org/public/rest/"
URLS = {
    "gdp":OECD+"data/OECD.SDD.NAD,DSD_NAMAIN10@DF_TABLE1_EXPENDITURE_GROWTH,2.0/A.GBR...B1GQ.......?format=csvfile",
    "fiscal":OECD+"data/OECD.SDD.NAD,DSD_NASEC10@DF_TABLE12_BAL,1.1/A.GBR.S13...B9.......?format=csvfile",
    "job":OECD+"data/OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,1.0/GBR........A?format=csvfile",
    "nominal":OECD+"data/OECD.SDD.NAD,DSD_NAMAIN10@DF_TABLE1_EXPENDITURE,2.0/A.GBR...B1GQ....XDC.V..?format=csvfile",
    "cpi":OECD+"data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/GBR.A.N.CPI.IX._T.N._Z?format=csvfile",
}


def _file(root,key,url,fetch):
    root.mkdir(exist_ok=True,parents=True)
    path=root/key
    receipt=path.with_suffix(".json")
    if fetch and not receipt.exists():
        r=requests.get(url,timeout=90,allow_redirects=False)
        path.write_bytes(r.content)
        rec=dict(url=url,path=key,status=r.status_code,sha256=sha256(r.content).hexdigest(),
                 retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat())
        receipt.write_text(json.dumps(rec,sort_keys=True))
    rec=json.loads(receipt.read_text())
    if rec["url"]!=url or rec["sha256"]!=sha256(path.read_bytes()).hexdigest():
        raise ValueError("UK source receipt mismatch")
    return path,rec


# A privately archived discovery response may supply the same request for the
# same capture date. Later snapshots always request their own publisher data.
PROBES = {"gdp":"gdp_data","nominal":"nominal_gdp","fiscal":"fiscal_data","cpi":"cpi","job":"job_data"}
FILTERS = {
    "gdp":dict(SECTOR="S1",TRANSACTION="B1GQ",UNIT_MEASURE="PC",PRICE_BASE="L",
               TRANSFORMATION="G1",UNIT_MULT="0"),
    "nominal":dict(SECTOR="S1",TRANSACTION="B1GQ",UNIT_MEASURE="XDC",PRICE_BASE="V",
                   TRANSFORMATION="N",CURRENCY="GBP",UNIT_MULT="6"),
    "fiscal":dict(SECTOR="S13",TRANSACTION="B9",UNIT_MEASURE="XDC",PRICE_BASE="V",
                  TRANSFORMATION="N",ACCOUNTING_ENTRY="B",CURRENCY="GBP",UNIT_MULT="6"),
    "job":dict(MEASURE="UNE_LF_M",UNIT_MEASURE="PT_LF_SUB",TRANSFORMATION="_Z",
               ADJUSTMENT="N",AGE="Y_GE15",SEX="_T",ACTIVITY="_Z",UNIT_MULT="0"),
    "cpi":dict(METHODOLOGY="N",MEASURE="CPI",UNIT_MEASURE="IX",EXPENDITURE="_T",
               ADJUSTMENT="N",TRANSFORMATION="_Z"),
}


def _archive(raw,cutoff,fetch):
    root=raw/cutoff.strftime("%Y%m%dT%H%M%SZ")
    root.mkdir(parents=True,exist_ok=True)
    values,rows={},[]
    for key,url in URLS.items():
        prior=raw/"probe"/PROBES[key]
        if fetch and prior.exists() and not (root/key).exists():
            p,rec=_file(raw/"probe",PROBES[key],url,False)
            local=lambda x:pd.Timestamp(x).tz_convert("America/New_York").date()
            if local(rec["retrieved_utc"])==local(cutoff):
                (root/key).write_bytes(p.read_bytes())
                (root/(key+".json")).write_text(json.dumps(dict(rec,path=key),sort_keys=True))
        path,rec=_file(root,key,url,fetch)
        if rec["status"]!=200:
            raise OSError("OECD "+key+" returned HTTP "+str(rec["status"]))
        rows.append(dict(rec,path=path.relative_to(raw).as_posix()))
        frame=pd.read_csv(path,dtype=str)
        for field,code in dict(REF_AREA="GBR",FREQ="A",**FILTERS[key]).items():
            frame=frame.loc[frame[field].eq(code)]
        frame=frame.set_index("TIME_PERIOD").sort_index()
        frame.index=frame.index.astype(int)
        # A completed reference year is mandatory. Remove forecast rows even
        # for earlier years. Retain and identify provisional published figures.
        frame=frame[(frame.index<cutoff.year)&frame.OBS_STATUS.isin(["A","B","E","P"])].copy()
        frame["value"]=pd.to_numeric(frame.OBS_VALUE,errors="raise")
        if frame.empty or frame.index.duplicated().any() or not np.isfinite(frame.value).all():
            raise ValueError("Unexpected UK data schema "+key)
        values[key]=frame
    return values,pd.DataFrame(rows)


def _flags(frame):
    labels={"E":"estimated","P":"provisional","B":"series break"}
    items=[]
    for status,label in labels.items():
        years=frame.index[frame.OBS_STATUS.eq(status)].tolist()
        if years:
            desc=(str(years[0])+"–"+str(years[-1]) if len(years)>1 and years[-1]-years[0]+1==len(years)
                  else ", ".join(map(str,years)))
            items.append(f"OECD {label} {desc}.")
    return " ".join(items)


def build(raw: Path,target: Path,cutoff: pd.Timestamp,fetch: bool):
    """Write independent annual comparators, each in percent with pp changes."""
    raw,target,cutoff=Path(raw),Path(target),pd.Timestamp(cutoff).tz_convert("UTC")
    data,ledger=_archive(raw,cutoff,fetch)
    annual=target/"annual"
    annual.mkdir(exist_ok=True,parents=True)
    cpi=data["cpi"]
    prior=cpi.value.shift()
    # No cross-break inflation rate, interpolation or year substitution.
    usable=(cpi.index.to_series().diff().eq(1) & ~cpi.OBS_STATUS.eq("B")
            & cpi.BASE_PER.eq(cpi.BASE_PER.shift()))
    inflation=(100*(cpi.value/prior-1)).where(usable)
    gdp=data["nominal"].value
    if gdp.le(0).any() or cpi.value.le(0).any():
        raise ValueError("Nonpositive UK deflator or output")
    balance=100*data["fiscal"].value/gdp
    definitions=[
        ("GDPYOY","gdp","UK real GDP growth",data["gdp"].value,
         "OECD annual expenditure GDP growth in linked volumes at market prices. "
         "BoE’s long measure uses factor cost."),
        ("CPIYOY","cpi","UK CPI inflation",inflation,
         "Annual average national all-items CPI versus the preceding calendar year. "
         "No growth rate across a marked break or a rebasing."),
        ("UNEMP","job","UK unemployment",data["job"].value,
         "Annual unadjusted unemployment as a share of the labour force. OECD age group 15 and above, both sexes."),
        ("FISCAL","fiscal","UK general-government net lending",balance,
         "S13 B9 over same-year nominal GDP, both in millions of GBP. Negative means borrowing. "
         "General government has narrower coverage than the BoE public sector. "
         "GDP source "+URLS["nominal"]+" ."),
    ]
    coverage=[]
    for tag,key,name,series,text in definitions:
        asset="UK_"+tag+"_A"
        output=series.dropna().sort_index()
        if output.empty or not np.isfinite(output).all():
            raise ValueError("Unavailable UK annual comparator "+asset)
        years=output.index
        missing=sorted(set(range(int(years.min()),int(years.max())+1))-set(years))
        if missing:
            text+=" Missing within span "+", ".join(map(str,missing))+"."
        text+=" "+_flags(data[key])
        text+=" Standalone latest-vintage calendar-year comparison. Percent levels and percentage-point changes."
        dates=pd.to_datetime(years.astype(str)+"-01-01")
        result=pd.Series(output.to_numpy(),index=dates,name="close").rename_axis("date")
        result.to_csv(annual/(asset+".csv"),float_format="%.13g")
        coverage.append(dict(asset=asset,frequency="annual",unit="pp",name=name,source=URLS[key],
                             detail=" ".join(text.split()),first=dates[0].date(),last=dates[-1].date(),n=len(output)))
    out=pd.DataFrame(coverage)
    out.to_csv(target/"coverage_uk_tail.csv",index=False)
    ledger.to_csv(target/"sources_uk_tail.csv",index=False)
    return out


def verify(raw,target,cutoff):
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    with TemporaryDirectory(dir=raw.parent) as folder:
        with patch("socket.socket.connect",side_effect=AssertionError("Network on replay")):
            twin=Path(folder)
            coverage=build(raw,twin,cutoff,False)
        for path in twin.rglob("*.csv"):
            assert path.read_bytes()==(target/path.relative_to(twin)).read_bytes()
    for row in coverage.itertuples():
        path=target/"annual"/(row.asset+".csv")
        current=pd.read_csv(path,index_col="date").close
        assert len(current)==row.n and current.index.is_unique and current.index.is_monotonic_increasing
        previous=path.with_name(path.name.replace("UK_","BOE_",1))
        if previous.is_file():
            history=pd.read_csv(previous,index_col="date").close
            overlap=pd.concat([current,history],axis=1,join="inner").dropna()
            # Catch unit errors even when vintage or sector coverage differs.
            ratio=overlap.iloc[:,0].abs().median()/overlap.iloc[:,1].abs().median()
            assert .1<ratio<10, (row.asset,"scale mismatch")
            print(row.asset,len(overlap),"BoE years with matching scale")
    print("Annual UK files agree on offline replay")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("target",type=Path)
    p.add_argument("cutoff",type=pd.Timestamp)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    out=build(a.raw,a.target,a.cutoff,a.fetch)
    print(out[["asset","first","last","n"]].to_string(index=False))
    if a.verify:
        verify(a.raw,a.target,a.cutoff)
