"""Fed H.10, ECB reference-rate crosses and the Dukascopy USD/CNH NY cut."""
from __future__ import annotations
import csv, io, re, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
from pathlib import Path
from urllib.parse import urlencode
from .cache import refresh_one,read_prices,read_meta,save_meta,store_series
from . import fx_bridge
from .cnh import fetch_cnh, CHART as DUKA_URL
from .transport import get_bytes

H10=dict(EURUSD="DEXUSEU",GBPUSD="DEXUSUK",AUDUSD="DEXUSAL",NZDUSD="DEXUSNZ",
         USDJPY="DEXJPUS",USDCAD="DEXCAUS",USDCHF="DEXSZUS",USDSEK="DEXSDUS",
         USDNOK="DEXNOUS",USDMXN="DEXMXUS",USDBRL="DEXBZUS",USDZAR="DEXSFUS",
         USDSGD="DEXSIUS",USDTHB="DEXTHUS",USDINR="DEXINUS",USDKRW="DEXKOUS",
         USDTWD="DEXTAUS",USDCNY="DEXCHUS")
H10_EXTRA = {"USDMYR":"DEXMAUS", "USDHKD":"DEXHKUS", "USDDKK":"DEXDNUS"}
COUNTRIES=dict(zip(H10,("EMU MEMBERS","UNITED KINGDOM","AUSTRALIA","NEW ZEALAND","JAPAN","CANADA",
                       "SWITZERLAND","SWEDEN","NORWAY","MEXICO","BRAZIL","SOUTH AFRICA",
                       "SINGAPORE","THAILAND","INDIA","SOUTH KOREA","TAIWAN","CHINA, P.R.")))
CODES=dict(zip(H10,"eu uk al nz ja ca sz sd no mx bz sf si th in ko ta ch".split()))
COUNTRIES.update(USDMYR="MALAYSIA", USDHKD="HONG KONG", USDDKK="DENMARK")
CODES.update(USDMYR="ma", USDHKD="hk", USDDKK="dn")
FRED="https://fred.stlouisfed.org/graph/fredgraph.csv?"
BOARD="https://www.federalreserve.gov/releases/h10/current/"
HIST="https://www.federalreserve.gov/releases/h10/hist/dat00_{}.htm"
ECB="https://data-api.ecb.europa.eu/service/data/EXR/D.USD+TRY+HUF+IDR+PHP.EUR.SP00.A"
ECBCODES=("TRY","HUF","IDR","PHP")
CATALOG=Path(__file__).with_name("original_catalog.csv")


def meta(sym,provider,ticker,url,fix):
    return dict(symbol=sym,name=sym[:3]+"/"+sym[3:],asset_class="fx",unit="%",provider=provider,
                ticker=ticker,url=url,fixing=fix,expected_lag_days=9 if "H.10" in provider else 5)


def board_release(page=None):
    if page is None:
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
    return rates, max(days).isoformat()

def board_week():
    return board_release()[0]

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


def refresh_h10(raw_dir, symbol, as_of, fetch, info):
    """Keep canonical H.10 values independent from the provisional tail."""
    raw_dir = Path(raw_dir)
    end = date.fromisoformat(str(as_of))
    official_dir = raw_dir / "h10_official"
    previous = read_meta(raw_dir, symbol)
    earlier = read_prices(raw_dir, symbol)
    marked = set(previous.get("bridge_dates", ()))
    if earlier and not read_meta(official_dir, symbol):
        history = {d:p for d,p in earlier.items() if d not in marked}
        if history:
            store_series(official_dir, symbol, history)
            save_meta(official_dir, symbol, {"symbol":symbol})
    report = refresh_one(official_dir, symbol, end, fetch, info)
    official = {d:p for d,p in read_prices(official_dir, symbol).items() if d <= end.isoformat()}
    def snapshot(start, stop):
        if not official:
            raise ValueError("No official H.10 history available")
        cutoff = min(end.isoformat(), max(max(official), report.get("official_through") or ""))
        cached = {d:earlier[d] for d in marked if d in earlier and cutoff < d <= end.isoformat()}
        # Migrate previously explicit single-vendor provenance from an encrypted vault.
        if "bridge_yahoo_dates" in previous:
            old_yahoo = previous["bridge_yahoo_dates"]
        elif (previous.get("bridge_provider") or "").startswith("Yahoo"):
            old_yahoo = list(cached)
        elif previous.get("bridge_provider") == fx_bridge.PROVIDER:
            old_yahoo = []
        else:
            cached, old_yahoo = {}, []
        provisional, yahoo_days, bridge_error = fx_bridge.tail(symbol, official, cutoff, end, cached, old_yahoo)
        note = {k:report[k] for k in ("provider", "url", "incomplete_history", "backfill_gap") if k in report}
        note.update(bridge_dates=sorted(provisional), bridge_yahoo_dates=sorted(yahoo_days),
                    official_through=cutoff, bridge_error=bridge_error, expected_lag_days=3)
        latest = fx_bridge.expected_session(end)
        if cutoff < latest and latest not in provisional:
            note["bridge_status"] = "source_error" if bridge_error else "no_quote"
        return {**official, **provisional}, note
    return refresh_one(raw_dir, symbol, end, snapshot, {**info, "expected_lag_days":3},
                       complete_snapshot=True, replace_snapshot=True)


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
        ticker=(H10 | H10_EXTRA)[sym];url=FRED+"id="+ticker
        info=meta(sym,"Federal Reserve H.10",ticker,url,"12:00 America/New_York")
        def fetch(start,end):
            try:
                prices=fred_one(ticker,start,end)
                if not prices:raise ValueError("no FRED H.10 rows")
                through = max(prices)
                try:
                    weekly, covered = once("board_release", board_release)
                    prices.update(weekly.get(COUNTRIES[sym], {}))
                    through = max(through, covered)
                except Exception:pass
                return prices,dict(provider="Federal Reserve H.10 (FRED / Board weekly release)",url=url+" | "+BOARD,official_through=through)
            except Exception as cause:
                if (end-start).days<60:
                    weekly,through=once("board_release",board_release)
                    obs=weekly.get(COUNTRIES[sym],{})
                    source=BOARD
                else:
                    obs=archive(sym,start,end);source=HIST.format(CODES[sym]);through=max(obs,default="")
                return obs,dict(provider="Federal Reserve Board H.10",url=source,official_through=through,backup_reason=str(cause)[:180])
        return refresh_h10(raw_dir,sym,as_of,fetch,info)
    syms=["USDCNH",*H10,*H10_EXTRA,*("USD"+cc for cc in ECBCODES)]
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
        info["bridge_dates"] = sorted((set(a.get("bridge_dates", ())) | set(b.get("bridge_dates", ()))) & vals.keys())
        info["bridge_yahoo_dates"] = sorted((set(a.get("bridge_yahoo_dates", ())) | set(b.get("bridge_yahoo_dates", ()))) & vals.keys())
        status = fx_bridge.cross_status(a,b)
        if status:
            info["bridge_status"] = status
        rows.append(refresh_one(raw_dir,sym,as_of,lambda s,e:vals,info,complete_snapshot=True,replace_snapshot=True))
    return rows
