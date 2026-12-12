"""Premium-implied Gaussian FX joint probabilities at the Evolving barriers."""
from __future__ import annotations
import csv
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
import itertools
import json
import math
from pathlib import Path

from scipy.integrate import quad
from scipy.special import ndtr

from .dtcc_weekly import PACKAGE, read_marks
from .scanner import load_shard

TENORS={21:(20,40,30),63:(75,110,91),126:(160,200,182)}
MAX_AGE=14
EPOCH=date(1970,1,1)
NUMS=('amove bmove age_days iv_a iv_b iv_cross n_a n_b n_cross rho t_years implied_joint '
      'forward_joint forward_ratio_a forward_ratio_b realised_full realised_2y realised_1y '
      'gap_full gap_2y gap_1y').split()
TEXTS='quote_date expiry cross bdir realised_end value_date spot_timing'.split()


def uniform_symbol(s):
    return frozenset((s[:3],s[3:]))


def triangle_rho(a,b,v_a,v_b,v_cross):
    if not a or not b or 'USD' not in uniform_symbol(a)&uniform_symbol(b) or uniform_symbol(a)==uniform_symbol(b):
        raise ValueError('Two distinct USD exchange rates required')
    if not all(math.isfinite(v) and v>0 for v in (v_a,v_b,v_cross)):
        raise ValueError('Three positive finite vols required')
    sign=1 if (a.startswith('USD')==b.startswith('USD')) else -1
    r=sign*(v_a*v_a+v_b*v_b-v_cross*v_cross)/(2*v_a*v_b)
    if abs(r)>1+1e-12:raise ValueError('Vol triangle violates variance bounds')
    return max(-1.,min(1.,r))


def bivariate(x,y,rho):
    if rho>=1.-1e-13:return float(ndtr(min(x,y)))
    if rho<=-1.+1e-13:return max(0.,float(ndtr(x)-ndtr(-y)))
    den=math.sqrt(1-rho*rho)
    joint=quad(lambda z:math.exp(-.5*z*z)/math.sqrt(2*math.pi)*ndtr((y-rho*z)/den),
               -math.inf,x,epsabs=2e-12,epsrel=3e-11,limit=170)[0]
    return min(1.,max(0.,joint))


def joint(a_side,b_side,a_move,b_move,v_a,v_b,rho,time,forward_a=1.,forward_b=1.):
    def bound(side,move,vol,ratio):
        sign=1 if side=='up' else -1
        if side not in ('up','down') or move<0 or not 1+sign*move/100>0 or ratio<=0 or time<=0:
            raise ValueError('Invalid return barrier, forward or expiry')
        scale=vol*math.sqrt(time)
        return -sign*(math.log1p(sign*move/100)-math.log(ratio)+.5*scale*scale)/scale,sign
    x,sa=bound(a_side,a_move,v_a,forward_a);y,sb=bound(b_side,b_move,v_b,forward_b)
    return bivariate(x,y,sa*sb*rho)


def index_marks(records,as_of):
    by_pair=defaultdict(dict)
    for (day,exp,sym),r in records.items():
        if day<=as_of and int(r['n'])>=3:
            by_pair[uniform_symbol(sym)][day,exp]=r
    return by_pair


def pick(a,b,tenor,marks,as_of):
    ccy_a=next(iter(uniform_symbol(a)-{'USD'}));ccy_b=next(iter(uniform_symbol(b)-{'USD'}))
    legs=[marks.get(k,{}) for k in (uniform_symbol(a),uniform_symbol(b),frozenset((ccy_a,ccy_b)))]
    if not all(legs):
        return None,'Insufficient reported ATM prints for '+('/'.join((ccy_a,ccy_b)) if not legs[2] else 'a USD leg')
    lo,hi,target=TENORS[tenor]
    options=[]
    for day,expiry in legs[0].keys() & legs[1].keys() & legs[2].keys():
        t=(date.fromisoformat(expiry)-date.fromisoformat(day)).days
        if lo<=t<=hi:
            rows=[series[day,expiry] for series in legs]
            options.append(((-date.fromisoformat(day).toordinal(),abs(t-target),-min(int(r['n']) for r in rows),expiry),t,rows))
    if not options:
        return None,'No three ATM medians share a trade session and exact expiry in this tenor'
    last_invalid=False;legacy_recent=False
    for _,t,rows in sorted(options,key=lambda o:o[0]):
        timing={r.get('timing') or 'a2_containing_hour' for r in rows}
        if len(timing)>1:continue
        source_timing=next(iter(timing));age=(date.fromisoformat(as_of)-date.fromisoformat(rows[0]['date'])).days
        if source_timing!='completed_hour' and age<=MAX_AGE:
            legacy_recent=True;continue
        v=[float(r['iv']) for r in rows]
        try:rho=triangle_rho(a,b,*v)
        except ValueError:
            last_invalid=True;continue
        arow,brow,crow=rows
        day,exp=arow['date'],arow['expiry']
        values=dict(quote_date=day,expiry=exp,cross=crow['pair'],age_days=(date.fromisoformat(as_of)-date.fromisoformat(day)).days,
                    iv_a=v[0],iv_b=v[1],iv_cross=v[2],n_a=int(arow['n']),n_b=int(brow['n']),n_cross=int(crow['n']),
                    rho=rho,t_years=t/365,spot_timing=source_timing)
        value_dates={r.get('value_date') for r in rows}
        if len(value_dates)==1 and all(value_dates) and all(r.get('forward_ratio') for r in (arow,brow)):
            values['value_date']=arow['value_date']
            for key,sym,r in [('forward_ratio_a',a,arow),('forward_ratio_b',b,brow)]:
                f=float(r['forward_ratio'])
                values[key]=f if sym==r['pair'] else 1/f
        return values,'Skipped more recent inadmissible variance triangle' if last_invalid else ''
    if legacy_recent:return None,'No eligible completed-hour same-session triangle; legacy intrahour marks excluded'
    return None,'No dated, consistent-timing triangle within variance bounds'


def realised_grid(root,a,adir):
    path=root/'evolving'/f'{a}_{adir}.json'; cases={}
    if not path.exists():return cases
    h,rows=load_shard(path)
    for r in rows:
        cohort=h['cohorts'][r['si']].lower()
        if cohort not in ('full','2y','1y'):continue
        t=h['tenors'][r['ti']]
        if t not in TENORS:continue
        sym=h['candidates'][r['ci']]
        case=cases.setdefault((sym,t),{})
        status = h['candidate_status'][r['ci']]['status']
        if status != 'current' or r.get('stale') or r.get('end') is None:
            case['_realised_stale'] = True
        if cohort=='full':
            case.update(amove=h['anchor_move'],bmove=r['move'],bdir='up' if r['side']==1 else 'down',
                        realised_end=(EPOCH+timedelta(days=r['end'])).isoformat() if r['end'] is not None else None)
        case['realised_'+cohort]=r['j']/r['n'] if r['n'] else None
    return cases


def rank(rows,abs_gap=False):
    valid=(r for r in rows if r['status']=='ok' and r['gap_full'] is not None)
    return sorted(valid,key=lambda r:(-abs(r['gap_full']) if abs_gap else -r['gap_full'],r['a'],r['adir'],r['b'],r['tenor']))


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,allow_nan=False,separators=(',',':'))+'\n')


def build(as_of,stage,cache,previous=None,mechanical=None):
    stage,cache=Path(stage),Path(cache);mech=mechanical or {}
    records=read_marks(PACKAGE/'dtcc_seed.csv')
    if previous:
        for old in sorted((Path(previous)/'implied').glob('*_up.json')):
            # Rehydrate only dated market-vol summaries when a private cache was lost.
            h=json.loads(old.read_text())
            if h.get('as_of','')>as_of:continue
            for row in h.get('rows',[]):
                if not row.get('quote_date') or not row.get('spot_timing'):continue
                for sym,iv,n,fr in ((row['a'],row['iv_a'],row['n_a'],row['forward_ratio_a']),
                                    (row['b'],row['iv_b'],row['n_b'],row['forward_ratio_b']),
                                    (row['cross'],row['iv_cross'],row['n_cross'],None)):
                    k=row['quote_date'],row['expiry'],sym
                    if k not in records or fr:
                        records[k]=dict(date=k[0],expiry=k[1],pair=sym,iv=iv,n=n,timing=row['spot_timing'],
                                        value_date=row.get('value_date'),forward_ratio=fr)
    statepath=cache/'dtcc'/'state.json'
    state=json.loads(statepath.read_text()) if statepath.exists() else {}
    # A later outage must not reinstate marks withdrawn by a verified report.
    replaced=set(state.get('verified_days', state.get('covered_days',[]) if state.get('complete') else []))
    gaps=state.get('withdrawal_gaps', {})
    records={k:r for k,r in records.items() if k[0] not in replaced or k[2] in gaps.get(k[0], ())}
    records.update(read_marks(cache/'dtcc'/'marks.csv'))
    marks=index_marks(records,as_of)
    with (PACKAGE/'original_catalog.csv').open() as f:
        usd=sorted({r['id'] for r in csv.DictReader(f) if r['asset_class']=='fx' and
                    'USD' in (r['id'][:3],r['id'][3:])}|{'USDCNY','USDHUF'})
    # Only USD symbols actually served by this universe, including A42 additions.
    listed={f.name[:-8] for f in (stage/'evolving').glob('*_up.json')}
    if listed:usd=sorted(s for s in listed if len(s)==6 and 'USD' in (s[:3],s[3:]) and s not in ('XAUUSD','XAGUSD'))
    priced=[];statuses=Counter();triangles=set();covered=set();stale=set()
    @lru_cache(None)
    def selection(a,b,t):return pick(a,b,t,marks,as_of)
    for a in usd:
        for adir in ('up','down'):
            rows=[];hist=realised_grid(stage,a,adir)
            for b,t in itertools.product(usd,TENORS):
                if a==b:continue
                r={k:None for k in [*NUMS,*TEXTS]}
                r.update(a=a,adir=adir,b=b,tenor=t,related=bool(mech.get('__'.join(sorted([a,b])))))
                r.update(hist.get((b,t),{}))
                carried = r.pop('_realised_stale', False)
                values,note=selection(a,b,t)
                r.update(status='no_implied',reason=note)
                if values:
                    r.update(values)
                    pair=(*sorted([a,b]),t)
                    triangles.add(pair)
                    if r['age_days']>MAX_AGE:
                        r.update(status='stale',reason=f'Last admissible triangle exceeds {MAX_AGE} calendar days');stale.add(pair)
                    elif carried:
                        r.update(status='stale',reason='Realised comparison stale or carried')
                    elif r['bdir'] is None or r['bmove'] is None or r['amove'] is None:
                        r['reason']='No calibrated realised comparison at both strikes'
                    else:
                        args=(adir,r['bdir'],r['amove'],r['bmove'],r['iv_a'],r['iv_b'],r['rho'],r['t_years'])
                        try:r['implied_joint']=joint(*args)
                        except ValueError:
                            r['reason']='Return barrier outside positive-spot lognormal support';statuses['no_implied']+=1
                            rows.append(r);continue
                        if r['forward_ratio_a'] and r['forward_ratio_b']:
                            r['forward_joint']=joint(*args,r['forward_ratio_a'],r['forward_ratio_b'])
                        r.update(status='ok',reason=note)
                        for c in ('full','2y','1y'):
                            if r['realised_'+c] is not None:r['gap_'+c]=r['implied_joint']-r['realised_'+c]
                        priced.append(r);covered.add(pair)
                statuses[r['status']]+=1;rows.append(r)
            dump(stage/'implied'/f'{a}_{adir}.json',dict(v=1,as_of=as_of,a=a,adir=adir,rows=rows))
    distinct=sorted(set(k[0] for k in records if k[0]<=as_of))
    coverage=dict(usd_symbols=len(usd),candidate_pair_tenors=len(usd)*(len(usd)-1)//2*len(TENORS),
                  valid_latest_triangles=len(triangles),fresh_triangles=len(covered),stale_triangles=len(stale),
                  eligible_rows=len(priced),unrelated_rows=sum(not r['related'] for r in priced),
                  stale_rows=statuses['stale'],no_implied_rows=statuses['no_implied'],marks=len(records),
                  marks_first=distinct[0] if distinct else None,marks_last=distinct[-1] if distinct else None,
                  refresh_date=state.get('attempt_as_of'),requested_files=state.get('requested_files',0),
                  published_files=state.get('published_files',0),source_rows=state.get('source_rows',0),
                  atm_trades=state.get('atm_trades',0),new_marks=state.get('new_marks',0),
                  hourly_pairs=state.get('hourly_pairs',0),refresh_errors=len(state.get('errors',[])),
                  complete=bool(state.get('complete',False)),observed_forward_rows=sum(r['forward_joint'] is not None for r in priced))
    unrelated=[r for r in priced if not r['related']]
    ranked=rank(priced,True)
    pages=[]
    for pos in range(100,len(ranked),100):
        filename=f'implied/rank_{pos//100}.json'
        dump(stage/filename,dict(v=1,as_of=as_of,rows=ranked[pos:pos+100]))
        pages.append(filename)
    summary=dict(v=1,as_of=as_of,usd_symbols=usd,max_age_days=MAX_AGE,coverage=coverage,eligible_pages=pages,
                 top=rank(unrelated)[:10],top_related=rank(priced)[:10],top_abs=rank(unrelated,True)[:10],
                 eligible=ranked[:100])
    dump(stage/'implied.json',summary)
    return summary
