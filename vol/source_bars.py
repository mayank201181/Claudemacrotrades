"""Native, unadjusted OHLC adapters. All timestamps denote interval starts until aggregation."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import json
import math
import re
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo
from hybrid.market_sources import ENERGY_FUTURES
from hybrid.transport import get_bytes

UTC = timezone.utc
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
START = date(2005, 1, 1)
NY = ZoneInfo("America/New_York")
DUKA = "https://freeserv.dukascopy.com/2.0/index.php?"
DUKA_FIX = "UTC calendar BID day; Sunday opening segment included in Monday"
INV = "https://api.investing.com/api/financialdata/historical/"
HEADERS = {"Domain-Id":"www","Origin":"https://www.investing.com","Referer":"https://www.investing.com/"}
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
COPPER = "https://www.westmetall.com/en/markdaten.php?"
# Source's own instrument identifier in the historical-data page for each named spot pair.
INV_IDS = {"USDINR":"160","USDKRW":"650","USDTWD":"2206","USDIDR":"2138","USDPHP":"2179",
           "USDMYR":"2168","USDCNY":"2111","USDBRL":"2103","USDTHB":"147",
           "AUDKRW":"1494","AUDINR":"1493","EURBRL":"1617","EURINR":"1646","EURKRW":"158","SGDINR":"2035"}

def stamp(day):
    return int(datetime.combine(day,time(),UTC).timestamp())

def valid(op,hi,lo,cl,*,allow_nonpositive=False):
    return (all(x is not None and math.isfinite(float(x)) for x in (op,hi,lo,cl))
            and (allow_nonpositive or lo > 0) and lo <= min(op,cl) <= max(op,cl) <= hi)

def bar(op,hi,lo,cl,*,allow_nonpositive=False):
    if cl is None or not math.isfinite(float(cl)) or (cl <= 0 and not allow_nonpositive):
        return None
    if not valid(op,hi,lo,cl,allow_nonpositive=allow_nonpositive):
        return (None,None,None,float(cl))
    return tuple(float(x) for x in (op,hi,lo,cl))

def union(bars):
    return (bars[0][0],max(r[1] for r in bars),min(r[2] for r in bars),bars[-1][3])

def duka(sym,interval,until,limit):
    if len(sym)!=6:raise ValueError("Expected a six-character spot FX or metal code")
    cut=int(until.timestamp()) if isinstance(until,datetime) else stamp(until)
    params=dict(path="chart/json3",instrument=sym[:3]+"/"+sym[3:],offer_side="BID",interval=interval,
                time_direction="P",last_update=cut*1000,limit=limit,splits="true",stocks="true",jsonp="a45")
    raw=get_bytes(DUKA+urlencode(params),headers={"Referer":"https://freeserv.dukascopy.com/"},timeout=18).decode().strip()
    if not raw.startswith("a45(") or not raw.endswith(");"):
        raise ValueError("Unexpected Dukascopy chart envelope")
    out={}
    for row in json.loads(raw[4:-2]) or []:
        if not row or len(row)!=6:continue
        ms,op,hi,lo,cl,volume=row
        if ms%3600000 or ms>cut*1000 or not volume or volume<=0 or not valid(op,hi,lo,cl):continue
        t=datetime.fromtimestamp(ms/1000,UTC)
        if interval=="1DAY" and t.hour!=0:continue
        out[t]=(op,hi,lo,cl)
    return out

def session_date(t):
    return t.date()+DAY if t.weekday()==6 else t.date()

def trading_start_end(d):
    start=datetime.combine(d,time(),UTC)
    if d.weekday()==0:
        start=datetime.combine(d-DAY,time(17),NY).astimezone(UTC)
    end=datetime.combine(d,time(17),NY).astimezone(UTC) if d.weekday()==4 else datetime.combine(d+DAY,time(),UTC)
    return start,end

def from_daily(records,lo,hi):
    groups=defaultdict(dict)
    for t,v in records.items():
        target=session_date(t)
        if t.weekday()!=5 and lo<=target<=hi:groups[target][t.date()]=v
    result={}
    for d,days in groups.items():
        if d not in days:continue   # a Sunday opening prefix is never a completed Monday
        result[d.isoformat()]=union([b for _,b in sorted(days.items())])
    return result

def from_hourly(records,lo,hi):
    """Return complete, active FX hourly paths only, in the same UTC-day convention."""
    groups=defaultdict(dict)
    for t,v in records.items():
        d=session_date(t)
        if t.weekday()!=5 and lo<=d<=hi:groups[d][t]=v
    out={}
    for d,bars in groups.items():
        start,end=trading_start_end(d)
        # Positive bars on early Sunday or after a conventionally expected Friday finish
        # may exist around a source's own holiday/DST schedule: include these actual trades.
        start=min(start,min(bars));end=max(end,max(bars)+HOUR)
        needed=round((end-start)/HOUR)
        if len(bars)==needed and min(bars)==start and max(bars)+HOUR==end:
            out[d.isoformat()]=union([v for _,v in sorted(bars.items())])
    return out

def intraday(records,as_of,now):
    now=now.astimezone(UTC)
    eligible={t:b for t,b in records.items() if t+HOUR<=now and t.weekday()!=5}
    if not eligible:return None
    latest=max(eligible); d=session_date(latest)
    if d<=as_of or (now-latest-HOUR)>timedelta(hours=2):return None
    start,end=trading_start_end(d)
    if not start<=now<end:return None
    path={t:b for t,b in eligible.items() if session_date(t)==d}
    # No high/low claims with missing hourly candles inside a partial trading session.
    start=min(start,min(path))
    if min(path)!=start or len(path)!=int((latest-start)/HOUR)+1:return None
    values=union([v for _,v in sorted(path.items())])
    return dict(zip(("open","high","low","close"),values),date=str(d),as_of_utc=(latest+HOUR).isoformat(),
                provider="Dukascopy BID hourly",fixing=DUKA_FIX,provisional=True,completed_hour_count=len(path))

def daily_history(sym,lo,hi,prior=False):
    raw={}
    # 4,000 nonempty UTC bars cover each 10-year block even with Sunday sessions.
    boundaries=[hi+DAY] if prior else [date(y,1,1) for y in range(2015,hi.year+1,12) if y<=hi.year and date(y,1,1)>lo]+[hi+DAY]
    # Recent first. An unsupported instrument has no first request rows; an older endpoint need not be hit.
    for end in reversed(boundaries):
        limit=min(4000,(hi-lo).days+10) if prior else 4000
        records=duka(sym,"1DAY",end,limit)
        if end==boundaries[-1] and not records:return {}
        raw.update(records)
        if records and min(records).date()<=lo-DAY:break
    return from_daily(raw,lo,hi)

def yahoo(symbol,ticker,lo,hi):
    query=urlencode(dict(period1=stamp(lo),period2=stamp(hi+DAY),interval="1d"))
    result=json.loads(get_bytes(YAHOO+quote(ticker,safe="")+"?"+query,timeout=18))["chart"]["result"][0]
    if result["meta"]["symbol"].upper()!=ticker.upper():raise ValueError("Yahoo symbol mismatch")
    zone=ZoneInfo(result["meta"]["exchangeTimezoneName"]);quotes=result["indicators"]["quote"][0]
    out={}
    for i,t in enumerate(result["timestamp"]):
        d=datetime.fromtimestamp(t,zone).date()
        if lo<=d<=hi and d.weekday()<5:
            values=bar(*(quotes[k][i] for k in ("open","high","low","close")),
                       allow_nonpositive=symbol in ENERGY_FUTURES)
            if values:out[str(d)]=values
    close_type = "Unadjusted vendor-rolled front future" if symbol in ENERGY_FUTURES else "Vendor cash index/fund Close"
    return out,{"provider":"Yahoo Finance","fixing":close_type+" on exchange date "+str(zone),
                "range_source":"Native unadjusted daily High/Low on same exchange session","url":YAHOO+quote(ticker,safe=""),"ticker":ticker}

def investing(symbol,lo,hi):
    code=INV_IDS[symbol];out={}
    for year in range(lo.year,hi.year+1):
        start=max(lo,date(year,1,1));end=min(hi,date(year,12,31))
        params={"start-date":str(start),"end-date":str(end),"time-frame":"Daily"}
        rows=json.loads(get_bytes(INV+code+"?"+urlencode(params),headers=HEADERS,timeout=18)).get("data") or []
        for r in rows:
            d=date.fromisoformat(r["rowDateTimestamp"][:10])
            if lo<=d<=hi and d.weekday()<5:
                nums=[r.get(k) for k in ("last_openRaw","last_maxRaw","last_minRaw","last_closeRaw")]
                vals=bar(*(float(v) if v is not None else None for v in nums))
                if vals:out[str(d)]=vals
    return out,{"provider":"Investing.com spot FX","fixing":"Vendor spot trading-day close, exact fixing time unpublished",
                "range_source":"Native same-instrument trading-day High/Low","url":INV+code,"ticker":code}

def copper(lo,hi):
    ans={}
    for year in range(lo.year,hi.year+1):
        url=COPPER+urlencode(dict(action="table",field="LME_Cu_cash",year=year))
        text=get_bytes(url,timeout=16).decode()
        if "LME Copper Cash-Settlement</th>" not in text:raise ValueError("Unexpected copper quote table")
        for dt,px in re.findall(r"<td\s*>(\d{1,2}\. [A-Za-z]+ \d{4})</td>\s*<td\s*>([\d,.]+)</td>",text):
            d=datetime.strptime(dt,"%d. %B %Y").date()
            if d.year==year and lo<=d<=hi:ans[str(d)]=(None,None,None,float(px.replace(",","")))
    return ans,{"provider":"Westmetall / LME","fixing":"LME copper cash settlement, USD/metric tonne",
                "range_source":"No intraday high/low in cash-settlement publication","url":COPPER+"action=table&field=LME_Cu_cash","ticker":"LME_Cu_cash"}

NY_FIX = "17:00 America/New_York BID; session from prior weekday's 17:00 cut, weekend closure excluded"

def ny_label(t):
    loc=t.astimezone(NY)
    if loc.weekday()==5 or (loc.weekday()==6 and loc.hour<17) or (loc.weekday()==4 and loc.hour>=17):
        return None
    return loc.date() + (DAY if loc.hour>=17 else timedelta())

def ny_daily(records,lo,hi):
    grouped=defaultdict(dict)
    for t,row in records.items():
        d=ny_label(t)
        if d and lo<=d<=hi:grouped[d][t]=row
    out={}
    for d,path in grouped.items():
        end=datetime.combine(d,time(17),NY).astimezone(UTC)
        start=datetime.combine(d-DAY,time(17),NY).astimezone(UTC)
        last=path.get(end-HOUR)
        if last is None:continue
        if min(path)==start and len(path)==int((end-start)/HOUR):
            out[str(d)]=union([v for _,v in sorted(path.items())])
        else:
            out[str(d)]=(None,None,None,last[3])
    return out

def ny_partial(records,as_of,now):
    label=ny_label(now)
    if not label or label<=as_of:return None
    bars={t:v for t,v in records.items() if ny_label(t)==label and t+HOUR<=now}
    if not bars:return None
    start=datetime.combine(label-DAY,time(17),NY).astimezone(UTC)
    last=max(bars)
    if now-last-HOUR>timedelta(hours=2):return None
    good=min(bars)==start and len(bars)==int((last-start)/HOUR)+1
    values=union([v for _,v in sorted(bars.items())]) if good else (None,None,None,bars[last][3])
    return dict(zip(("open","high","low","close"),values),date=str(label),as_of_utc=(last+HOUR).isoformat(),
                provider="Dukascopy BID hourly",fixing=NY_FIX,provisional=True,completed_hour_count=len(bars))

def cn_month(yr,month):
    """Historical hourly archives provide the 2012–14 history missing in chart/json3."""
    import calendar,lzma,struct
    source=f"https://www.dukascopy.com/datafeed/USDCNH/{yr}/{month-1:02}/BID_candles_hour_1.bi5"
    try:data=lzma.decompress(get_bytes(source,timeout=12))
    except lzma.LZMAError as exc:raise ValueError("Invalid hourly binary archive") from exc
    layout=struct.Struct(">5If")
    if len(data)!=calendar.monthrange(yr,month)[1]*24*layout.size:raise ValueError("Partial hourly archive")
    start=datetime(yr,month,1,tzinfo=UTC);out={}
    for i,(offset,op,cl,lo,hi,volume) in enumerate(layout.iter_unpack(data)):
        if offset!=3600*i:raise ValueError("Incorrect hourly archive offset")
        if volume>0 and valid(op,hi,lo,cl):
            out[start+timedelta(seconds=offset)]=(op/1e5,hi/1e5,lo/1e5,cl/1e5)
    return out

def cnh_history(lo,hi,fixed):
    start=max(lo-DAY,date(2012,6,25));cursor=start;raw={}
    while cursor<=hi:
        end=min(cursor+timedelta(days=150),hi+DAY)
        if end>=date(2014,4,1):
            raw.update(duka("USDCNH","1HOUR",end,min(3650,(end-cursor).days*24+50)))
        cursor=end
    cursor=start.replace(day=1)
    while cursor<=min(hi,date(2014,6,30)):
        try:raw.update(cn_month(cursor.year,cursor.month))
        except (OSError,ValueError,EOFError,RuntimeError):pass
        cursor=(cursor.replace(day=28)+timedelta(days=4)).replace(day=1)
    calculated=ny_daily(raw,lo,hi)
    # Same instrument, quote side and exact cutoff as the Hybrid CNH adapter. Its independently
    # verified terminal close is usable when the full hourly path is absent, including archive gaps.
    for d,c in fixed.items():
        if not str(lo)<=d<=str(hi):continue
        got=calculated.get(d)
        if got is None or abs(got[3]/c-1)>0.002:calculated[d]=(None,None,None,c)
    return calculated

def yahoo_open(ticker,as_of,now):
    result=json.loads(get_bytes(YAHOO+quote(ticker,safe="")+"?range=1d&interval=5m",timeout=12))["chart"]["result"][0]
    meta=result["meta"];zone=ZoneInfo(meta["exchangeTimezoneName"])
    if meta["symbol"].upper()!=ticker.upper():return None,None
    times=meta.get("currentTradingPeriod",{}).get("regular",{})
    s,e=times.get("start"),times.get("end");ticks=result.get("timestamp",[])
    if not s or not e or not ticks:return None,None
    today=datetime.fromtimestamp(s,zone).date()
    if today<=as_of or today!=now.astimezone(zone).date():return None,None
    quotes=result["indicators"]["quote"][0];validbars={}
    for i,t in enumerate(ticks):
        if s<=t and (t-s)%300==0 and t+300<=min(now.timestamp(),e):
            row=bar(*(quotes[k][i] for k in ("open","high","low","close")))
            if row and row[0] is not None:validbars[t]=row
    if not validbars:return None,None
    last=max(validbars)
    if now.timestamp()>=e:
        finished=last+300>=e-300
        return None, str(today) if finished else None
    if not s<=now.timestamp()<e or now.timestamp()-last>35*60:return None,None
    full=min(validbars)==s and len(validbars)==(last-s)//300+1
    row=union([x for _,x in sorted(validbars.items())]) if full else (None,None,None,validbars[last][3])
    return dict(zip(("open","high","low","close"),row),date=str(today),as_of_utc=datetime.fromtimestamp(last+300,UTC).isoformat(),
                provider="Yahoo Finance intraday cash-market bars",fixing="Exchange regular session "+str(zone),
                provisional=True,completed_5min_count=len(validbars)),None
