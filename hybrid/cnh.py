"""FX day closes on the 17:00 America/New_York cut using the preceding BID hour."""
from __future__ import annotations
import calendar
import csv
import io
import lzma
import struct
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from .transport import get_bytes, SHARED
from . import cnh_repair, duka_guard
from .cache import atomic_text, read_prices, trailing_date

NY = ZoneInfo("America/New_York")
URL = "https://datafeed.dukascopy.com/datafeed/USDCNH/{year}/{month:02d}/BID_candles_hour_1.bi5"
RECORD = struct.Struct(">5If")


def ny_close(year,month,blob):
    if not blob:
        raise ValueError("Dukascopy returned an empty monthly archive")
    rows=cnh_repair._binary("USDCNH", date(year,month,1), blob)
    out={}
    for stamp,bar in rows.items():
        cut=(stamp+timedelta(hours=1)).astimezone(NY)
        if cut.hour==17 and cut.weekday()<5:
            out[cut.date().isoformat()]=bar[3]
    return out


def _stored(days):
    return {d:cl for d,cl in days.items() if duka_guard.stored("USDCNH", d, (None,None,None,cl))}


def _checked_file(file):
    with file.open() as f:
        previous={d:float(v) for d,v in csv.reader(f)}
    clean=_stored(previous)
    if clean != previous:
        atomic_text(file,lambda f:csv.writer(f,lineterminator="\n").writerows(sorted(clean.items())))
    return clean


def fetch_months(root,start,end):
    # A private cache of independently completed months lets cold recovery progress across runs.
    directory=Path(root)/"cnh_months"
    first = max(start.replace(day=1),date(2012,6,1))
    months=[]
    while first<=end:
        months.append(first)
        first=(first.replace(day=28)+timedelta(days=4)).replace(day=1)
    def one(m):
        file=directory/(m.strftime("%Y-%m")+".csv")
        current=m==datetime.now(timezone.utc).date().replace(day=1)
        if file.exists() and not current:
            return _checked_file(file),None
        url=URL.format(year=m.year,month=m.month-1)
        try:
            if current:
                data={}
                day=max(start,m)
                while day<=end:
                    if day.weekday()<5:
                        if SHARED.remaining()<=0:raise TimeoutError("CNH daily quote deadline")
                        minute_url=(f"https://datafeed.dukascopy.com/datafeed/USDCNH/{day.year}/"
                                    f"{day.month-1:02}/{day.day:02}/BID_candles_min_1.bi5")
                        blob=get_bytes(minute_url,timeout=15)
                        if blob:
                            epoch=datetime(day.year,day.month,day.day,tzinfo=timezone.utc)
                            raw=lzma.decompress(blob)
                            if len(raw)!=1440*RECORD.size:raise ValueError("Incomplete minute archive")
                            for i,(off,op,cl,lo,hi,vol) in enumerate(RECORD.iter_unpack(raw)):
                                if off!=60*i:raise ValueError("Unexpected minute offset")
                                local=(epoch+timedelta(seconds=off)).astimezone(NY)
                                if not vol>0:continue
                                problem=duka_guard.reason("USDCNH",op/1e5,hi/1e5,lo/1e5,cl/1e5)
                                if problem:
                                    duka_guard.note("USDCNH",duka_guard.session(local),problem,"bi5")
                                    continue
                                if local.hour==16 and local.minute==59:
                                    data[local.date().isoformat()]=cl/100000
                    day+=timedelta(days=1)
            else:
                data=ny_close(m.year,m.month,get_bytes(url,timeout=18))
            if not current:
                atomic_text(file,lambda f:csv.writer(f,lineterminator="\n").writerows(sorted(data.items())))
            return data,None
        except Exception as exc:
            return {},f"{m:%Y-%m}: {type(exc).__name__}: {exc}"
    prices={};missing=[]
    # Newest first so even a curtailed cold backfill fetches the tradable end first.
    with ThreadPoolExecutor(2) as pool:
        for data,error in pool.map(one,reversed(months)):
            prices.update(data)
            if error: missing.append(error)
    if not prices:
        raise RuntimeError("Dukascopy yielded no 17:00 closes. "+" | ".join(missing[:2]))
    overrides={"unfetched_months":len(missing),"incomplete_history":bool(missing)}
    if missing:
        overrides.update(upstream_stale=True,upstream_error="Incomplete Dukascopy month fetch: "+" | ".join(missing[:2]))
    return {k:v for k,v in prices.items() if str(start)<=k<=str(end)},overrides

CHART = "https://freeserv.dukascopy.com/2.0/index.php?"
HOURLY_START = date(2012,6,26)


def chart_block(start,end):
    import json
    from urllib.parse import urlencode
    last=datetime.combine(end+timedelta(days=1), datetime.min.time(),tzinfo=timezone.utc)
    limit=min(5000,(end-start).days*24+25)
    query=urlencode(dict(path="chart/json3",instrument="USD/CNH",offer_side="BID",interval="1HOUR",
                         time_direction="P",last_update=int(last.timestamp()*1000),limit=limit,
                         splits="true",stocks="true",jsonp="a43chart"))
    text=get_bytes(CHART+query,headers={"Referer":"https://freeserv.dukascopy.com/"},timeout=25).decode()
    if not text.startswith("a43chart(") or not text.rstrip().endswith(");"):raise ValueError("Invalid chart wrapper")
    rows=duka_guard.chart("USDCNH",json.loads(text.strip()[9:-2]))
    out={}
    for stamp,op,hi,lo,cl,volume in rows:
        cut=datetime.fromtimestamp(stamp/1000+3600,timezone.utc).astimezone(NY)
        if start<=cut.date()<=end and cut.weekday()<5 and cut.hour==17 and cut.minute==0 and volume>0:
            if not 0<lo<=cl<=hi:raise ValueError("Invalid chart OHLC")
            out[cut.date().isoformat()]=cl
    if not out or (end-start).days>20 and (min(out)>str(start+timedelta(days=7)) or max(out)<str(end-timedelta(days=7))):
        raise ValueError("Incomplete Dukascopy chart span")
    return out


def reconcile_chart(root,days,start,end):
    """Prefer source-native BID bars for archived or internally inconsistent months.

    A chart history response for USD/CNH contained a foreign instrument for a
    subset of two months. Validate the entire month against the native source.
    """
    import statistics
    if not days:return {}
    median=statistics.median(days.values())
    benchmark=read_prices(root,"USDCNY")  # validation signal only, never used as an offshore price
    known=_stored(read_prices(root,"USDCNH"))
    prior_dates=[d for d in known if d<str(start)]
    prior=known[max(prior_dates)] if prior_dates else None
    months={date.fromisoformat(day).replace(day=1) for day in days}
    for month in sorted(months):
        key=month.strftime("%Y-%m")
        data={d:v for d,v in days.items() if d.startswith(key)}
        file=Path(root)/"cnh_months"/(key+".csv")
        if file.exists():
            native={d:v for d,v in _checked_file(file).items() if str(start)<=d<=str(end)}
        elif (any(abs(v/median-1)>0.20 or d in benchmark and abs(v/benchmark[d]-1)>0.20
                  for d,v in data.items())
              or prior and abs(statistics.median(data.values())/prior-1)>0.20):
            last=date(month.year,month.month,calendar.monthrange(month.year,month.month)[1])
            native,details=fetch_months(root,max(start,month),min(end,last))
            if details.get("incomplete_history"):raise ValueError(f"Cannot verify anomalous CNH month {key}")
        else:
            continue
        for d in data:del days[d]
        days.update(native)
    return _stored(days)


def fetch_cnh(root,start,end):
    start=max(start,HOURLY_START)
    if end<start:raise ValueError("No offshore Dukascopy hourly history before 2012-06-26.")
    if (end-start).days<40:
        try:return reconcile_chart(root,chart_block(start,end),start,end),{"incomplete_history":False}
        except Exception:return fetch_months(root,start,end)
    # Slice at half-year boundaries, newest first. Keep successful completed blocks
    # private so interrupted full-history construction resumes at the next gap.
    blocks=[]
    d=start
    while d<=end:
        finish=min(end,date(d.year,6 if d.month<7 else 12,30 if d.month<7 else 31))
        blocks.append((d,finish))
        d=finish+timedelta(days=1)
    existing=_stored(read_prices(root,"USDCNH"))
    def load(span):
        a,b=span
        path=Path(root)/"cnh_blocks"/(f"{a}_{b}.csv")
        if path.exists() and b<end:
            cached=_checked_file(path)
            verified=reconcile_chart(root,cached.copy(),a,b)
            if verified!=cached:atomic_text(path,lambda f:csv.writer(f,lineterminator="\n").writerows(sorted(verified.items())))
            return verified,""
        try:
            cached_dates=sorted(d for d in existing if str(a)<=d<=str(b))
            if b==end and cached_dates and cached_dates[0]<=str(a+timedelta(days=7)) and cached_dates[-1]>=str(trailing_date(end)-timedelta(days=4)):
                # A missing early block does not make the latest half-year a cold request.
                tail=trailing_date(end)
                out={d:existing[d] for d in cached_dates}
                out.update(reconcile_chart(root,chart_block(tail,b),tail,b))
            else:
                out=reconcile_chart(root,chart_block(a,b),a,b)
            if b<end:atomic_text(path,lambda f:csv.writer(f,lineterminator="\n").writerows(sorted(out.items())))
            # Persist completed slices independently, including an interrupted cold run's current tail.
            return out,""
        except Exception as e:
            try:
                # Some early chart-service years are unavailable despite complete native bars.
                # A historical half-year is entirely completed, so read its native H1 months.
                values,note=fetch_months(root,a,b)
                if not note.get("incomplete_history"):
                    if b<end:atomic_text(path,lambda f:csv.writer(f,lineterminator="\n").writerows(sorted(values.items())))
                    return values,""
                return values,f"{a}..{b}: {note.get('upstream_error')}"
            except Exception as alt:
                return {},f"{a}..{b}: chart {type(e).__name__}, native {str(alt)[:100]}"

    out={};errors=[]
    with ThreadPoolExecutor(2) as pool:
        for rows,error in pool.map(load,reversed(blocks)):
            out.update(rows)
            if error:errors.append(error)
    if not out:
        return fetch_months(root,start,end)
    # An isolated early month is useful as a private backfill checkpoint. Publishing it
    # ahead of a long gap would let a native-session horizon span multiple calendar years.
    # Only the contiguous, newest part enters the return calculation.
    dates=sorted(out)
    for left,right in reversed(list(zip(dates,dates[1:]))):
        if (date.fromisoformat(right)-date.fromisoformat(left)).days>21:
            out={d:v for d,v in out.items() if d>=right}
            errors.append("Earlier disjoint month(s) held in private source cache")
            break
    through=date.fromisoformat(max(out))
    return out,dict(incomplete_history=bool(errors),upstream_stale=(end-through).days>5,
                    upstream_error=" | ".join(errors[:2]),missing_source_blocks=len(errors),
                    history_note=("Early Dukascopy backfill incomplete; continuous observed dates from "+min(out))
                                 if errors else "")
