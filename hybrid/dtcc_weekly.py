"""Refresh dated, derived ATM marks from the public DTCC CFTC FX cumulative files."""
from __future__ import annotations
import argparse
import bisect
from collections import defaultdict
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
import zipfile

from . import dtcc_tape as tape
from .transport import SHARED, get_bytes

A2_SYMBOLS = {p: (p[3:] if p.startswith('USD') else p) + '=X' for p in tape.PAIRS}
BASE = 'https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/'
S3_BASE = 'https://kgc0418-tdw-data-0.s3.amazonaws.com/cftc/eod/'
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


def report_days(state, end, days, force):
    """Sweep the correction window weekly; between sweeps read new and unverified reports."""
    start = end - timedelta(days=days - 1)
    pending = set()
    same_week = state.get('week') == list(end.isocalendar()[:2])
    resumable = state.get('complete') or 'pending_days' in state
    if same_week and resumable and state['attempt_as_of'] <= end.isoformat() and not force:
        last = date.fromisoformat(state['attempt_as_of'])
        start = last + timedelta(days=1)
        pending = {date.fromisoformat(day) for day in state.get('pending_days', []) if day <= end.isoformat()}
    pending.update(start + timedelta(days=i) for i in range((end - start).days + 1)
                   if (start + timedelta(days=i)).weekday() < 5)
    return sorted(pending)


def fetch_report(day, dest):
    name = f'CFTC_CUMULATIVE_FOREX_{day:%Y_%m_%d}.zip'
    path = dest / name

    def validate(blob):
        with zipfile.ZipFile(blob) as archive:
            if archive.namelist() != [name[:-4] + '.csv'] or archive.testzip() is not None:
                raise ValueError('Invalid DTCC daily report member or checksum')

    if path.is_file():
        validate(path)
        return path, 'private-replay'
    for provider, base in [('DTCC PPD', BASE), ('DTCC public S3', S3_BASE)]:
        try:
            payload = get_bytes(base + name, timeout=25)
            validate(io.BytesIO(payload))
        except (OSError, RuntimeError, ValueError, zipfile.BadZipFile):
            if base == S3_BASE:
                raise
            continue
        path.write_bytes(payload)
        return path, provider


def refresh(cache,as_of,force=False,days=16,seconds=210,archives=None,bars_file=None):
    root=Path(cache)/'dtcc';root.mkdir(parents=True,exist_ok=True)
    state_path=root/'state.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    end=date.fromisoformat(as_of); week=end.isocalendar()[:2]
    labels = report_days(state, end, days, force)
    if not labels:
        return state
    # Legacy complete batches verified every requested report. Earlier partial
    # batches have no per-file receipt and cannot withdraw a seed mark.
    previously_verified = state.get('verified_days', state.get('covered_days', []) if state.get('complete') else [])
    verified = set(previously_verified)
    deadline=time.monotonic()+seconds
    old_deadline=SHARED.deadline
    SHARED.deadline=min(deadline,old_deadline) if old_deadline else deadline
    errors=[]; files=0; total=0; accepted={}
    refreshed = set()
    sources = {}
    unchecked = {}
    withdrawal_gaps = state.get('withdrawal_gaps', {}).copy()
    symbols=configure_pairs()
    start=labels[0]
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
            downloaded_all_pairs = not errors
            def archive(day):
                try:
                    path, source = fetch_report(day, dest)
                    return day.isoformat(), path, source
                except Exception as exc:
                    return day.isoformat(), None, type(exc).__name__

            with ThreadPoolExecutor(2) as pool:
                for day, path, source in pool.map(archive, labels):
                    if path is None:
                        errors.append(f'archive {day} {source}')
                        continue
                    try:
                        missing_pairs = set()
                        def checked_spot(pair, when):
                            match = lookup(pair, when)
                            if match is None and when.date().isoformat() == day:
                                missing_pairs.add(pair)
                            return match
                        items, _, rows = tape.process_zip(path, checked_spot)
                        files += 1
                        total += rows
                        sources[day] = source
                        unchecked[day] = missing_pairs
                        for trade in items:
                            if trade['date_utc'] == day and .35 <= abs(trade['delta']) <= .65:
                                accepted.setdefault(trade['dissemination_id'], trade)
                        # A response carrying only earlier hours cannot establish
                        # withdrawals on this report date. Its qualified groups (if
                        # any) still have completed spot observations of their own.
                        midnight = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())
                        missing_hours = []
                        for symbol in symbols:
                            dated = [stamp for stamp in bars.get(symbol, ()) if midnight <= stamp < midnight + 86400]
                            # A single completed quote plus its two-hour lookup
                            # tolerance cannot evidence a day that has unmatched
                            # trades in this pair outside that window.
                            if not dated or (symbol in missing_pairs and len(dated) == 1):
                                missing_hours.append(symbol)
                        if downloaded_all_pairs and not missing_hours:
                            refreshed.add(day)
                            # A newly missing quote cannot resurrect a seed
                            # previously withdrawn using complete observations.
                            gaps = missing_pairs
                            if day in verified:
                                gaps = gaps.intersection(withdrawal_gaps.get(day, ()))
                            if gaps:
                                withdrawal_gaps[day] = sorted(gaps)
                            else:
                                withdrawal_gaps.pop(day, None)
                        elif missing_hours:
                            errors.append(f'insufficient dated hourly input {day} ' + ','.join(sorted(missing_hours)))
                    except Exception as exc:
                        errors.append(f'parse {day} {type(exc).__name__}')
    finally:
        SHARED.deadline=old_deadline
    groups=defaultdict(list)
    for t in accepted.values():groups[t['date_utc'],t['expiry'],t['pair']].append(t)
    incoming={k:r for k,g in groups.items() if (r:=atm_mark(k,g))}
    marks=read_marks(root/'marks.csv')
    # A fully parsed daily cumulative report plus its spot inputs is sufficient
    # to replace that day. Failed dates retain their last authenticated marks.
    marks = {k:r for k,r in marks.items() if k[0] not in refreshed or k[2] in unchecked[k[0]]}
    for key, mark in incoming.items():
        if key in marks and key[2] in unchecked[key[0]]:
            continue
        marks[key] = mark
    save_marks(root/'marks.csv',marks)
    requested = [d.isoformat() for d in labels]
    pending = sorted(set(requested) - refreshed)
    verified.update(refreshed)
    state=dict(week=list(week),attempt_as_of=as_of,complete=not pending,
               published_files=files,requested_files=len(labels),source_rows=total,covered_days=requested,
               pending_days=pending,verified_days=sorted(verified),withdrawal_gaps=withdrawal_gaps,report_sources=sources,
               atm_trades=len(accepted),new_marks=len(incoming),hourly_pairs=len(bars),errors=errors)
    save_json(state_path,state)
    return state


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True);p.add_argument('--as-of',required=True)
    p.add_argument('--force',action='store_true');p.add_argument('--seconds',type=int,default=210)
    args=p.parse_args()
    print(json.dumps(refresh(args.cache,args.as_of,args.force,seconds=args.seconds)))
