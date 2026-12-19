"""Point-in-time, premium-implied FX ATM volatility from public DTCC reports.

The deployed app imports the existing Hybrid parser for regulatory field aliases,
FX orientation, premium units, unadjusted Black-76 inversion and HTTP limits.
This adapter adds long expiries, prior-only forward matching and Asia NDO pooling.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import gzip
import hashlib
import io
import itertools
import json
import math
import os
from pathlib import Path
from statistics import median
import tempfile
import time
import zipfile

from hybrid import dtcc_tape as tape
from hybrid.dtcc_weekly import BASE, configure_pairs, spot_lookup
from hybrid.transport import SHARED, get_bytes

BUCKETS={5:(3,10),10:(11,18),21:(20,40),42:(41,74),63:(75,110),126:(160,200),252:(320,400)}
BY_DTE={day:tenor for tenor,(a,b) in BUCKETS.items() for day in range(a,b+1)}
ASIA=set('CNH CNY HKD IDR INR KRW MYR PHP SGD THB TWD'.split())
FIELDS=('symbol date available_date tenor iv n n_ndo n_forward days_used pool_sessions source_start '
        'source_end expiry_min expiry_max dte_median provider timing').split()
SOURCE='DTCC CFTC FX cumulative'
METHOD='Completed hourly spot; original UTC report; prior forwards or spot'
VERSION=1


def configure():
    symbols=configure_pairs()|{'USDHKD':'HKD=X','USDMYR':'MYR=X'}
    ccys={c for s in symbols for c in (s[:3],s[3:])}
    tape.INDEX_PAIR[frozenset(('USD','HKD'))]='USDHKD'
    for a,b in itertools.combinations(sorted(ccys),2):
        tape.INDEX_PAIR.setdefault(frozenset((a,b)),a+b)
    return symbols


@lru_cache(maxsize=1)
def _inverse_symbols():
    """Vol lists extra crosses where the shared parser defaults to alphabetical order."""
    from .sources import fx_universe
    listed=fx_universe()
    return {s[3:]+s[:3]:s for s in listed if s[3:]+s[:3] not in listed}


def routable(symbol, routes):
    """Match the direct and two-leg candidates in the shared completed-hour lookup."""
    legs=(symbol[:3],symbol[3:])
    return symbol in routes or ('USD' not in legs and all(c+'USD' in routes or 'USD'+c in routes for c in legs))


def parse_row(r,day,lookup,gaps=None):
    if r is None:raise tape.Rejected('malformed')
    if r['action'].upper() not in ('NEWT','NEW') or r['event'].upper() not in ('TRAD','TRADE'):
        raise tape.Rejected('not_original')
    ts=tape._ts(r['exec'])
    if ts.date().isoformat()!=day or r['id'].upper() in tape.MISSING:raise tape.Rejected('other_session_or_no_id')
    if (r['package'].upper() not in ('','N','NO','FALSE','0') or r['package_id'].upper() not in tape.MISSING
        or tape._package_value(r['pkg_price'],r['pkg_price_notation'])
        or tape._package_value(r['pkg_spread'],r['pkg_spread_notation'],spread=True)):
        raise tape.Rejected('package')
    typ=tape._family(r['product'],r['fisn'])
    if not typ:raise tape.Rejected('unsupported')
    if r['location'].upper()=='HK':
        for k in ('ccy1','ccy2','call_currency','put_currency','strike_pair','basis','underlier','premium_ccy'):
            r[k]=r[k].upper().replace('CNY','CNH')
    sym=tape._pair(r)
    if sym is None:raise tape.Rejected('no_pair')
    # Interpret raw spot, forwards, strike, side, notionals and premium in
    # one orientation. Do not relabel any already-inverted or cached IV.
    sym=_inverse_symbols().get(sym,sym)
    try:expiry=date.fromisoformat(r['expiry'][:10])
    except ValueError:raise tape.Rejected('expiry')
    days=(expiry-ts.date()).days
    is_forward=typ=='Forward'
    if is_forward and not 0<=days<=415:raise tape.Rejected('forward_tenor')
    if not is_forward:
        if days not in BY_DTE:raise tape.Rejected('tenor')
        if any(r[k].endswith('+') for k in ('n1','n2','call_amount','put_amount')):raise tape.Rejected('cap')
        style=r['style'].upper();first=r['exercise'][:10]
        if style not in ('EURO','EUROPEAN') and (style not in tape.MISSING or
                (first!=expiry.isoformat() and not (typ=='NDO' and not first))):
            raise tape.Rejected('style')
    matched=lookup(sym,ts)
    if not matched or not 0<=(ts-matched[1]).total_seconds()<=7200:
        if gaps is not None and not is_forward:gaps.add(f'{sym}/{BY_DTE[days]}')
        raise tape.Rejected('no_completed_spot')
    spot,_=matched
    if is_forward:
        if r['ex_rate'].replace(',','') in tape.UNAVAILABLE_EXCHANGE_RATES:raise tape.Rejected('forward_placeholder')
        f=tape._oriented(r,r['ex_rate'],r['basis'],sym,spot,True,None)
        return typ,sym,expiry.toordinal(),ts.timestamp(),f-spot
    basis=r['strike_pair'] if tape._two_ccys(r['strike_pair']) else r['basis']
    k=tape._oriented(r,r['strike'],basis,sym,spot,False,None)
    if abs(math.log(k/spot))>.10:raise tape.Rejected('moneyness')
    side=tape._side(r,sym)
    n=tape._notional(r,sym,k)
    _,_,premium=tape._premium(r,sym,spot,n)
    return typ,sym,expiry.toordinal(),ts.timestamp(),(k,spot,side,premium,days)


def extract_day(path,day,lookup):
    """Private [IV %, DTE, NDO, forward, signed delta]. Older days lack the final field."""
    fwds=defaultdict(list);options=[];seen=set();raw=0;gaps=set()
    dated=malformed=False
    for r in tape.report_rows(path):
        raw+=1
        try:
            if r is None:
                malformed=True
                continue
            if not dated and r['id'].upper() not in tape.MISSING and r['action'].upper() not in tape.MISSING:
                dated=tape._ts(r['exec']).date().isoformat()==day
            if r is not None and r['id'] in seen:continue
            typ,sym,e,ts,v=parse_row(r,day,lookup,gaps)
            seen.add(r['id'])
            if typ=='Forward':fwds[sym,e].append((ts,v))
            else:options.append((typ,sym,e,ts,v))
        except (tape.Rejected,OverflowError):continue
    for refs in fwds.values():refs.sort()
    accepted=defaultdict(list);wings=defaultdict(list)
    for typ,sym,e,ts,(k,spot,side,premium,days) in options:
        span=5 if days<=40 else 15
        points=[]
        for ex in range(e-span,e+span+1):
            refs=fwds.get((sym,ex))
            if refs:
                pos=bisect_right(refs,(ts,math.inf))
                points.extend(v for _,v in refs[:pos])
        use_forward=len(points)>=3
        f=spot+median(points) if use_forward else spot
        try:iv,delta=tape._invert(f,k,days,premium,side)
        except tape.Rejected:continue
        # Keep the ATM schema and population unchanged. Wings stay in the
        # encrypted cache and never enter the existing ATM or triangle jobs.
        if .35<=abs(delta)<=.65 or tape.wing_25(delta):
            book=accepted if .35<=abs(delta)<=.65 else wings
            book[sym].append([iv*100,days,int(typ=='NDO'),int(use_forward),delta])
    return dict(version=VERSION,date=day,raw=raw,atm=dict(accepted),wings=dict(wings),
                spot_gaps=sorted(gaps) if dated and not malformed else None)


def gzip_json(path,doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    with gzip.open(tmp,'wt') as f:json.dump(doc,f,separators=(',',':'),allow_nan=False)
    os.replace(tmp,path)


def read_json(path):
    with gzip.open(path,'rt') as f:return json.load(f)


def quote_rows(day,history,*,samples=None):
    date0=date.fromisoformat(day)
    for (sym,tenor),own in sorted(history[day].items()):
        used={day:own};pool_sessions=1
        thin=len(own)<3
        if thin:
            if not (set((sym[:3],sym[3:]))&ASIA) or not any(t[2] for t in own):continue
            for n_sessions in (3,5):
                labels=[day];prev=date0
                while len(labels)<n_sessions:
                    prev-=timedelta(days=1)
                    if prev.weekday()<5:labels.append(prev.isoformat())
                used={d:[t for t in history.get(d,{}).get((sym,tenor),[]) if t[2]] for d in labels}
                used={d:v for d,v in used.items() if v}
                if sum(map(len,used.values()))>=3:
                    pool_sessions=n_sessions;break
            else:continue
        trades=[(d,t) for d,rows in used.items() for t in rows]
        if samples is not None:samples[sym,tenor]=trades
        expiries=[date.fromisoformat(d)+timedelta(days=v[1]) for d,v in trades]
        yield dict(symbol=sym,date=day,available_date=(date0+timedelta(days=1)).isoformat(),tenor=tenor,
            iv=median(t[0] for _,t in trades),n=len(trades),n_ndo=sum(t[2] for _,t in trades),
            n_forward=sum(t[3] for _,t in trades),days_used=len(used),pool_sessions=pool_sessions,
            source_start=min(used),source_end=max(used),expiry_min=min(expiries).isoformat(),
            expiry_max=max(expiries).isoformat(),dte_median=median(t[1] for _,t in trades),provider=SOURCE,timing=METHOD)


def aggregate(cache,as_of):
    """Publish only real valuation dates, with the actual pool count and source span."""
    root=Path(cache)/'vol';days=root/'dtcc'/'days'
    start=(date.fromisoformat(as_of)-timedelta(days=731)).isoformat()
    out=root/'iv'/'fx_dtcc.csv';out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp')
    history={};n=0
    with tmp.open('w',newline='') as f:
        writer=csv.DictWriter(f,FIELDS,lineterminator='\n');writer.writeheader()
        for p in sorted(days.glob('*.json.gz')):
            label=p.name[:10]
            if label>as_of or label<start:continue
            doc=read_json(p)
            if doc['version']!=VERSION:continue
            cells=defaultdict(list)
            for s,vs in doc['atm'].items():
                for v in vs:cells[s,BY_DTE[v[1]]].append(v)
            history[label]=cells
            for r in quote_rows(label,history):writer.writerow(r);n+=1
            while len(history)>8:del history[min(history)]
    os.replace(tmp,out)
    return n


def load_bars(folder):
    values={}
    for p in Path(folder).glob('*.json.gz'):
        q=read_json(p)
        values[p.name.split('.')[0]]={int(k):v for k,v in q.items()}
    return values


_WORKER_LOOKUP=None


def init_worker(folder):
    global _WORKER_LOOKUP
    routes=configure()
    _WORKER_LOOKUP=spot_lookup({s:v for s,v in load_bars(folder).items() if s in routes})


def reprocess(args):
    path,day,dest=args
    try:
        with zipfile.ZipFile(path) as report:
            if report.namelist()!=[raw_name(day)[:-4]+'.csv']:
                raise ValueError('Unexpected DTCC report date or identity')
            # Keep the older IV parser's aliases and fallback paths. A zero
            # activity claim, however, requires an intact option schema.
            with report.open(report.namelist()[0]) as f, io.TextIOWrapper(f, encoding='utf-8-sig',newline='') as stream:
                header=Counter(map(tape._key,next(tape._strict_records(stream),None) or []))
                def has(k):
                    return sum(header[tape._key(a)] for a in tape.FIELDS[k])==1
                verified=(all(has(k) for k in ('id','action','exec','event','expiry','package','premium',
                                               'strike','premium_ccy','call_currency','put_currency','ex_rate')) and
                          (has('style') or has('exercise')) and (has('strike_pair') or has('basis')) and
                          (has('n1') and has('ccy1') or has('call_amount') and has('put_amount')))
        result=extract_day(path,day,_WORKER_LOOKUP)
        if not verified:result['spot_gaps']=None
        result['source_sha256']=hashlib.sha256(Path(path).read_bytes()).hexdigest()
        gzip_json(Path(dest),result)
        return day,result['raw'],sum(map(len,result['atm'].values())),None
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:
        return day,0,0,f'{type(exc).__name__}: {exc}'


def raw_name(day):
    return 'CFTC_CUMULATIVE_FOREX_'+day.replace('-','_')+'.zip'


def wing_replay(base, day):
    """Upgrade old ATM-only days separately. Never replace a good ATM receipt.

    Keep both groups from a single pass over the archive with the same spot
    history. Never splice off-centre trades onto an old or revised ATM mark.
    """
    name=day+'.json.gz'
    path=base/'days'/name
    return (path.is_file() and not (base/'wing_replay'/name).exists()
            and 'wings' not in read_json(path))


def replay(cache,archives,bars,as_of,workers=3,start=None):
    root=Path(cache)/'vol'/'dtcc'/'days';root.mkdir(parents=True,exist_ok=True)
    lower=start or (date.fromisoformat(as_of)-timedelta(days=731)).isoformat()
    paths=sorted(Path(archives).glob('CFTC_CUMULATIVE_FOREX_*.zip'),reverse=True)
    jobs=[]
    for p in paths:
        d=p.name[-14:-4].replace('_','-')
        if lower<=d<=as_of and date.fromisoformat(d).weekday()<5:
            target=root/(d+'.json.gz')
            if not target.exists():
                jobs.append((p,d,target))
            elif wing_replay(root.parent,d):
                jobs.append((p,d,root.parent/'wing_replay'/target.name))
    with ProcessPoolExecutor(workers,initializer=init_worker,initargs=(bars,)) as pool:
        for i,(day,n,kept,err) in enumerate(pool.map(reprocess,jobs,chunksize=1)):
            if err or i%20==0:print(day,n,kept,err or '',flush=True)
    return aggregate(cache,as_of)


def weekdays(as_of):
    end=date.fromisoformat(as_of)
    start=end-timedelta(days=730)
    return [(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)
            if (start+timedelta(days=i)).weekday()<5]


def read_state(path):
    try:return json.loads(path.read_text())
    except FileNotFoundError:return {}


def put_state(path,state):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(state,separators=(',',':')));os.replace(tmp,path)


def refresh_bars(folder,as_of,need_history):
    symbols=configure()
    folder.mkdir(parents=True,exist_ok=True)
    end=int(datetime.fromisoformat(as_of).replace(tzinfo=timezone.utc).timestamp())+86400
    def update(item):
        s,ticker=item;path=folder/(s+'.json.gz')
        previous=read_json(path) if path.is_file() else {}
        period='730d' if need_history or not previous else '1mo'
        for symbol in dict.fromkeys([ticker,s+'=X']):
            try:
                url=f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=60m&range={period}'
                chart=json.loads(get_bytes(url,timeout=16))['chart']['result'][0]
                if chart['meta']['symbol']!=symbol or chart['meta']['dataGranularity'] not in ('60m','1h'):
                    raise ValueError('symbol or interval')
                updates={str(int(ts)+3600):v for ts,v in zip(chart['timestamp'],
                         chart['indicators']['quote'][0]['close'],strict=True)
                         if v is not None and math.isfinite(v) and v>0 and int(ts)+3600<=end}
                if not updates:raise ValueError('no completed bars')
                merged=previous|updates
                cutoff=end-735*86400
                gzip_json(path,{k:v for k,v in merged.items() if int(k)>=cutoff})
                return s,None
            except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError) as e:
                error=type(e).__name__
        return s,error
    with ThreadPoolExecutor(2) as p:return {s:err for s,err in p.map(update,symbols.items()) if err}


def status_snapshot(cache,dates,rows,processed,errors,elapsed,partial):
    root=Path(cache)/'vol'/'dtcc'/'days'
    found=[d for d in dates if (root/(d+'.json.gz')).is_file()]
    valid=[d for d in found if d not in partial]
    # Source records are private. Public status contains only dates and aggregate counts.
    empty=sum(not read_json(root/(d+'.json.gz'))['atm'] for d in valid)
    return dict(source_days=len(valid),expected_days=len(dates),remaining_backfill=len(dates)-len(valid),
                first_report=valid[0] if valid else None,last_report=valid[-1] if valid else None,
                rows=rows,complete=len(valid)==len(dates) and not errors,
                refreshed=processed,errors=errors,elapsed_s=round(elapsed,3),empty_reports=empty)


def refresh(cache,as_of,budget=210,workers=2,*,force=False):
    """Resume a private two-year backfill; refresh the latest week before older missing files."""
    started=time.monotonic()
    cache=Path(cache);base=cache/'vol'/'dtcc';days=base/'days';bars=base/'bars'
    days.mkdir(parents=True,exist_ok=True);state_path=base/'state.json'
    state=read_state(state_path);dates=weekdays(as_of)
    previous_output=cache/'vol'/'iv'/'fx_dtcc.csv'
    attempted=state.get('attempted',{});partial=set(state.get('partial',[]))
    missing=[d for d in dates if not (days/(d+'.json.gz')).is_file() or d in partial]
    recent=dates[-5:];week=date.fromisoformat(as_of).isocalendar()[:2]
    latest_due=force or state.get('week')!=list(week)
    if state.get('attempt_as_of')==as_of and time.time()-state.get('attempt_time',0)<3600:
        latest_due=False
    pending=(recent[::-1] if latest_due else [])+sorted(missing,key=lambda d:(attempted.get(d,0),-date.fromisoformat(d).toordinal()))
    jobs=list(dict.fromkeys(pending))[:28]
    # Piggyback on scheduled work only, after all normal refreshes. Use spare
    # slots in the same time and request budget. A failed upgrade must not
    # affect core coverage, retry order, weekly verification or ATM history.
    wing_attempts=state.get('wing_attempts',{})
    upgrades=set()
    if jobs and len(jobs)<28:
        for d in sorted(reversed(dates),key=lambda x:wing_attempts.get(x,0)):
            if d not in jobs and d not in partial and wing_replay(base,d):
                jobs.append(d);upgrades.add(d)
                if len(jobs)==28:break
    processed=0;errors={} if jobs else dict(state.get('errors',{}));old_deadline=SHARED.deadline
    if jobs:
        deadline=started+max(1,budget)
        SHARED.deadline=min(deadline,old_deadline) if old_deadline is not None else deadline
        try:
            refresh_quotes=(latest_due or max(jobs)>state.get('bars_through','')
                            or not (bars/'EURUSD.json.gz').exists())
            if refresh_quotes:
                failures=refresh_bars(bars,as_of,not (bars/'EURUSD.json.gz').exists())
                errors.update({'bars '+s:e for s,e in failures.items()})
                if not failures:state['bars_through']=as_of
            else:
                failures=state.get('bar_errors',{})
                errors.update({'bars '+s:e for s,e in failures.items()})
            state['bar_errors']=failures
            with tempfile.TemporaryDirectory() as tmp:
                def load(d):
                    try:
                        if time.monotonic()>=deadline:raise TimeoutError('budget')
                        p=Path(tmp)/raw_name(d);p.write_bytes(get_bytes(BASE+p.name,timeout=24))
                        return p,d,Path(tmp)/(d+'.json.gz')
                    except Exception as exc:return None,d,type(exc).__name__
                with ThreadPoolExecutor(2) as download, ProcessPoolExecutor(max(1,workers),
                        initializer=init_worker,initargs=(bars,)) as parse:
                    # Small batches bound CPU overrun and preserve each successfully completed day.
                    for off in range(0,len(jobs),max(1,workers)*2):
                        if time.monotonic()>=deadline:break
                        sources=[]
                        for p,d,dest in download.map(load,jobs[off:off+max(1,workers)*2]):
                            (wing_attempts if d in upgrades else attempted)[d]=int(time.time())
                            if p is not None:sources.append((p,d,dest))
                            elif d not in upgrades:errors[d]=dest
                        for (p,d,dest),(_,_,_,err) in zip(sources,parse.map(reprocess,sources),strict=True):
                            target=days/(d+'.json.gz')
                            if d in upgrades:
                                if not err and not failures and read_json(dest).get('spot_gaps') is not None:
                                    replay_dir=base/'wing_replay'
                                    replay_dir.mkdir(exist_ok=True)
                                    os.replace(dest,replay_dir/target.name)
                                continue
                            if err:errors[d]=err;continue
                            if failures:
                                # Record genuine observed marks on first acquisition, but retry the
                                # report with all hourly feeds. An intact previous day wins on outage.
                                if not target.exists():
                                    os.replace(dest,target);partial.add(d)
                                continue
                            os.replace(dest,target);partial.discard(d);processed+=1
            if latest_due and not errors and all((days/(d+'.json.gz')).is_file() and d not in partial for d in recent):
                state['week']=list(week)
            state.update(attempt_as_of=as_of,attempt_time=int(time.time()))
        finally:SHARED.deadline=old_deadline
    if jobs or not previous_output.exists() or state.get('as_of')!=as_of:
        rows=aggregate(cache,as_of)
    else:rows=int(state.get('rows',0))
    state.update(as_of=as_of,rows=rows,partial=sorted(partial.intersection(dates)),
                 wing_attempts={d:v for d,v in wing_attempts.items() if d in dates},
                 attempted={d:v for d,v in attempted.items() if d in dates},errors=errors)
    put_state(state_path,state)
    result=status_snapshot(cache,dates,rows,processed,len(errors),time.monotonic()-started,partial)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True);p.add_argument('--as-of',required=True)
    p.add_argument('--budget',type=int,default=210);p.add_argument('--workers',type=int,default=2)
    p.add_argument('--archives',type=Path);p.add_argument('--hourly',type=Path)
    args=p.parse_args()
    if bool(args.archives)!=bool(args.hourly):p.error('--archives and --hourly must be provided together')
    if args.archives:
        print(json.dumps({'rows':replay(args.cache,args.archives,args.hourly,args.as_of,args.workers)}))
    else:print(json.dumps(refresh(args.cache,args.as_of,args.budget,args.workers),sort_keys=True))
