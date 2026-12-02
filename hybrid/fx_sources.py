"""Fed H.10, ECB reference-rate crosses and the Dukascopy USD/CNH NY cut."""
from __future__ import annotations
import csv, io, re, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
from pathlib import Path
from urllib.parse import urlencode
from .cache import refresh_one,read_prices
from .cnh import fetch_cnh, CHART as DUKA_URL
from .transport import get_bytes

H10=dict(EURUSD="DEXUSEU",GBPUSD="DEXUSUK",AUDUSD="DEXUSAL",NZDUSD="DEXUSNZ",
         USDJPY="DEXJPUS",USDCAD="DEXCAUS",USDCHF="DEXSZUS",USDSEK="DEXSDUS",
         USDNOK="DEXNOUS",USDMXN="DEXMXUS",USDBRL="DEXBZUS",USDZAR="DEXSFUS",
         USDSGD="DEXSIUS",USDTHB="DEXTHUS",USDINR="DEXINUS",USDKRW="DEXKOUS",
         USDTWD="DEXTAUS",USDCNY="DEXCHUS")
COUNTRIES=dict(zip(H10,("EMU MEMBERS","UNITED KINGDOM","AUSTRALIA","NEW ZEALAND","JAPAN","CANADA",
                       "SWITZERLAND","SWEDEN","NORWAY","MEXICO","BRAZIL","SOUTH AFRICA",
                       "SINGAPORE","THAILAND","INDIA","SOUTH KOREA","TAIWAN","CHINA, P.R.")))
CODES=dict(zip(H10,"eu uk al nz ja ca sz sd no mx bz sf si th in ko ta ch".split()))
FRED="https://fred.stlouisfed.org/graph/fredgraph.csv?"
BOARD="https://www.federalreserve.gov/releases/h10/current/"
HIST="https://www.federalreserve.gov/releases/h10/hist/dat00_{}.htm"
ECB="https://data-api.ecb.europa.eu/service/data/EXR/D.USD+TRY+HUF+IDR+PHP.EUR.SP00.A"
ECBCODES=("TRY","HUF","IDR","PHP")
CATALOG=Path(__file__).with_name("original_catalog.csv")


def meta(sym,provider,ticker,url,fix):
    return dict(symbol=sym,name=sym[:3]+"/"+sym[3:],asset_class="fx",unit="%",provider=provider,
                ticker=ticker,url=url,fixing=fix,expected_lag_days=9 if "H.10" in provider else 5)


def board_week():
    page = get_bytes(BOARD).decode()
    stamp = re.search(r"Release Date:\s*([A-Za-z]+ \d+, \d{4})", page)
    release = datetime.strptime(stamp[1], "%B %d, %Y").date()
    header = re.search(r'COUNTRY</th>(.*?)</thead>', page, re.S)[1]
    months = dict(Jan=1, Feb=2, Mar=3, Apr=4, May=5, Jun=6,
                  Jul=7, Aug=8, Sep=9, Oct=10, Nov=11, Dec=12)
    days = []
    for month, day in re.findall(r'>\s*([A-Za-z]+)\.?\s+(\d+)\s*</th>', header):
        month_number = months[month[:3].title()]
        days.append(date(release.year - (month_number > release.month), month_number, int(day)))
    if len(days) != 5:
        raise ValueError("H.10 weekly header does not have five dates")
    rates = {}
    for country, cells in re.findall(r'<th id="r1" headers="a1">([^<]*)</th>(.*?)</tr>', page, re.S):
        values = re.findall(r'<td[^>]*>\s*([^<]*?)\s*</td>', cells)[1:]
        if len(values) == len(days):
            rates[country.strip().lstrip("*").strip()] = {
                d.isoformat(): float(value) for d, value in zip(days, values) if value not in ("ND", "")
            }
    return rates

def ecb_all(start,end):
    url=ECB+"?"+urlencode(dict(startPeriod=start,endPeriod=end,format="csvdata"))
    records={c:{} for c in ("USD",*ECBCODES)}
    for r in csv.DictReader(io.StringIO(get_bytes(url).decode("utf-8-sig"))):
        if r["OBS_VALUE"]:records[r["CURRENCY"]][r["TIME_PERIOD"]]=float(r["OBS_VALUE"])
    return {c:{d:v/records["USD"][d] for d,v in records[c].items() if d in records["USD"]} for c in ECBCODES}


def fred_one(ticker,start,end):
    # FRED's multi-series graph can silently return full history and truncate at twelve columns.
    url=FRED+urlencode(dict(id=ticker,cosd=str(start),coed=str(end)))
    out={}
    for row in csv.DictReader(io.StringIO(get_bytes(url,timeout=60).decode("utf-8-sig"))):
        day=row.get("observation_date") or row["DATE"]
        if str(start)<=day<=str(end) and row[ticker] not in ("","."):
            out[day]=float(row[ticker])
    return out


def archive(symbol,start,end):
    url=HIST.format(CODES[symbol])
    values=re.findall(r'<th id="r1" headers="a1">\s*(\d{1,2}-[A-Z]{3}-\d{2})\s*</th>\s*'
                      r'<td[^>]*>\s*([\d.]+)\s*</td>',get_bytes(url).decode())
    return {d:v for stamp,val in values for d,v in
            [(datetime.strptime(stamp,"%d-%b-%y").date().isoformat(),float(val))] if str(start)<=d<=str(end)}


def cross(symbol,values):
    def dollar(ccy):
        key=ccy+"USD" if ccy+"USD" in values else "USD"+ccy
        return key, key.startswith("USD")
    left,rev_l=dollar(symbol[:3]);right,rev_r=dollar(symbol[3:])
    prices={d:(1/values[left][d] if rev_l else values[left][d])/
             (1/values[right][d] if rev_r else values[right][d])
             for d in values[left].keys()&values[right].keys() if values[left][d]>0 and values[right][d]>0}
    return prices,left,right


def fetch_fx(raw_dir,as_of):
    memo={};locks={};guard=threading.Lock()
    def once(key,loader):
        with guard: lock=locks.setdefault(key,threading.Lock())
        with lock:
            if key not in memo:
                try:memo[key]=loader()
                except Exception as e:memo[key]=e
            val=memo[key]
        if isinstance(val,Exception):raise val
        return val
    def base(sym):
        if sym=="USDCNH":
            info=meta(sym,"Dukascopy","USDCNH BID hourly",DUKA_URL,"17:00 America/New_York, last tradeable bid in preceding hour")
            return refresh_one(raw_dir,sym,as_of,lambda a,b:fetch_cnh(raw_dir,a,b),info)
        if sym[3:] in ECBCODES:
            return refresh_one(raw_dir,sym,as_of,lambda a,b:once(("ecb",a,b),lambda:ecb_all(a,b))[sym[3:]],
                    meta(sym,"ECB reference rates",sym[3:]+"/USD",ECB,"ECB common EUR reference; concertation ~14:10 Frankfurt"))
        ticker=H10[sym];url=FRED+"id="+ticker
        info=meta(sym,"Federal Reserve H.10",ticker,url,"12:00 America/New_York")
        def fetch(start,end):
            try:
                prices=fred_one(ticker,start,end)
                if not prices:raise ValueError("no FRED H.10 rows")
                try: prices.update(once("board_week",board_week).get(COUNTRIES[sym],{}))
                except Exception:pass
                return prices,dict(provider="Federal Reserve H.10 (FRED / Board weekly release)",url=url+" | "+BOARD)
            except Exception as cause:
                if (end-start).days<60:
                    obs=once("board_week",board_week).get(COUNTRIES[sym],{})
                    source=BOARD
                else:
                    obs=archive(sym,start,end);source=HIST.format(CODES[sym])
                return obs,dict(provider="Federal Reserve Board H.10",url=source,backup_reason=str(cause)[:180])
        return refresh_one(raw_dir,sym,as_of,fetch,info)
    syms=["USDCNH",*H10,*("USD"+cc for cc in ECBCODES)]
    with ThreadPoolExecutor(8) as pool: rows=list(pool.map(base,syms))
    return [*rows,*build_crosses(raw_dir,as_of,rows)]


def build_crosses(raw_dir,as_of,base_rows):
    rows=[]
    bases={r["symbol"]:r for r in base_rows}
    prices={k:read_prices(raw_dir,k) for k in bases}
    with CATALOG.open() as f:
        crosses=[r["id"] for r in csv.DictReader(f) if r["asset_class"]=="fx" and r["compute_method"]]
    for sym in crosses:
        try: vals,left,right=cross(sym,prices)
        except KeyError: continue
        a,b=bases[left],bases[right]
        fixing=a["fixing"] if a["fixing"]==b["fixing"] else "Mixed observation cuts: "+a["fixing"]+" and "+b["fixing"]
        info=meta(sym,"Calculated cross","USD per "+sym[:3]+" / USD per "+sym[3:],a.get("url","")+" | "+b.get("url",""),fixing)
        info.update(legs=[left,right],upstream_stale=a["stale"] or b["stale"],
                    upstream_error=" | ".join(filter(None,(a["error"],b["error"]))),expected_lag_days=max(a["expected_lag_days"],b["expected_lag_days"]))
        rows.append(refresh_one(raw_dir,sym,as_of,lambda s,e:vals,info,complete_snapshot=True))
    return rows
