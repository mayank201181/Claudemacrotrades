"""A43 cash-market adapters. Caches are private. Native yields are percent levels."""
from __future__ import annotations

import csv
import hashlib
import re
import io
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from . import cache, transport

# Yahoo exchange-local raw Close, Investing.com matching cash-index instrument, Stooq symbol.
INDEX = {
    "SPX": ("S&P 500", "^GSPC", "166", "^spx"),
    "NDX": ("Nasdaq 100", "^NDX", "20", "^ndx"),
    "RTY": ("Russell 2000", "^RUT", "170", "^rut"),
    "N225": ("Nikkei 225", "^N225", "178", "^nkx"),
    "HSI": ("Hang Seng", "^HSI", "179", "^hsi"),
    "KOSPI": ("KOSPI", "^KS11", "37426", "^kospi"),
    "NIFTY": ("Nifty 50", "^NSEI", "17940", None),
    "TAIEX": ("Taiwan Weighted", "^TWII", "38017", "^twse"),
    "ASX200": ("S&P/ASX 200", "^AXJO", "171", None),
    "SX5E": ("EURO STOXX 50", "^STOXX50E", "175", "^stx50e"),
    "FTSE": ("FTSE 100", "^FTSE", "27", "^ukx"),
    "HSCEI": ("Hang Seng China Enterprises", "^HSCE", "38012", None),
    "HSTECH": ("Hang Seng TECH", "HSTECH.HK", "1164092", None),
    "CSI300": ("CSI 300", "000300.SS", "940801", None),
    "FTXIN9": ("FTSE China A50", "XIN9.FGI", "28930", None),
    "SET": ("Thailand SET", "^SET.BK", "38015", None),
    "STI": ("Straits Times Index", "^STI", "40006", None),
    "DAX": ("DAX performance index, dividends reinvested", "^GDAXI", "172", "^dax"),
    "BOVESPA": ("Ibovespa", "^BVSP", "17920", "^bvp"),
    "DXY": ("ICE US Dollar Index", "DX-Y.NYB", "942611", None),
    "MOVE": ("ICE BofA MOVE Index", "^MOVE", "1164091", None),
}
FUNDS = {
    "EWZ": ("iShares MSCI Brazil ETF", "EWZ"), "TLT": ("iShares 20+ Year Treasury ETF", "TLT"),
    "GLD": ("SPDR Gold Shares ETF", "GLD"), "USO": ("United States Oil Fund ETF", "USO"),
    "COPPER": ("CPER United States Copper Index Fund ETF proxy", "CPER"),
}
FUND_IDS = {"EWZ": "509", "TLT": "40654", "GLD": "9227", "USO": "44794", "COPPER": "44787"}
CBOE = {"VIX": "VIXCLS", "VXN": "VXNCLS", "OVX": "OVXCLS"}
ENERGY = {"WTI": ("Cushing WTI spot, USD/barrel", "pet", "RWTC", "DCOILWTICO"),
          "BRENT": ("Brent Europe FOB spot, USD/barrel", "pet", "RBRTE", "DCOILBRENTEU"),
          "NATGAS": ("Henry Hub natural gas spot, USD/MMBtu", "ng", "RNGWHHD", "DHHNGSP")}
# Keep separate symbols and caches for rolled front contracts and the archived EIA spots.
ENERGY_FUTURES = {
    "WTI_FUT": ("WTI crude front future", "CL=F"),
    "BRENT_FUT": ("Brent last-day financial front future", "BZ=F"),
    "NATGAS_FUT": ("Henry Hub natural gas front future", "NG=F"),
}
METALS = {"XAUUSD": ("Gold spot, USD per troy ounce", "68", "xauusd"),
          "XAGUSD": ("Silver spot, USD per troy ounce", "69", "xagusd")}
MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
RBA = "https://www.rba.gov.au/statistics/tables/csv/"
TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/"
SLOPES = {"US2Y10Y":("US10Y","US2Y"), "US5Y30Y":("US30Y","US5Y"), "US2Y30Y":("US30Y","US2Y")}
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
INVESTING = "https://api.investing.com/api/financialdata/historical/"
START = date(2005,1,1)


def _meta(provider, ticker, url, fixing):
    return dict(provider=provider,ticker=ticker,url=url,fixing=fixing)


def _epoch(d):
    return int(datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc).timestamp())


def _yahoo(ticker, start, end):
    url = YAHOO+quote(ticker,safe="")+"?"+urlencode(dict(period1=_epoch(start-timedelta(days=1)),period2=_epoch(end+timedelta(days=2)),interval="1d"))
    r = json.loads(transport.get_bytes(url,timeout=15))["chart"]["result"][0]
    if r["meta"]["symbol"].casefold()!=ticker.casefold():
        raise ValueError("unexpected Yahoo instrument")
    zone = ZoneInfo(r["meta"]["exchangeTimezoneName"])
    values = {datetime.fromtimestamp(t,zone).date().isoformat():float(v) for t,v in
              zip(r["timestamp"],r["indicators"]["quote"][0]["close"],strict=True) if v is not None}
    _fill_last(values,ticker,r,zone)
    return values, _meta("Yahoo Finance",ticker,url,f"Unadjusted vendor Close, exchange date {zone.key}")


def _fill_last(values, ticker, r, zone):
    """For hours after a cash index closes, Yahoo's newest daily bar has no close (KOSPI, TAIEX, NIFTY, HSI, STI). Its
    quote stamped at the end of that session has it. For the Nikkei the quote is already the next session's by the
    morning run: the publisher's own file has the close. Without either the day stays missing, as before."""
    from technicals.feeds import quoted_close
    if not ticker.startswith("^") or ticker in ("^VIX","^MOVE"):
        return
    last = [datetime.fromtimestamp(t,zone).date() for t,v in
            zip(r["timestamp"],r["indicators"]["quote"][0]["close"],strict=True) if v is None][-1:]
    now = datetime.now(timezone.utc)
    if not last or (now.date()-last[0]).days > 4:
        return
    day = last[0]
    end = ((r["meta"].get("currentTradingPeriod") or {}).get("regular") or {}).get("end") or 0
    price = None
    if ticker=="^N225":
        try:
            price = _nikkei(day,day)[0].get(day.isoformat())
        except Exception:  # an optional second source never costs the history
            return
    elif now.timestamp() >= end+1800 or datetime.fromtimestamp(end,zone).date() > day:
        price = quoted_close(r["meta"],zone,day)
    if price is not None and price > 0:
        values[day.isoformat()] = float(price)


def _investing(ticker, start, end, fixing="Vendor daily close on publisher session label"):
    # Split long requests. The endpoint truncates extended histories in one call.
    values = {}
    chunk = start
    base = INVESTING+ticker
    headers = {"Domain-Id":"www", "Origin":"https://www.investing.com",
               "Referer":"https://www.investing.com/", "X-Requested-With":"XMLHttpRequest"}
    while chunk <= end:
        limit = min(end,date(chunk.year+4,12,31))
        url = base+"?"+urlencode({"start-date":chunk,"end-date":limit,"time-frame":"Daily"})
        for r in (json.loads(transport.get_bytes(url,headers=headers,timeout=25))["data"] or []):
            v=r.get("last_closeRaw")
            if v is not None: values[r["rowDateTimestamp"][:10]]=float(v)
        chunk=limit+timedelta(days=1)
    return values, _meta("Investing.com",ticker,base,fixing)


def _metal_chart(ticker,start,end):
    # Same vendor/spot instrument; public chart closes round the same history.
    # The endpoint limits history per request, so restrict this backup to warm refreshes.
    base=f"https://api.investing.com/api/financialdata/{ticker}/historical/chart/"
    q=urlencode(dict(interval="P1D",pointscount=160,start=_epoch(start),end=_epoch(end+timedelta(days=1))))
    hdr={"Domain-Id":"www","Origin":"https://www.investing.com","Referer":"https://www.investing.com/",
         "X-Requested-With":"XMLHttpRequest"}
    payload=json.loads(transport.get_bytes(base+"?"+q,headers=hdr,timeout=15))
    rows={datetime.fromtimestamp(r[0]/1000,timezone.utc).date().isoformat():float(r[4]) for r in payload["data"]}
    return rows,_meta("Investing.com chart",ticker,base,"OTC vendor spot close on publisher session label")


def _stooq(ticker,start,end):
    url="https://stooq.com/q/d/l/?"+urlencode(dict(s=ticker,i="d",d1=start.strftime("%Y%m%d"),d2=end.strftime("%Y%m%d")))
    table=csv.DictReader(io.StringIO(transport.get_bytes(url,timeout=12).decode("utf-8-sig")))
    data={r["Date"]:float(r["Close"]) for r in table}
    return data,_meta("Stooq",ticker,url,"Stooq daily Close; exchange/provider observation date")


def _fred(code,start,end):
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode(dict(id=code,cosd=start,coed=end))
    table=csv.DictReader(io.StringIO(transport.get_bytes(url,timeout=60).decode("utf-8-sig")))
    dates=table.fieldnames[0]
    data={r[dates]:float(r[code]) for r in table if r.get(code) not in (None,"",".","NA")}
    return data,_meta("FRED",code,url,"Publisher daily series observation date")


def _nikkei(start,end):
    url="https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"
    rows=csv.DictReader(io.StringIO(transport.get_bytes(url,timeout=15).decode("cp932",errors="replace")))
    data={r["Date of Data"].replace("/","-"):float(r["Close"]) for r in rows if (r["Date of Data"] or "")[:1].isdigit()}
    return data,_meta("Nikkei Indexes","N225",url,"Nikkei published Japanese session close")


def _twse(start,end):
    # The official report is paginated by calendar month. Suitable for a warm refresh.
    cur=start.replace(day=1)
    data={}
    url="https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK"
    while cur<=end:
        payload=json.loads(transport.get_bytes(url+"?"+urlencode({"date":cur.strftime("%Y%m%d"),"response":"json"}),timeout=15))
        for row in payload.get("data",[]):
            data[row[0].replace("/","-")]=float(row[4].replace(",",""))
        cur=(cur.replace(day=28)+timedelta(days=4)).replace(day=1)
    return data,_meta("Taiwan Stock Exchange","TAIEX",url,"TWSE official TAIEX session close")


def _cboe(code,start,end):
    url=f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{code}_History.csv"
    # Fixed publisher file; read only a suffix on warm runs that honor byte ranges.
    row_sample=(end-start).days<50
    headers={"Range":"bytes=-18000"} if row_sample else None
    content=transport.get_bytes(url,headers=headers,timeout=20).decode("utf-8-sig")
    lines=content.splitlines()
    if lines and lines[0].upper().startswith("DATE,"):
        rows=csv.DictReader(lines)
        values={datetime.strptime(r["DATE"],"%m/%d/%Y").date().isoformat():float(r.get("CLOSE") or r[code]) for r in rows}
    else:
        values={}
        for r in csv.reader(lines[1:]):
            if len(r) in (2,5):values[datetime.strptime(r[0],"%m/%d/%Y").date().isoformat()]=float(r[-1])
    return values,_meta("Cboe",code,url,"Cboe cash volatility index closing value")


def _cboe_history(code,start,end):
    values,meta=_cboe(code,start,end)
    if code=="VIX" or not values or start>=date.fromisoformat(min(values)):
        return values,meta
    first=date.fromisoformat(min(values))
    # FRED republishes the same Cboe benchmark with earlier observations. Limit the
    # optional cold read to pre-CDN history plus a small same-fixing overlap.
    try:
        prefix,mirror=_fred(CBOE[code],start,min(end,first+timedelta(days=105)))
        overlap=values.keys() & prefix.keys()
        if not overlap or any(abs(values[d]-prefix[d])>1e-6 for d in overlap):
            raise ValueError("FRED/Cboe overlap missing or disagrees")
        earlier={d:v for d,v in prefix.items() if d<first.isoformat()}
        values.update(earlier)
        meta.update(provider="Cboe with FRED historical extension",history_extension_rows=len(earlier),
                    history_extension_check_n=len(overlap),history_extension_url=mirror["url"])
    except Exception as exc:
        meta.update(history_extension_pending=True,history_extension_error=str(exc)[:180])
    return values,meta


def _eia(code,sector,start,end):
    import xlrd
    # EIA distributes its keyless native archive as an XLS. It does not offer date parameters.
    # Prefer the FRED date-range endpoint on warm updates; this file is the official fallback.
    url=f"https://www.eia.gov/dnav/{sector}/hist_xls/{code}d.xls"
    book=xlrd.open_workbook(file_contents=transport.get_bytes(url,timeout=25))
    sheet=book.sheet_by_name("Data 1")
    values={xlrd.xldate_as_datetime(c.value,book.datemode).date().isoformat():float(v.value)
            for c,v in zip(sheet.col(0),sheet.col(1)) if c.ctype==xlrd.XL_CELL_DATE and v.ctype==xlrd.XL_CELL_NUMBER}
    return values,_meta("US Energy Information Administration",code,url,"Daily physical market spot assessment")


def _treasury(code,start,end):
    tenor=code[2:-1]
    values={}
    # Treasury publishes a consolidated 1990–2023 archive and one file per year thereafter.
    periods = (["1990-2023"] if start.year<=2023 else []) + list(range(max(2024,start.year),end.year+1))
    for y in periods:
        url=TREASURY+f"par-yield-curve-rates-{y}.csv"
        data=transport.get_bytes(url,timeout=15).decode("utf-8-sig")
        reader=csv.DictReader(io.StringIO(data))
        names={n.casefold():n for n in reader.fieldnames}
        col=names[tenor+" yr"]
        day=names["date"]
        for r in reader:
            value=r.get(col)
            if value and value not in ("N/A","NA"):
                values[datetime.strptime(r[day],"%m/%d/%Y").date().isoformat()]=float(value)
    return values,_meta("US Treasury",code,TREASURY,"Daily Treasury par yield curve; percent per annum")


def _ecb(code,start,end):
    tenor=code[2:]
    key=f"B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{tenor}"
    url="https://data-api.ecb.europa.eu/service/data/YC/"+key+"?"+urlencode(dict(startPeriod=start,endPeriod=end,format="csvdata"))
    rows=csv.DictReader(io.StringIO(transport.get_bytes(url,timeout=25).decode("utf-8-sig")))
    return {r["TIME_PERIOD"]:float(r["OBS_VALUE"]) for r in rows if r["OBS_VALUE"]},_meta("ECB",key,url,"Euro area AAA zero-coupon curve, percent continuously compounded; use DE10Y for the German benchmark")


def _mof(start,end):
    pages=["jgbcme.csv"]
    if start.strftime("%Y-%m")!=end.strftime("%Y-%m") or (end-start).days>31:
        pages.insert(0,"historical/jgbcme_all.csv")
    data={}
    for page in pages:
        lines=transport.get_bytes(MOF+page,timeout=20).decode("cp932",errors="replace").splitlines()
        for r in csv.DictReader(lines[1:]):
            if (r.get("Date") or "")[:1].isdigit() and r.get("10Y") not in ("","-",None):
                data[datetime.strptime(r["Date"],"%Y/%m/%d").date().isoformat()]=float(r["10Y"])
    return data,_meta("Japan Ministry of Finance","10Y",MOF,"Daily JGB 10-year constant maturity yield in percent")


def _boe(start,end):
    params={"csv.x":"yes","Datefrom":start.strftime("%d/%b/%Y"),"Dateto":end.strftime("%d/%b/%Y"),
            "SeriesCodes":"IUDMNPY","CSVF":"TN","UsingCodes":"Y"}
    url="https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"+urlencode(params)
    table=csv.DictReader(io.StringIO(transport.get_bytes(url,timeout=20).decode("utf-8-sig")))
    rows={datetime.strptime(r["DATE"],"%d %b %Y").date().isoformat():float(r["IUDMNPY"]) for r in table if r.get("IUDMNPY") not in ("","..",None)}
    return rows,_meta("Bank of England","IUDMNPY",url,"UK nominal government 10-year par yield, percent per annum")


def _rba(start,end):
    code="FCMYGBAG10D"
    pages=["f2-data.csv"]
    rows={}
    for p in pages:
        text=transport.get_bytes(RBA+p,timeout=20).decode("utf-8-sig")
        parts=list(csv.reader(io.StringIO(text)))
        header=next(i for i,r in enumerate(parts) if r and r[0]=="Series ID")
        col=parts[header].index(code)
        for r in parts[header+1:]:
            if len(r)>col and r[0] and r[col]: rows[datetime.strptime(r[0],"%d-%b-%Y").date().isoformat()]=float(r[col])
    meta=_meta("Reserve Bank of Australia",code,RBA+"f2-data.csv","RBA daily Australian government interpolated 10-year yield")
    if start<date(2013,5,20):
        import xlrd
        url="https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls"
        try:
            workbook=xlrd.open_workbook(file_contents=transport.get_bytes(url,timeout=20))
            sh=workbook.sheet_by_name("Data")
            head=next(i for i in range(20) if sh.cell_value(i,0)=="Mnemonic")
            col=sh.row_values(head).index(code)
            previous={}
            for i in range(head+1,sh.nrows):
                day,cell=sh.cell(i,0),sh.cell(i,col)
                if day.ctype in (xlrd.XL_CELL_DATE,xlrd.XL_CELL_NUMBER) and cell.ctype==xlrd.XL_CELL_NUMBER:
                    d=xlrd.xldate_as_datetime(day.value,workbook.datemode).date().isoformat()
                    if start.isoformat()<=d<"2013-05-20":previous[d]=float(cell.value)
            rows.update(previous)
            meta.update(history_extension_url=url,history_extension_rows=len(previous))
        except Exception as exc:
            meta.update(history_extension_pending=True,history_extension_error=str(exc)[:180])
    return rows,meta


def _bund(code,start,end):
    tenor={"DE10Y":"000000WT1010","DE2Y":"000000WT0202"}[code]
    ticker="D.REN.EUR."+("A610." if code=="DE2Y" else "A630.")+tenor+".A"
    url="https://api.statistiken.bundesbank.de/rest/data/BBSSY/"+ticker+"?"+urlencode(dict(format="csv",startPeriod=start,endPeriod=end))
    lines=csv.reader(io.StringIO(transport.get_bytes(url,timeout=20).decode("utf-8-sig")),delimiter=";")
    rows={r[0]:float(r[1].replace(",",".")) for r in lines if len(r)>1 and r[0][:1].isdigit() and r[1] not in ("",".")}
    return rows,_meta("Deutsche Bundesbank",ticker,url,"Current federal benchmark yield at the Bundesbank Frankfurt midday reference, percent")


def candidates(sym,s,e):
    if sym in INDEX:
        _,yahoo,inv,stooq=INDEX[sym]
        options=[lambda:_yahoo(yahoo,s,e)]
        if sym=="N225":
            if (e-s).days<1000:
                options.append(lambda:_nikkei(s,e))
            options.append(lambda:_fred("NIKKEI225",s,e))
        if sym=="TAIEX" and (e-s).days<=50:
            options.append(lambda:_twse(s,e))
        if sym!="N225":
            options.append(lambda:_investing(inv,s,e))
        if stooq:options.append(lambda:_stooq(stooq,s,e))
        other={"SPX":"SP500","NDX":"NASDAQ100"}
        if sym in other:options.append(lambda:_fred(other[sym],s,e))
        return options
    if sym in FUNDS:
        ticker=FUNDS[sym][1]
        # Historical Stooq US ETF prices can be dividend adjusted and are ineligible
        # substitutes for the unadjusted Yahoo close.
        return [lambda:_yahoo(ticker,s,e),lambda:_investing(FUND_IDS[sym],s,e,"US ETF closing price on exchange date")]
    if sym in CBOE:
        return [lambda:_cboe_history(sym,s,e),lambda:_fred(CBOE[sym],s,e),lambda:_yahoo("^"+sym,s,e)]
    if sym in METALS:
        _,inv,stooq=METALS[sym]
        options=[lambda:_investing(inv,s,e)]
        if (e-s).days<60:
            options.append(lambda:_metal_chart(inv,s,e))
        options.append(lambda:_stooq(stooq,s,e))
        return options
    if sym in ENERGY_FUTURES:
        return [lambda:_yahoo(ENERGY_FUTURES[sym][1],s,e)]
    if sym in ENERGY:
        _,sector,ticker,fred=ENERGY[sym]
        options=[lambda:_eia(ticker,sector,s,e),lambda:_fred(fred,s,e)]
        return options if (e-s).days>50 else options[::-1]
    if sym in ("US2Y","US5Y","US10Y","US30Y"):
        return [lambda:_treasury(sym,s,e),lambda:_fred("DGS"+sym[2:-1],s,e)]
    if sym in ("DE2Y","DE10Y"):
        return [lambda:_bund(sym,s,e)]
    from .official_yields import observed
    return [lambda:observed(sym,s,e)]


def asset_info(sym):
    if sym in INDEX:
        name,ticker,_,_=INDEX[sym]
        cls="vol" if sym=="MOVE" else "fx" if sym=="DXY" else "equities"
        return dict(name=name,asset_class=cls,unit="pct",ticker=ticker,provider="Yahoo Finance",url=YAHOO+quote(ticker,safe=""),fixing="Exchange/vendor close")
    if sym in CBOE:
        return dict(name="Cboe "+sym,asset_class="vol",unit="pct",provider="Cboe",ticker=sym,url=f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{sym}_History.csv",fixing="Cboe volatility index close")
    if sym in FUNDS:
        return dict(name=FUNDS[sym][0],asset_class="commodities" if sym=="COPPER" else "equities",unit="pct",ticker=FUNDS[sym][1],provider="Yahoo Finance",url=YAHOO+FUNDS[sym][1],fixing="US ETF closing price")
    if sym in METALS:
        return dict(name=METALS[sym][0],asset_class="commodities",unit="pct",provider="Investing.com",ticker=METALS[sym][1],url=INVESTING+METALS[sym][1],fixing="Vendor session label; intraday cut unverified")
    if sym in ENERGY_FUTURES:
        name,ticker=ENERGY_FUTURES[sym]
        return dict(name=name,asset_class="commodities",unit="pct",ticker=ticker,provider="Yahoo Finance",
                    url=YAHOO+quote(ticker,safe=""),fixing="Unadjusted vendor-rolled front future on exchange date")
    if sym in ENERGY:
        name,sec,tick,_=ENERGY[sym]
        return dict(name=name,asset_class="commodities",unit="pct",provider="EIA",ticker=tick,url=f"https://www.eia.gov/dnav/{sec}/hist_xls/{tick}d.xls",fixing="EIA daily physical spot assessment",expected_lag_days=7)
    return dict(name={"EU2Y":"Euro area AAA 2Y zero-coupon yield","EU10Y":"Euro area AAA 10Y zero-coupon yield","DE2Y":"German federal 2Y benchmark yield","DE10Y":"German federal 10Y benchmark yield","UK10Y":"UK 10Y par yield","JP10Y":"JGB 10Y","AU10Y":"Australian government 10Y"}.get(sym,sym),asset_class="rates",unit="percent",provider="National publisher",ticker=sym,url="",fixing="Publisher daily yield in percent")


MOVE_REVIEW_DATE = "2023-03-15"
MOVE_REVIEW_URL = "https://www.sifma.org/wp-content/uploads/2023/03/SIFMA-Insights-Spotlight-March-2023-Market-Metrics.pdf"
MOVE_REVIEW_HASH = "fc258a0865f0bf077fdbffbb772380d4e4eae064ce49102610e7b3839957cc6c"


def _correct_move(raw_dir,as_of,result,prior):
    """Apply the documented SIFMA/Bloomberg correction, or omit the reviewed stale quote."""
    day=MOVE_REVIEW_DATE
    if str(as_of)<day or not result.get("first_date") or not (result["first_date"]<=day<=result["last_date"]):
        return result
    if result.get("refresh_start","")>day and prior.get("historical_correction_sha256")==MOVE_REVIEW_HASH:
        result.update(historical_correction_sha256=MOVE_REVIEW_HASH,historical_correction_date=day,
                      historical_correction_source=MOVE_REVIEW_URL)
        return cache.save_meta(raw_dir,"MOVE",result)
    values=cache.read_prices(raw_dir,"MOVE")
    try:
        from pypdf import PdfReader
        body=transport.get_bytes(MOVE_REVIEW_URL,timeout=20)
        digest=hashlib.sha256(body).hexdigest()
        if digest!=MOVE_REVIEW_HASH:
            raise ValueError("published document differs from reviewed A41b source")
        page=PdfReader(io.BytesIO(body)).pages[10].extract_text()
        m=re.search(r"Peaked on Wednesday\s+3/15\s+at\s+([0-9]+\.[0-9]+)",page)
        if not m or "MOVE" not in page:
            raise ValueError("dated MOVE observation missing")
        values[day]=float(m.group(1))
        result["historical_correction_sha256"]=digest
    except Exception as exc:
        values.pop(day,None)
        result.pop("historical_correction_sha256",None)
        result["historical_quarantine_error"]=str(exc)[:150]
    result.update(historical_correction_date=day,historical_correction_source=MOVE_REVIEW_URL)
    cache.store_series(raw_dir,"MOVE",values)
    result["rows"]=sum(d<=str(as_of) for d in values)
    return cache.save_meta(raw_dir,"MOVE",result)


def _index_prefix(sym,rows,start,meta):
    if sym not in ("NIFTY","SX5E") or meta.get("provider")!="Yahoo Finance":
        return
    first=date.fromisoformat(min(rows))
    if (first-start).days<365:
        return
    try:
        earlier,secondary=_investing(INDEX[sym][2],start,first+timedelta(days=95))
        overlap=rows.keys() & earlier.keys()
        if len(overlap)<30:raise ValueError("insufficient history overlap")
        deviation=max(abs(earlier[d]/rows[d]-1)*10000 for d in overlap)
        if deviation>0.5:raise ValueError("cash index overlap exceeds 0.5 price bp")
        prefix={d:v for d,v in earlier.items() if d<first.isoformat()}
        rows.update(prefix)
        meta.update(history_extension_url=secondary["url"],history_extension_rows=len(prefix),
                    history_extension_check_n=len(overlap),history_extension_max_delta_bp=round(deviation,6))
    except Exception as exc:
        meta.update(history_extension_pending=True,history_extension_error=str(exc)[:180])


def collect_symbol(raw_dir,sym,as_of):
    def read(start,end):
        errors=[]
        for fn in candidates(sym,start,end):
            try:
                rows,meta=fn()
                rows={k:v for k,v in rows.items() if start.isoformat()<=k<=end.isoformat() and math.isfinite(v)}
                if sym=="US30Y":rows={d:v for d,v in rows.items() if d>="2006-02-09"}
                if not rows or ((end-start).days>730 and len(rows)<250) or ((end-start).days>12 and len(rows)<3):
                    raise ValueError(f"insufficient published history ({len(rows)} observations)")
                _index_prefix(sym,rows,start,meta)
                if sym == "UK10Y":
                    # Preserve workbook provenance outside this refresh window.
                    # A later observed IADB fixing removes that day's override.
                    sources = {d: source for d, source in prior.get("observation_sources", {}).items()
                               if d not in rows}
                    sources.update(meta.get("observation_sources", {}))
                    meta["observation_sources"] = sources
                    if max(rows) < (prior.get("last_date") or "") <= end.isoformat():
                        for field in ("provider", "fixing", "ticker", "url"):
                            if field in prior:
                                meta[field] = prior[field]
                meta['fallback_errors']=errors
                return rows,meta
            except Exception as exc:
                errors.append(str(exc)[:120])
        raise ValueError(" | ".join(errors))
    prior=cache.read_meta(raw_dir,sym)
    info=asset_info(sym)
    # Preserve the identity of an already verified historical extension on warm refreshes.
    info.update({k:v for k,v in prior.items() if k in ("history_extension_url","history_extension_rows","history_extension_check_n","history_extension_max_delta_bp")})
    result=cache.refresh_one(raw_dir,sym,as_of,read,info,start=START,
                             complete_snapshot=bool(prior.get("history_extension_pending")))
    return _correct_move(raw_dir,as_of,result,prior) if sym=="MOVE" else result


def fetch_markets(raw_dir,as_of):
    as_of=date.fromisoformat(str(as_of))
    syms=list(INDEX)+list(FUNDS)+list(CBOE)+list(ENERGY_FUTURES)+list(METALS)+["US2Y","US5Y","US10Y","US30Y","EU2Y","EU10Y","DE2Y","DE10Y","JP10Y","UK10Y","AU10Y"]
    with ThreadPoolExecutor(max_workers=12) as pool: results=list(pool.map(lambda x:collect_symbol(raw_dir,x,as_of),syms))
    metadata={r["symbol"]:r for r in results}
    for sym, legs in SLOPES.items():
        results.append(collect_spread(raw_dir, sym, legs, as_of, metadata))
    return results


def collect_spread(raw_dir, symbol, legs, as_of, metadata):
    """Replace the dated curve with the intersection of its two published legs."""
    long, short = legs
    a, b = (cache.read_prices(raw_dir, leg) for leg in legs)
    common = {d: a[d] - b[d] for d in a.keys() & b.keys() if str(START) <= d <= str(as_of)}
    errors = [metadata[leg]["error"] for leg in legs if metadata[leg].get("error")]
    info = dict(name=f"US Treasury {long[2:]} minus {short[2:]}", unit="percent", asset_class="rates",
                ticker=symbol, provider="Same-date subtraction", url="", fixing="US Treasury par curve",
                upstream_stale=any(metadata[leg]["stale"] for leg in legs), upstream_error="; ".join(errors))
    if not common:
        cache.store_series(raw_dir, symbol, {})
        return cache.save_meta(raw_dir, symbol, dict(info, symbol=symbol, first_date=None, last_date=None,
                               as_of=str(as_of), data_through=None, rows=0, status="missing", stale=True,
                               history_sufficient=False, error="No common dated Treasury observations"))
    return cache.refresh_one(raw_dir, symbol, as_of, lambda start,end: common, info, start=START,
                             complete_snapshot=True, replace_snapshot=True)
