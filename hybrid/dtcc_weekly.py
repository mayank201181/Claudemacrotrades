"""Refresh dated, derived ATM marks from the public DTCC CFTC FX cumulative files."""
from __future__ import annotations
import argparse
import bisect
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import io
import itertools
import json
import math
from pathlib import Path
from statistics import median
import tempfile
import time

from . import dtcc_tape as tape
from .transport import SHARED, get_bytes

A2_SYMBOLS = {p: (p[3:] if p.startswith('USD') else p) + '=X' for p in tape.PAIRS}
BASE = 'https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/'
FIELDS = ['date','expiry','pair','iv','n','mad','spot_fallback','value_date','forward_ratio','forward_n','timing']
PACKAGE = Path(__file__).resolve().parent


def configure_pairs():
    with (PACKAGE/'original_catalog.csv').open() as f:
        fx = [r['id'] for r in csv.DictReader(f) if r['asset_class']=='fx' and len(r['id'])==6]
    listed = list(dict.fromkeys(list(A2_SYMBOLS)+fx+['USDCNY','USDHUF']))
    currencies = sorted({s[:3] for s in listed}|{s[3:] for s in listed})
    for s in listed:
        tape.INDEX_PAIR[frozenset([s[:3],s[3:]])] = s
    for u,v in itertools.combinations(currencies,2):
        tape.INDEX_PAIR.setdefault(frozenset([u,v]),u+v)
    return {s:(s[3:] if s.startswith('USD') else s)+'=X' for s in listed if 'USD' in (s[:3],s[3:])} | {p:A2_SYMBOLS[p] for p in ('EURJPY','AUDJPY','EURGBP')} | {'USDZAR':'USDZAR=X'}


def save_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(obj,sort_keys=True,separators=(',',':')));temp.replace(path)


def get_bars(item, start, end):
    pair,ticker=item
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=60m&period1={start}&period2={end}'
    raw=json.loads(get_bytes(url,timeout=14))['chart']['result'][0]
    if raw['meta']['symbol']!=ticker or raw['meta']['dataGranularity'] not in ('60m','1h'):
        raise ValueError('Yahoo symbol or interval differs')
    closes=raw['indicators']['quote'][0]['close']
    bars={int(ts)+3600:float(v) for ts,v in zip(raw['timestamp'],closes,strict=True) if v is not None and math.isfinite(v) and v>0 and int(ts)+3600<=end}
    if not bars:raise ValueError('no hourly observations')
    return pair,bars


def spot_lookup(bars):
    """Prefer original hourly quote; otherwise cross simultaneous hourly USD fixes."""
    clocks={s:sorted(h) for s,h in bars.items()}
    def single(s,ts):
        if s not in bars:return None
        i=bisect.bisect_right(clocks[s],ts)-1
        if i<0 or ts-clocks[s][i]>7200:return None
        k=clocks[s][i];return bars[s][k],k
    def usd(c,ts):
        if c=='USD':return None
        x=single(c+'USD',ts)
        if x:return x
        x=single('USD'+c,ts)
        return (1/x[0],x[1]) if x else None
    def lookup(s,when):
        ts=when.timestamp();x=single(s,ts)
        if x is None and s[:3]!='USD' and s[3:]!='USD':
            a,b=usd(s[:3],ts),usd(s[3:],ts)
            if a and b and a[1]==b[1]:x=(a[0]/b[0],a[1])
        return (x[0],datetime.fromtimestamp(x[1],timezone.utc)) if x else None
    return lookup


def read_marks(path):
    if not path.exists():return {}
    with path.open() as f:
        return {(r['date'],r['expiry'],r['pair']):r for r in csv.DictReader(f)}


def save_marks(path,marks):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    with temp.open('w',newline='') as f:
        writer=csv.DictWriter(f,FIELDS,lineterminator='\n');writer.writeheader();writer.writerows(marks[k] for k in sorted(marks))
    temp.replace(path)


def atm_mark(key, trades):
    if len(trades)<3:return None
    iv=median(t['iv'] for t in trades)
    day,expiry,pair=key
    terms={t.get('value_date','') for t in trades}
    value_date=next(iter(terms)) if len(terms)==1 and '' not in terms else ''
    ratios=[t['exact_ratio'] for t in trades if value_date and t.get('exact_ratio') is not None]
    # The archive forward references at that exact settlement must contain >=3 independent trades.
    ratio=median(ratios) if len(ratios)==len(trades) else ''
    return dict(date=day,expiry=expiry,pair=pair,iv=iv,n=len(trades),
                mad=median(abs(t['iv']-iv) for t in trades),spot_fallback=sum(t['fwd_flag']=='spot' for t in trades),
                value_date=value_date,forward_ratio=ratio,forward_n=min((t.get('exact_n',0) for t in trades),default=0) if ratio else 0,
                timing='completed_hour')


def refresh(cache,as_of,force=False,days=16,seconds=210,archives=None,bars_file=None):
    root=Path(cache)/'dtcc';root.mkdir(parents=True,exist_ok=True)
    state_path=root/'state.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    end=date.fromisoformat(as_of); week=end.isocalendar()[:2]
    if not force and state.get('week')==list(week) and state.get('complete'):
        return state
    if not force and state.get('attempt_as_of')==as_of:
        return state
    deadline=time.monotonic()+seconds
    old_deadline=SHARED.deadline
    SHARED.deadline=min(deadline,old_deadline) if old_deadline else deadline
    errors=[]; files=0; total=0; accepted={}; submitted=0
    symbols=configure_pairs()
    start=end-timedelta(days=days-1)
    labels=[start+timedelta(days=i) for i in range(days) if (start+timedelta(days=i)).weekday()<5]
    try:
        if bars_file and Path(bars_file).exists():
            with gzip.open(bars_file,'rt') as f:bars={s:{int(k):v for k,v in h.items()} for s,h in json.load(f).items()}
            errors.extend('hourly '+s+' missing' for s in sorted(symbols.keys()-bars.keys()))
        else:
            bars={}
            start_epoch=int(datetime.combine(start-timedelta(days=1),datetime.min.time(),timezone.utc).timestamp())
            end_epoch=int(datetime.combine(end+timedelta(days=1),datetime.min.time(),timezone.utc).timestamp())
            def one(item):
                try:return get_bars(item,start_epoch,end_epoch)
                except (KeyError,ValueError,IndexError,TypeError):
                    try:
                        # A transient incomplete chart can have HTTP 200.
                        alt=item[0]+'=X' if item[0].startswith('USD') else item[1]
                        return get_bars((item[0],alt),start_epoch,end_epoch)
                    except Exception as e:return item[0],type(e).__name__
                except Exception as e:return item[0],type(e).__name__
            with ThreadPoolExecutor(2) as pool:
                for s,result in pool.map(one,symbols.items()):
                    if isinstance(result,dict):bars[s]=result
                    else:errors.append('hourly '+s+' '+result)
            if bars_file:
                with gzip.open(bars_file,'wt') as f:json.dump(bars,f)
        lookup=spot_lookup(bars)
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(archives or tmp)
            def archive(d):
                name='CFTC_CUMULATIVE_FOREX_'+d.strftime('%Y_%m_%d')+'.zip';p=dest/name
                try:
                    if not p.exists():p.write_bytes(get_bytes(BASE+name,timeout=25))
                    return d,p
                except Exception as e:return d,type(e).__name__
            with ThreadPoolExecutor(2) as pool:
                for day,p in pool.map(archive,labels):
                    if not isinstance(p,Path):
                        errors.append('archive '+str(day)+' '+p);continue
                    try:
                        items,_,rows=tape.process_zip(p,lookup)
                        files+=1;total+=rows
                        for t in items:
                            if t['date_utc']==day.isoformat() and .35<=abs(t['delta'])<=.65:
                                submitted+=1
                                accepted.setdefault(t['dissemination_id'],t)
                    except Exception as e:errors.append('parse '+str(day)+' '+type(e).__name__)
    finally:
        SHARED.deadline=old_deadline
    groups=defaultdict(list)
    for t in accepted.values():groups[t['date_utc'],t['expiry'],t['pair']].append(t)
    incoming={k:r for k,g in groups.items() if (r:=atm_mark(k,g))}
    marks=read_marks(root/'marks.csv')
    # Only an entirely re-read batch can withdraw an older three-print median.
    if files==len(labels) and not errors:
        refreshed={d.isoformat() for d in labels}
        marks={k:r for k,r in marks.items() if k[0] not in refreshed}
    marks.update(incoming)
    save_marks(root/'marks.csv',marks)
    state=dict(week=list(week),attempt_as_of=as_of,complete=files==len(labels) and not errors,
               published_files=files,requested_files=len(labels),source_rows=total,covered_days=[d.isoformat() for d in labels],
               atm_trades=len(accepted),new_marks=len(incoming),hourly_pairs=len(bars),errors=errors)
    save_json(state_path,state)
    return state


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True);p.add_argument('--as-of',required=True)
    p.add_argument('--force',action='store_true');p.add_argument('--seconds',type=int,default=210)
    args=p.parse_args()
    print(json.dumps(refresh(args.cache,args.as_of,args.force,seconds=args.seconds)))
