"""Dated FX and index observations. No dropping an unpriced expected session."""
from __future__ import annotations
from functools import lru_cache
from hashlib import sha256
from zipfile import ZipFile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import csv
import json
import io
from datetime import datetime, UTC

import requests
import pandas as pd
import numpy as np

from common import D, AUDIT, END, NY

CACHE = D / ".cache/market"
CACHE.mkdir(exist_ok=True, parents=True)
CCYS = "PHP IDR INR KRW TWD MYR THB VND BRL MXN TRY SGD CNH ARS COP CLP PEN PKR CNY".split()
BIS = "https://data.bis.org/static/bulk/"
YH = "https://query1.finance.yahoo.com/v8/finance/chart/"
STOP = int((END + pd.Timedelta(days=1)).tz_localize("UTC").timestamp())


def get(name, url):
    p = CACHE / name
    receipt = CACHE / (name + ".meta")
    if not p.exists():
        r = requests.get(url, timeout=95, allow_redirects=False,
                         headers={"User-Agent": "D15-public-research/1.0", "Accept": "*/*"})
        if r.status_code != 200:
            raise ValueError(f"{url} returned {r.status_code}")
        meta = dict(name=name, url=url, utc=datetime.now(UTC).isoformat(timespec="seconds"),
                    sha256=sha256(r.content).hexdigest())
        receipt.write_text(json.dumps(meta))
        p.write_bytes(r.content)
    meta = json.loads(receipt.read_text())
    if sha256(p.read_bytes()).hexdigest() != meta["sha256"] or meta["url"] != url:
        raise ValueError(f"Source mismatch for {name}")
    return p


def yahoo(symbol, interval="1d", year=None):
    if year is None:
        year = 1970 if interval == "1d" else 2025
    start = int(pd.Timestamp(str(year) + "-01-01", tz="UTC").timestamp())
    key = f"{symbol}_{interval}_{year}.json"
    url = YH + quote(symbol, safe=".-") + f"?interval={interval}&period1={start}&period2={STOP}"
    return get(key, url)


def bulk(key):
    name = "WS_" + key + "_csv_col.zip"
    return get(name, BIS + name)


def acquire():
    tasks = [(bulk, key) for key in ["XRU", "CBPOL"]]
    tasks += [(yahoo, code+"=X", interval) for code in CCYS for interval in ["1d", "1h"]]
    def job(args):
        try:
            p = args[0](*args[1:])
            print(p.name, p.stat().st_size, flush=True)
        except Exception as e:
            print(str(e), flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(job,tasks))

REGION = dict(PHP="PH", IDR="ID", INR="IN", KRW="KR", TWD="TW", MYR="MY",
              THB="TH", VND="VN", BRL="BR", MXN="MX", TRY="TR", SGD="SG",
              CLP="CL", COP="CO", ARS="AR", PEN="PE", CNY="CN", PKR="PK",
              USD="US", JPY="JP", EUR="XM", HKD="HK", GBP="GB", CAD="CA",
              AUD="AU", NZD="NZ", CHF="CH")


@lru_cache(None)
def bis(key="XRU"):
    """BIS daily reference series. Respect currency code, no euro predecessors."""
    file = bulk(key)
    cache = CACHE / (key + "_panel.parquet")
    if cache.exists():
        return pd.read_parquet(cache)
    out = {}
    with ZipFile(file) as z, z.open(z.namelist()[0]) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig"))
        columns = next(reader)
        order = [(i, s) for i,s in enumerate(columns) if len(s)==10 and s[4]=="-"
                 and "1970-01-01" <= s <= "2026-12-28"]
        for row in reader:
            if row[0] != "D":
                continue
            which = [k for k, v in REGION.items() if row[2] == v and (key != "XRU" or k == row[4])]
            if not which:
                continue
            code, = which
            assert code not in out
            out[code] = pd.Series({d:float(row[i]) for i,d in order if row[i] and row[i]!="NaN"})
    x = pd.DataFrame(out)
    x.index = pd.to_datetime(x.index)
    x=x.sort_index()
    x.to_parquet(cache)
    return x


def tape(symbol, interval="1d", year=None):
    q, = json.loads(yahoo(symbol, interval, year).read_bytes())["chart"]["result"]
    t = pd.to_datetime(q["timestamp"],unit="s",utc=True)
    close = pd.Series(q["indicators"]["quote"][0]["close"],index=t,name=symbol)
    if interval == "1d":
        local = t.tz_convert(q["meta"]["exchangeTimezoneName"])
        close.index = local.tz_localize(None).normalize()
        close=close.loc[:END]
        if close.index.has_duplicates:
            if close.groupby(level=0).nunique().max() > 1:
                raise ValueError(f"Conflicting session for {symbol}")
            close = close.groupby(level=0).last()
    return close


def hours(code):
    """Last completed hourly bar ending no later than 17 NY, same FX session only."""
    s = tape(code+"=X", "1h")
    t = s.index.tz_convert(NY)
    valid = (t.second == 0) & (t.minute == 0) & s.notna()
    s = s[valid]
    end = t[valid].tz_localize(None) + pd.Timedelta(hours=1)
    labels = (end + pd.Timedelta(hours=6,minutes=59)).normalize()
    # Keep an age for non-terminal quotes. Do not carry over the date boundary.
    frame = pd.DataFrame({"mark":s.values, "age_h":(labels + pd.Timedelta(hours=17)-end).total_seconds()/3600},
                         index=labels)
    frame = frame.loc[(frame.index.weekday<5)&(frame.index <= END)]
    return frame[frame.age_h <= 16].groupby(level=0).last()


@lru_cache(None)
def ecb():
    keys = "USD+IDR+MYR+KRW+INR+PHP+THB+SGD+JPY+CNY+BRL+MXN+TRY+AUD+GBP+CHF+HKD"
    url = ("https://data-api.ecb.europa.eu/service/data/EXR/D."+keys+".EUR.SP00.A"
           "?startPeriod=1999-01-01&endPeriod=2026-12-28&format=csvdata")
    q = pd.read_csv(get("ecb.csv",url), usecols=["CURRENCY", "TIME_PERIOD", "OBS_VALUE"],
                    parse_dates=["TIME_PERIOD"]).pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    assert q.index.is_unique and len(q)>6000
    q["EUR"] = 1.
    return q.div(q.USD,axis=0).sort_index().loc[:END]


@lru_cache(None)
def h10():
    import re
    from common import CACHE as path
    with ZipFile(path/"h10.zip") as z:
        xml = z.read("H10_data.xml").decode()
    out = {}
    codes = dict(INR="IN", KRW="KO", TWD="TA", BRL="BZ", MXN="MX", THB="TH", MYR="MA",
                 SGD="SI", CNY="CH", JPY="JA", HKD="HK")
    for code,suffix in codes.items():
        body = xml.split('SERIES_NAME="RXI_N.B.' + suffix + '"')[1].split("SERIES_NAME=")[0]
        values = re.findall(r'OBS_VALUE="([0-9.-]+)" TIME_PERIOD="([0-9-]+)"', body)
        out[code] = pd.Series({d:float(v) for v,d in values if float(v)>0})
    q = pd.DataFrame(out)
    q.index = pd.to_datetime(q.index)
    return q.sort_index().loc[:END]


@lru_cache(None)
def broker(code):
    """OANDA daily start plus one local day as in C12/C24."""
    from common import C24, blob
    source = pd.read_csv(io.BytesIO(blob(C24, "research/c24/market_receipts.csv")))
    out = []
    for url in source.url:
        if ("/OANDA_USD"+code+"_") not in url or "/D/" not in url:
            continue
        q = pd.read_parquet(get(url.rsplit("/",1)[-1],url))
        start = pd.to_datetime(q.time, unit="s", utc=True).dt.tz_convert(NY)
        ok = (start.dt.hour==17) & (start.dt.minute==0) & q.volume.gt(0) & q.high.gt(q.low)
        day = start.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
        out.append(pd.Series(q.close[ok].values,index=day[ok]))
    if not out:
        return pd.Series(dtype=float)
    x = pd.concat(out).sort_index()
    assert x.index.is_unique
    return x[x.index.weekday<5].loc["2005":END]


@lru_cache(None)
def grid():
    x = bis()
    major = ["GBP", "JPY", "CAD", "CHF", "AUD", "EUR", "SGD"]
    live = x[major].count(axis=1).ge(4)
    days = x.index[live & (x.index >= "1985") & (x.index.weekday < 5)]
    dates = days.union(pd.DatetimeIndex(["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28"]))
    return dates[~dates.strftime("%m%d").isin(["0101", "1225"])]


@lru_cache(None)
def quotes(code):
    """Reference-day grid including unpriced fixes. Each fill uses a separate dated print."""
    idx = grid()
    spot = pd.Series(np.nan, index=idx)
    src = pd.Series("unknown", index=idx)
    def add(y, key):
        z = y.reindex(idx)
        take = spot.isna() & z.notna() & z.gt(0)
        spot.loc[take] = z.loc[take]
        src.loc[take] = key
    for data, name in [(bis(), "BIS-XRU"), (ecb(), "ECB-cross"), (h10(), "Fed-H10")]:
        if code in data:
            add(data[code], name)
    if code == "CNH":
        add(broker(code), "OANDA-NY17")
    if code in CCYS:
        add(hours(code).mark, "Yahoo-H1")
    if code in ("VND", "TWD", "ARS", "CLP", "PEN", "COP", "PKR"):
        # FX D1 timestamps typically mark the new session, matching prior weekday H1.
        d1 = tape(code+"=X")
        assert d1.index.weekday.max() < 5
        d1.index = d1.index - pd.offsets.BDay()
        add(d1.loc[:"2024"], "Yahoo-D1-minus-1BD")
    if code == "VND":
        # Quarantine suspect single-session unit breaks. No synthetic interpolation.
        before = spot.shift()
        suspect = ((spot / before - 1).abs() > .075) & ((spot.shift(-1) / before - 1).abs() < .025)
        spot.loc[suspect] = np.nan
        src.loc[suspect] = "unknown-VND-transient"
    return pd.DataFrame({"mark":spot, "source":src})


def fx(code):
    """LC/USD, reference days at midnight naive. Preserve unknowns even in rolling returns."""
    return quotes(code).mark.copy().rename(code)


def fixings(code):
    """T07. In the pre-euro period limit the grid to joint H.10 / BIS publication dates."""
    y = fx(code)
    joint = h10().count(axis=1).reindex(y.index,fill_value=0).ge(4)
    return y.loc[(y.index >= "1999-01-01") | joint]


def receipt_table():
    """One receipt per response, independent of the requesting topic."""
    ledger = []
    for p in sorted(CACHE.glob("*.meta")):
        r = json.loads(p.read_bytes())
        if not (p.name.startswith("DUY") or p.name[0].isdigit() or p.name=="gold_stooq.csv.meta"):
            ledger.append(r)
    pd.DataFrame(ledger).to_csv(D/"market_sources.csv", index=False)


def audit():
    audit, summary, diag = [], [], []
    for code in CCYS:
        q = quotes(code)
        h = hours(code)
        x = fx(code)
        policy = bis("CBPOL").get(code, pd.Series(dtype=float))
        start = x.first_valid_index()
        missing = x.loc[start:].isna()
        summary.append(dict(code=code,first=start,last=x.last_valid_index(),
                            unknown_since_first=int(missing.sum()),
                            counts=" / ".join(f"{k} {v}" for k,v in q.loc[start:].source.value_counts().items()),
                            policy_last=policy.last_valid_index()))
        for d in AUDIT:
            used = d in q.index
            source = q.at[d,"source"] if used else "closed"
            report = dict(code=code, date=d.date(), mark=x.get(d), source=source,
                          age_h=h.at[d,"age_h"] if source=="Yahoo-H1" else None,
                          BIS=bis().get(code,{}).get(d), ECB=ecb().get(code,{}).get(d),
                          H10=h10().get(code,{}).get(d), H1=h.mark.get(d) if used else None,
                          H1_hours_before_17NY=h.age_h.get(d) if used else None,
                          BIS_policy=policy.get(d),
                          policy_status=("no series" if not len(policy) else
                                         "weekend" if d.weekday()>=5 else
                                         "unknown" if pd.isna(policy.get(d)) else "quoted"))
            audit.append(report)
        if code in ("VND", "TWD", "ARS", "CLP", "PEN", "COP", "PKR"):
            daily = tape(code+"=X")
            shifted = daily.copy()
            shifted.index -= pd.offsets.BDay()
            z = pd.concat([daily.rename("stamp"),shifted.rename("prior_weekday"),
                           h.mark.rename("H1")],axis=1).reindex(q.index).dropna()
            diag.append(dict(code=code,n=len(z),first=z.index.min(),last=z.index.max(),
                             stamp_abs_bp=(1e4*(z.stamp/z.H1-1)).abs().median(),
                             prior_weekday_abs_bp=(1e4*(z.prior_weekday/z.H1-1)).abs().median()))
    pd.DataFrame(audit).to_csv(D/"market_audit.csv", index=False, float_format="%.7f")
    pd.DataFrame(summary).to_csv(D/"market_coverage.csv", index=False)
    pd.DataFrame(diag).to_csv(D/"market_fx_dates.csv", index=False, float_format="%.3f")
    receipt_table()


def boe_gold():
    url = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
           "csv.x=yes&Datefrom=01/Jan/1975&Dateto=28/Dec/2026&SeriesCodes=XUDLGPD&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    x = pd.read_csv(get("goldBoe.csv",url))
    s = x.XUDLGPD.set_axis(pd.to_datetime(x.DATE,format="%d %b %Y"))
    assert s.index.is_unique and s.index.is_monotonic_increasing and s.gt(0).all()
    return s.loc[:END]


def eia_brent():
    url = "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls"
    x = pd.read_excel(get("RBRTEd.xls",url),sheet_name="Data 1",skiprows=2)
    assert "Europe Brent Spot Price" in x.columns[1] and x.Date.is_unique
    return x.set_index("Date").iloc[:,0].sort_index().loc[:END]


if __name__=="__main__":
    acquire()
    audit()
