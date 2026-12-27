"""Hybrid FX production inputs and the reproducible legacy H.10 study."""
from __future__ import annotations
import csv, io, json, os, re
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
from pathlib import Path
from urllib.parse import urlencode
from .cache import atomic_text,refresh_one,read_prices,read_meta,save_meta,store_series
from . import fx_bridge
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


FX_HISTORY = "ny17-v1"


def official_history(cache_dir, as_of):
    """Refresh genuine Fed observations in a store separate from legacy bridge quotes."""
    official_dir = Path(cache_dir) / "h10_official"
    tickers = H10 | H10_EXTRA
    try:
        week, through = board_release()
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, AttributeError, IndexError):
        week, through = {}, ""
    first_release_day = (date.fromisoformat(through) - timedelta(days=4)).isoformat() if through else ""

    def base(symbol):
        ticker = tickers[symbol]
        url = FRED + "id=" + ticker
        info = meta(symbol, "Federal Reserve H.10", ticker, url, "12:00 America/New_York")
        weekly = week.get(COUNTRIES[symbol])

        def fetch(start, end):
            try:
                prices = fred_one(ticker, start, end)
                if not prices:
                    raise ValueError("No H.10 observations in release window")
            except (OSError, ValueError, KeyError, RuntimeError):
                if (end - start).days >= 60 or not weekly:
                    prices = archive(symbol, start, end)
                else:
                    prices = {}
            prices.update(weekly or {})
            return prices, {"official_through": through or max(prices, default="")}

        refresh_one(official_dir, symbol, as_of, fetch, info)
        prices = read_prices(official_dir, symbol)
        if weekly is not None:
            # ND in the latest official weekly table retracts an earlier
            # observation, even if the FRED mirror still reports the old rate.
            withdrawn = [day for day in prices if first_release_day <= day <= through and day not in weekly]
            if withdrawn:
                for day in withdrawn:
                    del prices[day]
                store_series(official_dir, symbol, prices)
        return symbol, prices

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(pool.map(base, tickers))


class FXHistoryError(RuntimeError):
    """A partially merged or unverified private FX panel cannot be published."""


def fetch_fx(raw_dir, as_of):
    try:
        return _build_fx(raw_dir, as_of)
    except Exception as exc:
        raise FXHistoryError("FX history could not be assembled and verified") from exc


def _build_fx(raw_dir, as_of):
    """Build one complete daily clock for Hybrid and Vol before either engine runs."""
    from . import ny_fx
    from scripts.freshness import last_fx_session
    from vol.sources import fx_universe

    root = Path(raw_dir)
    technicals_root = Path(os.environ.get("NY17_TECHNICALS_ROOT") or root / "ny17-technicals")
    symbols = sorted(fx_universe())
    official = official_history(root, as_of)
    panels = ny_fx.build(root, technicals_root, symbols, as_of, official)
    if set(panels) != set(symbols):
        raise ValueError("Incomplete NY-close FX panel inventory")
    summaries = {symbol: ny_fx.coverage(bars) for symbol, bars in panels.items()}
    if not any(s["ny17_rows"] for s in summaries.values()):
        raise ValueError("No native NY-close FX history was recovered")
    cutoff = str(as_of)
    # Spot FX has no session on 25 December or 1 January. The close before it is still the latest one, not a stale one.
    due = str(last_fx_session(date.fromisoformat(cutoff)))
    rows = []
    for symbol in symbols:
        bars, coverage = panels[symbol], summaries[symbol]
        last = coverage["last_date"]
        info = meta(symbol, "Technicals FX / Federal Reserve H.10", symbol, "",
                    "17:00 America/New_York; H.10 noon only on otherwise missing pair-days")
        info.update(fx_history=FX_HISTORY, fx_coverage=coverage, source=coverage["latest_source"],
                    first_date=coverage["first_date"], last_date=last, data_through=last,
                    rows=coverage["rows"], history_sufficient=len(bars) >= 252, as_of=cutoff,
                    expected_lag_days=0, stale=last != due,
                    status=("missing" if not bars else "ok" if last == due else "stale"),
                    error="" if bars else "No qualifying NY-close or official H.10 observation")
        # Replace the entire private input, including corrections, fallback removals
        # and an intentionally empty symbol; a legacy noon CSV can never survive.
        store_series(root, symbol, {day: bar.close for day, bar in bars.items()})
        rows.append(save_meta(root, symbol, info))
    receipt = {"as_of": cutoff, "fx_history": FX_HISTORY, "symbols": symbols}
    atomic_text(root / "ny17" / "manifest.json", lambda f: json.dump(receipt, f, sort_keys=True))
    return rows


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
