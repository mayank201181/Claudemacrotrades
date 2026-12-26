"""Update all seven December/Q4 decisions from one CSV. Offline and side-effect free by default."""
from __future__ import annotations

import argparse
from pathlib import Path
import json
import math
import sys

import numpy as np
import pandas as pd

from calendar_data import save
from design import CUTOFF, NAMES, NY, ROOT, RULES, T
from replay import read
from transforms import barrier, gas
import lean_engine as eng

PERIOD='2026-12'
ORDER=['headline_m','core_m','headline_y','core_y','pce_m','pce_y','gdp']
DIRECTION={1:'above',0:'none',-1:'below'}
NEW={'ism_m':'2027-01-05T15:00:00Z','ism_s':'2027-01-07T15:00:00Z',
     'nfib_plans':'2027-01-12T11:00:00Z','cpi_news':'2027-01-13T13:30:00Z',
     'ppi_news':'2027-01-14T13:30:00Z','gas_week4':'2027-01-02T04:59:59Z'}
REQUIRED={j for a in RULES.values() for r in a for j in r.inputs}
KEYS=(REQUIRED-{'gas_sa'})|{'gas_week4'}|{'poll_'+k for k in ORDER}
POLL_INPUTS={'unrounded_l1','cpi_news','ppi_news'}


def iso(x):
    return x.tz_convert('UTC').isoformat().replace('+00:00','Z')


def stamp(s):
    t=pd.Timestamp(s)
    if pd.isna(t) or t.tzinfo is None:
        raise ValueError(f'An explicit UTC offset is required for {s!r}')
    return t.tz_convert('UTC')


def number(x):
    return float(x) if pd.notna(x) and math.isfinite(x) else None


def template():
    cal=read('calendar').set_index('release')
    f=read('features').query('period==@PERIOD').set_index('series')
    rows=[]
    for k in ORDER:
        rows.append(['poll_'+k,PERIOD,PERIOD,'','','','',cal.loc[k,'source'],
                     'Percent. Supply a dated target poll, UTC capture and source. Blank abstains.'])
    for k in sorted(KEYS-{'poll_'+k for k in ORDER}):
        if k in f.index:
            r=f.loc[k]
            note=r.clock
            if k.startswith('cle_') or k in ['atlanta','new_york']:
                note='Full precision. Use end of NY vintage date as bound, or a documented publication time.'
            rows.append([k,PERIOD,r.observed_period,r.actual,r.consensus if k in POLL_INPUTS else '',
                         iso(r.time_utc),'',r.source,note])
        else:
            notes={'gas_week4':'Final 28 Dec EIA US regular USD/gal. Use the later of actual availability and the four-day buffer.',
                   'nfib_plans':'SA net planning increases. Never optimism. History too short to standardise.',
                   'ism_m':'Manufacturing prices index','ism_s':'Services prices index',
                   'cpi_news':'Core CPI m/m, reported and own pre-release poll, for PCE only.',
                   'ppi_news':'Core PPI m/m, reported and own pre-release poll, for PCE only.'}
            rows.append([k,PERIOD,PERIOD,'','','',NEW[k],'',notes[k]])
    df=pd.DataFrame(rows,columns=['key','period','observed_period','value','own_poll','available_utc','earliest_utc','source','note'])
    assert set(df.key)==KEYS
    return df


def load_inputs(path,as_of):
    cutoff=stamp(as_of)
    if cutoff<stamp(CUTOFF):
        raise ValueError('Use the historical replay before this snapshot')
    a=pd.read_csv(path,dtype=str,keep_default_na=False)
    expected=template().set_index('key')
    if set(a.columns)!={'key',*expected.columns} or a.key.duplicated().any() or set(a.key)!=KEYS:
        raise ValueError('Retain exactly one row per supplied key and all input columns')
    a=a.set_index('key')
    for c in a:
        a[c]=a[c].str.strip()
    for col in ['period','observed_period','earliest_utc']:
        if not a[col].eq(expected.loc[a.index,col]).all():
            raise ValueError('Unexpected '+col)
    t=read('targets')
    f=read('features')
    f=f[f.period.ne(PERIOD)]
    t.loc[t.period.eq(PERIOD),'consensus']=np.nan
    rows=[]
    poll={}
    for key,r in a.iterrows():
        if not r.value:
            if r.own_poll:
                raise ValueError('Missing value with own_poll for '+key)
            continue
        v=float(r.value)
        c=float(r.own_poll) if r.own_poll else np.nan
        if not math.isfinite(v) or r.own_poll and not math.isfinite(c):
            raise ValueError('Non-finite input '+key)
        if (key in POLL_INPUTS)!=bool(r.own_poll):
            raise ValueError('Wrong own_poll field for '+key)
        if not r.available_utc or not r.source or r.source in ('TV blank','no matching TV row'):
            raise ValueError('Supply source and available_utc for '+key)
        when=stamp(r.available_utc)
        if when>cutoff:
            raise ValueError('Input is in the future at this cutoff '+key)
        if key in NEW and when<stamp(NEW[key]):
            raise ValueError('Premature input '+key)
        if key.startswith('poll_'):
            k=key[5:]
            mask=t.release.eq(k)&t.period.eq(PERIOD)
            if when>=t.loc[mask,'time_utc'].item():
                raise ValueError('Poll must precede '+k)
            t.loc[mask,'consensus']=v
            poll[k]=(v,r.source,iso(when))
            continue
        if key=='gas_week4':
            if v<=0:
                raise ValueError('Gasoline price must be positive')
            q=read('gasoline').query('period==@PERIOD').iloc[0]
            assert q.n==3 and q.scheduled==4 and not q.complete
            raw=100*(((3*q.average+v)/4)/q.prior-1)
            v=gas(raw,q.sa_over_nsa_growth)
            key='gas_sa'
        if key.startswith('cle_'):
            d=when.tz_convert(NY).date()
            limit=min(cutoff,t[(t.release==key[4:])&(t.period==PERIOD)].time_utc.iloc[0])
            if (limit.tz_convert(NY).date()-d).days>7:
                continue
            if d>=t[(t.release==key[4:])&(t.period==PERIOD)].time_utc.iloc[0].tz_convert(NY).date():
                continue
        rows.append(dict(series=key,period=PERIOD,observed_period=r.observed_period,actual=v,
                         consensus=c,time_utc=when,source=r.source,vintage='issue',clock='input CSV',note=r.note))
    if rows:
        f=pd.concat([f,pd.DataFrame(rows)],ignore_index=True)
    return t,f,poll,cutoff


def hist(k,model,side,d):
    row=d.loc[k,model,side]
    return dict(n=int(row.n),hits=int(row.hits),wrong=int(row.wrong),exact=int(row.exact),
                p_smoothed=(row.hits+1)/(row.n+2) if row.n and side else None)


def market(k,model,moves,pre):
    m=moves[(moves.release==k)&(moves.model==model)&(moves['size']=='all')&(moves.side==0)]
    assets={}
    for asset,g in m.groupby('asset'):
        outcomes={}
        for r in g.itertuples():
            outcomes[r.result]={w:dict(n=int(getattr(r,w+'_count')),median=number(getattr(r,w+'_median')))
                 for w in ('m30','m60','eod','cc') if getattr(r,w+'_count')}
        assets[asset]=outcomes
    q=pre[(pre.release==k)&(pre.model==model)&(pre.asset=='TY')&(pre.result=='all')&
          (pre.aligned=='all')&(pre.anchor=='prior close proxy')]
    a=q.iloc[0] if len(q) else None
    return dict(units='Oriented price bp, UST2 UST10 and TNX in yield bp. cc is close to close.',
                priced='No current survey. Historical drift is descriptive only.',
                TY_prior_close_proxy=None if a is None else dict(n=int(a.move_count),
                       aligned=int(round(a.move_count*a.aligned_share_mean)),median_bp=number(a.move_median)),
                history=assets)


def early_illustration(k,ref,survey,d,old,grade):
    # Preserve the 26 December estimate when a later poll is supplied.
    model=ref.name+'_day26'
    early=old.loc[k,'consensus',model]
    z=read('dated_nowcasts')
    z=z[(z.release==k)&(z.stage=='day26')&(z.series==ref.inputs[0])&z.live].iloc[0]
    h=barrier(early.rule_sd)
    side=0 if survey is None or abs(z.nowcast-survey)<=h else int(np.sign(z.nowcast-survey))
    return dict(vintage=z.vintage,nowcast=z.nowcast,threshold=h,above_if_poll_below=z.nowcast-h,
           below_if_poll_above=z.nowcast+h,grade=grade.loc[(k,model),'grade'],
           mechanical=DIRECTION[side],p=hist(k,model,side,d)['p_smoothed'] if side else None,
           above=hist(k,model,1,d),below=hist(k,model,-1,d),
           note='Fixed day-26 estimate against the supplied poll. Historical polls are final surveys.')


def evaluate(path,as_of=CUTOFF):
    t,f,poll,cutoff=load_inputs(path,as_of)
    d=read('directions').query('benchmark=="consensus" and run=="all" and part=="full"').set_index(['release','model','side'])
    grade=read('grades').query('benchmark=="consensus"').set_index(['release','model'])
    old=read('walk').query('period==@PERIOD and run=="all"').set_index(['release','benchmark','model'])
    m,pre=read('market_calls'),read('pricing')
    cal=read('calendar').set_index('release')
    results=[]
    for k in ORDER:
        event=cal.loc[k]
        target=t[t.release.eq(k)]
        ref=RULES[k][0]
        survey,source,obs=poll.get(k,(None,event.source,None))
        latest=target[target.actual.notna()].iloc[-1]
        rec=dict(release=k,name=NAMES[k],time_utc=iso(event.time_utc),time_sgt=event.sgt.replace(' ','T'),
              period=PERIOD,consensus=survey,source=source,survey_utc=obs,snapshot='TradingView recheck 2026-12-26T09:58:21Z',
              last_first=latest.actual,last_period=latest.period,last_release_utc=iso(latest.time_utc),
              as_of=iso(cutoff),reference=ref.name,grade=grade.loc[(k,ref.name),'grade'],
              market=market(k,ref.name,m,pre),**hist(k,ref.name,0,d))
        if survey is not None:
            rec['market']['priced']='Historical drift only. No live market quotes in the offline update.'
        if event.time_utc<=cutoff:
            results.append(dict(**rec,lean='none',p=None,status='expired',inputs=[],rules=[]))
            continue
        rec['day26']=early_illustration(k,ref,survey,d,old,grade)
        p,l=eng.walk(target,f,RULES[k],as_of=cutoff,zone=NY,quarterly=k=='gdp')
        r=p[p.period==PERIOD].set_index('model')
        l=l[l.period==PERIOD]
        calls=[]
        for rule in RULES[k]:
            s=r.loc[rule.name]
            side=int(s.lean)
            g=grade.loc[k,rule.name]
            obj=dict(model=rule.name,grade=g.grade,components=int(s.components),ready=bool(s.ready),
                  mechanical=DIRECTION[side],past_sd=number(s.rule_sd),correction_pp=number(s.correction) if s.ready else None,
                  p=number(s.p),above=hist(k,rule.name,1,d),below=hist(k,rule.name,-1,d))
            if rule.kind=='direct':
                series=rule.inputs[0]
                z=l[(l.model==rule.name)&(l.series==series)]
                fc=float(z.actual.iloc[0]) if len(z) else None
                gate=number(barrier(s.rule_sd))
                obj.update(nowcast=fc,gap_threshold=gate,
                       above_if_poll_below=fc-gate if fc is not None and gate is not None else None,
                       below_if_poll_above=fc+gate if fc is not None and gate is not None else None,
                       above_if_cast_over=survey+gate if survey is not None and gate is not None else None,
                       below_if_cast_under=survey-gate if survey is not None and gate is not None else None)
                if rule==ref:
                    early=old.loc[k,'consensus',rule.name+'_day26']
                    obj['day26_threshold']=number(barrier(early.rule_sd))
            calls.append(obj)
        active=calls[0]['mechanical']!='none' and rec['grade']=='A'
        lean=calls[0]['mechanical'] if active else 'none'
        rec.update(lean=lean,p=calls[0]['p'] if active else None,
            status='no survey' if survey is None else ('active' if active else
                    'reference not grade A' if rec['grade']!='A' else 'threshold or input missing'),
            rules=calls,inputs=[dict(series=x.series,value=x.actual,poll=number(x.consensus),time_utc=iso(x.time_utc),source=x.source)
                  for x in l.drop_duplicates('series').sort_values('series').itertuples()])
        seasonal,_=eng.walk(target,f,[ref],as_of=cutoff,zone=NY,quarterly=k=='gdp',benchmark='seasonal',add_repeat=False)
        y=seasonal[(seasonal.model==ref.name)&(seasonal.period==PERIOD)].iloc[0]
        rec['seasonal_only']=dict(base=number(y.base),direction=DIRECTION[y.lean],p=number(y.p),
                                 note='Relative to the seasonal baseline. Not a survey probability.')
        results.append(rec)
    return results


def dumps(values):
    return json.dumps(values,ensure_ascii=False,indent=2,allow_nan=False,default=lambda x:x.item())+'\n'


def write_snapshot():
    path=ROOT/'inputs.csv'
    template().to_csv(path,index=False,float_format='%.12g')
    result=evaluate(path)
    (ROOT/'leans.json').write_text(dumps(result))
    scenario=[]
    for z in result:
        for r in z['rules']:
            if r.get('nowcast') is None:
                continue
            fc=r['nowcast']
            for phase,h in [('release_eve',r['gap_threshold']),('day26',r.get('day26_threshold'))]:
                if h is None:
                    continue
                inc=.5 if z['release']=='gdp' else .1
                center=round(fc/inc)
                for j in range(center-3,center+4):
                    v=round(j*inc,1)
                    s=1 if fc-v>h else (-1 if v-fc>h else 0)
                    profile=r if phase=='release_eve' else z['day26']
                    side=profile[DIRECTION[s]] if s else {}
                    scenario.append(dict(release=z['release'],model=r['model'],phase=phase,nowcast=fc,
                        illustrative_poll=v,raw_gap=fc-v,strict_barrier=h,mechanical=DIRECTION[s],
                        stage_grade=profile['grade'],prior_hits=side.get('hits'),prior_n=side.get('n'),
                        p_if_active=side.get('p_smoothed'),above_if_cast_over=v+h,below_if_cast_under=v-h))
    save(pd.DataFrame(scenario),'scenarios')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=ROOT/'inputs.csv')
    parser.add_argument('--as-of',default=CUTOFF,help='Cutoff with timezone. Defaults to the 26 Dec research snapshot.')
    parser.add_argument('--output',type=Path,help='Optional JSON destination. Defaults to stdout.')
    args=parser.parse_args()
    result=dumps(evaluate(args.inputs,args.as_of))
    if args.output:
        args.output.write_text(result)
    else:
        sys.stdout.write(result)
