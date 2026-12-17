"""Monthly US activity histories with retrospective reference-month labels.

Use --fetch once per UTC cutoff and replay the verified observations offline.
Sources are official FRED CSV, original publisher CSV staged privately or
publicly indexed FRED tables saved to raw/index/<series>.txt.
"""
from __future__ import annotations
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
from io import BytesIO
import argparse
import os
import re

import numpy as np
import pandas as pd
import requests

TABLE = "https://fred.stlouisfed.org/data/"
GRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
KEYS = {"UNRATE":"UNRATE","INDPRO":"INDPRO","M1202AUSM510NNBR":"USH_IND_ACTIVITY_M"}


def _capture(raw,cutoff):
    root=raw/cutoff.strftime("%Y%m%dT%H%M%SZ")
    root.mkdir(parents=True,exist_ok=True)
    if (root/"direct.csv").exists():
        return
    rows=[]
    staged=Path(os.environ.get("C04_STAGED_HISTORY",raw.parent.parent/"staged"/"history"))
    for code in KEYS:
        source=GRAPH+code
        files=[p for p in staged.rglob("*.csv") if p.stem.upper()==code]
        if len(files)>1:
            raise ValueError("Ambiguous staged publisher file for "+code)
        if files:
            kind,data,status="staged",files[0].read_bytes(),200
        else:
            kind="direct"
            try:
                r=requests.get(source,timeout=45,allow_redirects=False)
                data,status=r.content,r.status_code
            except requests.RequestException:
                data,status=b"",0
        name=code+"_"+kind
        (root/name).write_bytes(data)
        rows.append(dict(series=code,kind=kind,url=source,path=(root/name).relative_to(raw).as_posix(),
                         status=status,sha256=sha256(data).hexdigest(),
                         retrieved_utc=datetime.now(timezone.utc).isoformat()))
    pd.DataFrame(rows).to_csv(root/"direct.csv",index=False)

TITLES = {"UNRATE":"Unemployment Rate","INDPRO":"Industrial Production: Total Index",
          "M1202AUSM510NNBR":"Index of Industrial Activity for United States"}
DETAIL = {
    "UNRATE":"BLS headline unemployment, seasonally adjusted. Published percent converted to bp.",
    "INDPRO":"Board G.17 seasonally adjusted industrial output index. Changes measured in percent.",
    "M1202AUSM510NNBR":"NBER m12002a. Percent of norm, unadjusted for seasonality. "
                      "Rorty then AT&T. A distinct historical proxy with a changing source and trend benchmark. "
                      "No splice to INDPRO. https://fred.stlouisfed.org/series/M1202AUSM510NNBR",
}


def _archive(raw,cutoff,fetch):
    root=raw/cutoff.strftime("%Y%m%dT%H%M%SZ")
    if fetch and not (root/"sources.csv").exists():
        _capture(raw,cutoff)
        rows=pd.read_csv(root/"direct.csv").to_dict("records")
        for row in list(rows):
            code,status=row["series"],row["status"]
            if status==200 or status in (401,403,429,451):
                continue
            # Accept an independently archived public FRED table only. The
            # publisher also represents some longer tables with a .txt suffix.
            path=raw/"index"/(code+".txt")
            if path.exists():
                data=path.read_bytes()
                source=re.search(r"(?m)^URL: (\S+)",data.decode())[1]
                if source not in [TABLE+code,TABLE+code+".txt"]:
                    raise ValueError("Unexpected indexed source "+code)
                receipt=root/(code+"_index")
                receipt.write_bytes(data)
                rows.append(dict(series=code,kind="index",url=source,path=receipt.relative_to(raw).as_posix(),
                                 status=200,sha256=sha256(data).hexdigest(),
                                 retrieved_utc=datetime.fromtimestamp(path.stat().st_mtime,tz=timezone.utc).isoformat()))
        pd.DataFrame(rows).to_csv(root/"sources.csv",index=False)
    ledger=pd.read_csv(root/"sources.csv")
    if set(ledger.series)!=set(KEYS) or ledger.path.duplicated().any():
        raise ValueError("Invalid US activity ledger")
    for row in ledger.itertuples():
        valid=[TABLE+row.series,TABLE+row.series+".txt"] if row.kind=="index" else [GRAPH+row.series]
        p=raw/row.path
        if p.parent!=root or row.url not in valid or sha256(p.read_bytes()).hexdigest()!=row.sha256:
            raise ValueError("US activity checksum mismatch")
    return ledger


def _source(raw,ledger,code):
    rows=ledger.loc[(ledger.series==code)&(ledger.status==200)]
    if rows.empty:
        return None,"Publisher unavailable",GRAPH+code
    if len(rows)!=1:
        raise ValueError("Ambiguous activity file")
    row=rows.iloc[0]
    body=(raw/row.path).read_bytes()
    if row.kind=="index":
        text=body.decode("utf8")
        meta=dict(re.findall(r"(?m)^\| ([a-zA-Z ]+) \| ([^|\n]*) \|",text))
        units={"UNRATE":"Percent","M1202AUSM510NNBR":"Percent of Norm"}
        if (meta["Series ID"]!=code or meta["Frequency"]!="Monthly" or meta["Title"]!=TITLES[code]
                or (meta["Units"]!=units[code] if code in units
                    else not re.fullmatch(r"Index \d{4}=100",meta["Units"]))):
            raise ValueError("Incorrect frequency, identifier or unit for "+code)
        pairs=re.findall(r"(?m)^\| (\d{4}-\d\d-\d\d) \| ([-0-9.]+) \|",text)
        series=pd.Series([v if v!="." else np.nan for _,v in pairs],
                         index=pd.DatetimeIndex([d for d,_ in pairs]))
        expected=pd.date_range(*meta["Date Range"].split(" to "),freq="MS")
        if not series.index.equals(expected):
            raise ValueError("Incomplete FRED table for "+code)
        info="Indexed FRED table. Source units "+meta["Units"]+". Latest update "+meta["Last Updated"]+"."
    else:
        df=pd.read_csv(BytesIO(body),na_values=[".","NA"])
        if code not in df or df.columns[0].lower() not in ("observation_date","date"):
            raise ValueError("Invalid FRED CSV for "+code)
        series=df[code].copy()
        series.index=pd.to_datetime(df.iloc[:,0],format="%Y-%m-%d")
        info="FRED CSV."
    if not series.index.is_month_start.all() or not series.index.is_unique or not series.index.is_monotonic_increasing:
        raise ValueError("Invalid month labels for "+code)
    series=pd.to_numeric(series,errors="raise").dropna().astype(float)
    if series.empty or not np.isfinite(series).all() or series.le(0).any():
        raise ValueError("Invalid activity data for "+code)
    series.index=series.index.to_period("M").to_timestamp("M")
    if code=="UNRATE":
        series=(series*100).round(8)
    return series,info,row.url


def build(raw: Path,target: Path,cutoff: pd.Timestamp,fetch: bool):
    """Keep publisher reference months. No backdating of release timestamps."""
    raw,target=Path(raw),Path(target)
    cutoff=pd.Timestamp(cutoff).tz_convert("UTC")
    last=cutoff.tz_convert("America/New_York").tz_localize(None).normalize()
    dest=target/"monthly"
    dest.mkdir(parents=True,exist_ok=True)
    ledger=_archive(raw,cutoff,fetch)
    rows=[]
    for code,asset in KEYS.items():
        series,info,url=_source(raw,ledger,code)
        path=dest/(asset+".csv")
        if series is not None:
            series=series.loc[:last]
        if series is None or series.empty:
            if path.is_file():
                path.unlink()
            first=end=""
            n=0
        else:
            missing=pd.date_range(series.index.min(),series.index.max(),freq=pd.offsets.MonthEnd()).difference(series.index)
            if len(missing):
                info+=" Missing reference months "+", ".join(missing.strftime("%Y-%m"))+"."
            series.rename("close").rename_axis("date").to_csv(path,float_format="%.13g")
            first,end,n=series.index.min().date(),series.index.max().date(),len(series)
        detail=(DETAIL[code]+" "+info+" Latest available retrospective values, subject to revisions. "
                "Dates identify reference month ends. No release-time or first-print claim. No gap filling.")
        rows.append(dict(asset=asset,frequency="monthly",unit="bp" if code=="UNRATE" else "%",
                         name=TITLES[code],source=url,detail=detail,first=first,last=end,n=n))
    result=pd.DataFrame(rows)
    result.to_csv(target/"coverage_activity.csv",index=False)
    ledger.to_csv(target/"sources_activity.csv",index=False)
    return result


def verify(raw,target,cutoff):
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    with TemporaryDirectory(dir=raw.parent) as folder:
        out=Path(folder)
        with patch("socket.socket.connect",side_effect=AssertionError("Network during replay")):
            result=build(raw,out,cutoff,False)
        for path in out.rglob("*.csv"):
            assert path.read_bytes()==(target/path.relative_to(out)).read_bytes()
        for row in result.itertuples():
            if not row.n:
                continue
            df=pd.read_csv(out/"monthly"/(row.asset+".csv"),parse_dates=["date"])
            assert len(df)==row.n and df.date.is_unique and df.date.is_monotonic_increasing
            assert df.date.dt.is_month_end.all() and np.isfinite(df.close).all()
            assert df.date.iloc[0].date()==row.first and df.date.iloc[-1].date()==row.last
        print("Monthly activity files agree on offline replay")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("target",type=Path)
    p.add_argument("cutoff",type=pd.Timestamp)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    print(build(a.raw,a.target,a.cutoff,a.fetch)[["asset","unit","first","last","n"]].to_string(index=False))
    if a.verify:
        verify(a.raw,a.target,a.cutoff)
