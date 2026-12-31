"""Calendar-year loser/winner baskets. Public snapshots, no future constituents."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import quote
from urllib.error import HTTPError
from urllib.request import Request, build_opener
import json
import re
import threading

import numpy as np
import pandas as pd

from common import AUDIT, D, END, NY, YAHOO, Direct, daily, fetch

REF = "6dbde3d1160add8a45ce407d226929854229f8c9"
BASE = f"https://raw.githubusercontent.com/fja05680/sp500/{REF}/"
TICKERS = "S&P 500 Historical Components.csv"
STORE = D / ".cache/t08_src/equities"
STORE.mkdir(parents=True, exist_ok=True)
C = D / "cases"
HALT = threading.Event()


def members():
    roster = fetch("t08_sp500_" + TICKERS, BASE + quote(TICKERS))
    fetch("t08_sp500_README.md", BASE + "README.md")
    snaps = pd.read_csv(roster, parse_dates=["date"]).set_index("date").tickers.sort_index()
    assert snaps.index.is_monotonic_increasing and snaps.index.is_unique
    out = {}
    for year in range(1996, 2027):
        known = snaps.loc[:min(END, pd.Timestamp(year,12,31))]
        out[year] = (known.index[-1], sorted(set(known.iloc[-1].split(","))))
        assert 499 <= len(out[year][1]) <= 510
    return out


def load_one(pair):
    symbol, years = pair
    key = symbol.replace(".", "-")
    assert re.fullmatch("[A-Za-z0-9-]+", key), key
    path = STORE/(key+".json")
    meta = STORE/(key+".meta")
    begin = int(pd.Timestamp(min(years)-1,12,1,tz="UTC").timestamp())
    stop = int(pd.Timestamp(min(END + pd.Timedelta(days=1), pd.Timestamp(max(years)+1,2,1)),tz="UTC").timestamp())
    url = YAHOO+quote(key,safe="")+f"?interval=1d&period1={begin}&period2={stop}"
    if meta.exists():
        r = json.loads(meta.read_text())
        assert r["url"] == url
        return r
    r = {"ticker":symbol,"vendor":key,"url":url,"fetched_utc":datetime.now(UTC).isoformat(timespec="seconds")}
    if HALT.is_set():
        return {**r,"status":"unavailable after source stop","fetched_utc":""}
    try:
        with build_opener(Direct).open(Request(url, headers={"User-Agent":"D17-public-research/1.0"}), timeout=20) as h:
            data = h.read()
        y, = json.loads(data)["chart"]["result"]
        assert y["meta"]["symbol"] == key
        assert y["meta"]["dataGranularity"] == "1d"
        if y["meta"]["instrumentType"] != 'EQUITY':
            r["status"] = "wrong instrument"
        elif y["meta"]["exchangeTimezoneName"] != NY:
            r["status"] = "wrong market"
        else:
            r["status"] = "observed"
            path.write_bytes(data)
        r["sha256"] = sha256(data).hexdigest()
    except HTTPError as e:
        r["status"] = "HTTP "+str(e.code)
        if e.code in (403,429,401):
            HALT.set()
    except Exception as e:
        r["status"] = type(e).__name__
    meta.write_text(json.dumps(r))
    return r


def get_all():
    roster = members()
    ids = {}
    for yr in reversed(list(roster)):
        for k in roster[yr][1]:
            ids.setdefault(k,[]).append(yr)
    assert len(ids)==len({v.replace(".","-") for v in ids})
    print("requested symbols",len(ids),flush=True)
    results = []
    with ThreadPoolExecutor(3) as pool:
        for row in pool.map(load_one,ids.items()):
            results.append(row)
            if len(results) in (10,50,100) or len(results)%200==0:
                print(len(results),pd.DataFrame(results).status.value_counts().to_dict(),flush=True)
    df = pd.DataFrame(results)
    print(df.status.value_counts())
    return df

# Historical ticker in the roster tracked a different company, or the
# chain of predecessor securities is ambiguous. No synthetic joins.
UNRELATED = {
    "AIT":"Ameritech","AN":"Amoco","BBT":"BB&T Corporation","C":"Chrysler",
    "CCI":"Citigroup","CCU":"Clear Channel Communications","CNC":"Conseco",
    "CPWR":"Compuware","EP":"El Paso Corporation","FCN":"First Chicago NBD",
    "GAP":"Great Atlantic & Pacific Tea","GIC":"General Instrument",
    "ITT":"ITT Corporation","KG":"King Pharmaceuticals","MCIC":"MCI Communications",
    "MD":"McDonnell Douglas","NSP":"Northern States Power","SNT":"Sonat",
    "T":"AT&T Corp.","TRV":"Travelers Group","WM":"Washington Mutual",
    "MNST":"Monster Worldwide","FLR":"Fluor (old)","MS":"Morgan Stanley Group",
}


def baskets(sp):
    """As-of lists and fixed equal initial dollars. Keep all Jan gaps explicit."""
    docs = get_all()
    dates = sp.loc['1995-12':].index
    parts = {}
    for r in docs.itertuples():
        if r.status != "observed":
            continue
        data = (STORE / (r.vendor+".json")).read_bytes()
        assert sha256(data).hexdigest()==r.sha256
        y, = json.loads(data)["chart"]["result"]
        if not y.get("timestamp"):
            docs.loc[docs.ticker==r.ticker,"status"]="empty feed"
            continue
        i = pd.to_datetime(y["timestamp"],unit="s",utc=True).tz_convert(NY).tz_localize(None).normalize()
        assert i.is_unique and i.is_monotonic_increasing
        s = pd.Series(y["indicators"]["adjclose"][0]["adjclose"],index=i).loc[:END]
        parts[r.ticker] = s.where(s > 0).reindex(dates)
        docs.loc[docs.ticker==r.ticker,"vendor_name"]=y["meta"].get("longName",y["meta"].get("shortName"))
    px = pd.DataFrame(parts)
    roster = members()
    iv = pd.read_csv(fetch("t08_sp500_intervals.csv",BASE+quote("S&P 500 Ticker Intervals.csv")),
                     parse_dates=["start_date","end_date"],keep_default_na=False)
    for field in ("start_date","end_date"):
        iv[field]=pd.to_datetime(iv[field])
    audit = docs.set_index("ticker")
    audit["obs_first"]=px.apply(pd.Series.first_valid_index)
    audit["obs_last"]=px.apply(pd.Series.last_valid_index)
    audit["dec2026_member"]=audit.index.isin(roster[2026][1])
    for d in AUDIT:
        field = d.date().isoformat()
        if d not in dates:
            audit[field]="closed"
        else:
            row = px.loc[d].round(6).reindex(audit.index)
            audit[field]=row.astype(object).where(row.notna(),np.where(audit.dec2026_member,"unknown","out of scope"))
    audit.to_csv(C/"t08_stock_sources.csv")
    output, annual = {}, []
    for yr,(effective,symbols) in roster.items():
        if yr == 2026:  # No partial-year sort
            continue
        start = sp.loc[str(yr-1)].index[-1]
        last = sp.loc[str(yr)].index[-1]
        nov = sp.loc[f"{yr}-11"].index[-1]
        names = iv.loc[(iv.start_date<=last)&(iv.end_date.isna()|(iv.end_date>last))].set_index("ticker").company
        assert sorted(names.index)==symbols
        mismatch=[s for s in symbols if names[s]==UNRELATED.get(s)]
        hist = px.reindex(columns=symbols).loc[start:last]
        ok = hist.notna().all() & ~hist.columns.isin(mismatch)
        ret = (hist.iloc[-1, :]/hist.iloc[0, :]-1)*100
        rank = ret.loc[ok].sort_values(kind='stable')
        k = len(rank)//5
        assert k>=2
        rec = dict(year=yr,roster_date=effective,sort_from=start,sort_to=last,members=len(symbols),
                   eligible=len(rank),coverage=len(rank)/len(symbols),per_leg=k,
                   identity_exclusions=" ".join(mismatch),
                   unavailable=" ".join(s for s in symbols if s not in mismatch and not ok[s]))
        indexes = []
        for label,selected in (("low",rank.iloc[:k]),("high",rank.iloc[-k:])):
            rec[label+"_tickers_ascending"]=" ".join(selected.index)
            rec[label+"_annual_pct_ascending"]=" ".join(f"{v:.5f}" for v in selected)
            rec[label+"_mean_year_pct"]=selected.mean()
            data = px.loc[nov:pd.Timestamp(yr+1,1,31),selected.index]
            # Historical attribution only for Dec. Jan starts from equal notional.
            index = (data.loc[last:]/data.loc[last]).mean(axis=1,skipna=False)
            before = (data.loc[nov:last]/data.loc[nov]).mean(axis=1,skipna=False)
            index = pd.concat([(before/before.iloc[-1]).iloc[:-1],index])
            indexes.append(index)
        output[yr]=indexes
        annual.append(rec)
    pd.DataFrame(annual).to_csv(C/"t08_baskets.csv",index=False,float_format="%.8f")
    return output


if __name__ == "__main__":
    baskets(daily("^GSPC").close)
