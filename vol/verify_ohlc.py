"""Independent public H1 re-read versus stored native ranges, aligned to the recorded session."""
from __future__ import annotations
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
from statistics import median
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from hybrid.transport import get_bytes
from hybrid import duka_guard

SYMBOLS=("EURUSD","USDJPY","AUDUSD")

def compare(cache,as_of,fetch=get_bytes):
    result=[]
    end=datetime.combine(as_of+timedelta(days=1),time(),timezone.utc)
    for symbol in SYMBOLS:
        meta = Path(cache) / "metadata" / (symbol + ".json")
        uses_ny = meta.is_file() and json.loads(meta.read_text()).get("fx_history") == "ny17-v1"
        zone = ZoneInfo("America/New_York") if uses_ny else timezone.utc
        q=urlencode(dict(path="chart/json3",instrument=symbol[:3]+"/"+symbol[3:],offer_side="BID",interval="1HOUR",
            time_direction="P",last_update=int(end.timestamp()*1000),limit=5000,splits="true",stocks="true",jsonp="hourcheck"))
        url="https://freeserv.dukascopy.com/2.0/index.php?"+q
        script=fetch(url,headers={"Referer":"https://freeserv.dukascopy.com/"},timeout=25).decode().strip()
        if not script.startswith("hourcheck(") or not script.endswith(");"):raise ValueError("Unexpected H1 response")
        byday=defaultdict(dict)
        for tick in duka_guard.chart(symbol, json.loads(script[len("hourcheck("):-2])):
            if not tick:continue
            stamp,op,hi,lo,cl,volume=tick;t=datetime.fromtimestamp(stamp/1000,timezone.utc)
            local = t.astimezone(zone)
            session = (local + timedelta(hours=7)).date() if uses_ny else local.date()
            if volume>0 and 0<lo<=min(op,cl)<=max(op,cl)<=hi and session.weekday() in (1,2,3) and t.minute==0:
                byday[session][local.hour]=(hi,lo,cl)
        session_name = "17:00 New York" if uses_ny else "UTC"
        previous=None;samples=[]
        with (Path(cache)/"ohlc"/(symbol+".csv")).open() as f:
            for row in csv.DictReader(f):
                day=date.fromisoformat(row["date"])
                hours=byday.get(day,{})
                if previous and set(hours)==set(range(24)) and row["high"] and row["low"] and day<=as_of:
                    h=max(x[0] for x in hours.values());l=min(x[1] for x in hours.values())
                    dh,dl=float(row['high']),float(row['low'])
                    samples.append((day,(dh-dl-(h-l))/previous*100,(dh-h)/previous*100,(dl-l)/previous*100))
                previous=float(row["close"])
        if not samples:raise ValueError(f"No synchronized H1/D1 range for {symbol}")
        signed=[r[1] for r in samples];absolute=[abs(v) for v in signed]
        for measure,observed in [('matched_sessions',len(samples)),('signed_median_range_gap_pct_of_prior_spot',median(signed)),
                    ('absolute_median_range_gap_pct_of_prior_spot',median(absolute)),
                    ('absolute_median_high_gap_pct_of_prior_spot',median(abs(r[2]) for r in samples)),
                    ('absolute_median_low_gap_pct_of_prior_spot',median(abs(r[3]) for r in samples)),
                    ('maximum_absolute_range_gap_pct_of_prior_spot',max(absolute))]:
            condition=len(samples)>=30 and median(absolute)<0.05
            result.append(dict(component="Dukascopy daily/hourly",cell=symbol,measure=measure,observed=observed,
                n=len(samples),first=str(samples[0][0]),last=str(samples[-1][0]),status="PASS" if condition else "FAIL",
                threshold="n>=30 and median absolute same-day range gap <0.05% of prior spot",
                evidence=f"Native D1 cache vs independently fetched H1 BID candles, Tue–Thu sessions with 24 distinct hours on the {session_name} cut. Range gap is in percent of the prior close.",
                source=url))
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cache",type=Path,required=True);p.add_argument("--as-of",type=date.fromisoformat,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();out=compare(a.cache,a.as_of)
    with a.output.open("w",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=out[0],lineterminator="\n");wr.writeheader();wr.writerows(out)
    print([(r['cell'],r['n'],r['observed']) for r in out if r['measure']=='absolute_median_range_gap_pct_of_prior_spot'])
    return int(any(r['status']!='PASS' for r in out))
if __name__=="__main__":raise SystemExit(main())
