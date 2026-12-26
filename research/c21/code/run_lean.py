"""Use the C20 walk to update the five C21 leans from dated public releases.

python code/run_lean.py inputs.csv --as-of 2027-01-07T15:05:00Z
The snapshot remains unchanged. Actual observations dated after --as-of are
ignored. Polls must be stamped before release. Times need an explicit zone.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from design import ASOF,ROOT,LIVE,RULES,walk,engine
from sources import D,T

# (target, signed series, multiplier). Relative inputs are actual minus poll.
MAPPING={
    'initial':[('NFP','late_initial_news',-1),('ADP','late_initial_news',-1)],
    'continuing':[('NFP','late_continuing_news',-1),('ADP','late_continuing_news',-1),
                  ('U3','late_insured_news',1)],
    'ADP':[('NFP','adp_news',1)],'JOLTS':[('NFP','jolts_news',1)],
    'cuts_yoy':[('NFP','cuts',-1),('ADP','cuts',-1)]}
for _k in ('M_DAL','S_DAL','ism_m','ism_s'):
    MAPPING[_k]=[('ADP',_k,1),('NFP',_k,1)]
RELATIVE={'initial','continuing','ADP','JOLTS'}
LABELS={-1:'below',0:'none',1:'above'}
UNITS={'M_DAL':'index','S_DAL':'index','initial_31':'k','initial_07':'k','continuing_31':'k',
       'continuing_07':'k','ism_m':'index','ism_s':'index','JOLTS':'m','ADP':'k','cuts_yoy':'percent',
       'NFP':'k','U3':'percent','AHE':'percent m/m'}


def kind(name):
    return name.split('_')[0] if name.startswith(('initial_','continuing_')) else name


def iso(t):
    return pd.Timestamp(t).isoformat().replace('+00:00','Z')


def read_updates(path,asof):
    z=pd.read_csv(path)
    if not {'id','time_utc','actual','consensus','poll_utc','unit','source'}.issubset(z.columns):
        raise ValueError('Use the supplied inputs.csv columns')
    if z.id.duplicated().any() or set(z.id)!=set(UNITS):
        raise ValueError('One row required per id in inputs.csv')
    if not z.unit.eq(z.id.map(UNITS)).all() or z.source.isna().any():
        raise ValueError('Check native units and source')
    z['time_utc']=engine.clock(z.time_utc)
    for name in ['actual','consensus']:
        z[name]=pd.to_numeric(z[name],errors='raise')
        if not np.isfinite(z[name].dropna()).all():
            raise ValueError('Non-finite input')
    if not z.poll_utc.notna().equals(z.consensus.notna()):
        raise ValueError('Provide both consensus and poll_utc, or neither')
    ok=z.consensus.notna()
    dates=engine.clock(z.loc[ok,'poll_utc'])
    if (dates>=z.loc[ok,'time_utc']).any() or (dates>asof).any():
        raise ValueError('Poll must be visible by as-of and strictly before its release')
    if z.time_utc.min()<=pd.Timestamp(ASOF):
        raise ValueError('Only the forward calendar may be updated')
    if not z.loc[z.id.isin(LIVE),'consensus'].notna().all():
        raise ValueError('All five release polls are required')
    return z.sort_values('time_utc')


def apply(z,asof):
    events=pd.read_csv(D/'events.csv')
    features=pd.read_csv(D/'features.csv')
    add=[]
    status=[]
    for r in z[z.id.isin(LIVE)].itertuples():
        use=(events.release==r.id)&(events.period==LIVE[r.id])
        # Keep the target unscored, even after it has printed. Real prints
        # update downstream surprises only. They never recalibrate this release.
        events.loc[use,'consensus']=r.consensus
        events.loc[use,'time_utc']=iso(r.time_utc)
    ends={r.id:r.time_utc for r in z.itertuples() if r.id in LIVE}
    for r in z.itertuples():
        code=kind(r.id)
        if pd.isna(r.actual):
            status.append((r.id,'awaiting print' if r.time_utc>asof else 'absent'))
            continue
        if r.time_utc>asof:
            status.append((r.id,'future value ignored'))
            continue
        if code in RELATIVE and pd.isna(r.consensus):
            status.append((r.id,'missing own poll, no innovation'))
            continue
        v=r.actual-r.consensus if code in RELATIVE else r.actual
        used=[]
        for dst,series,sign in MAPPING.get(code,[]):
            if r.time_utc>=ends[dst]:
                continue
            used.append(dst)
            add.append(dict(target=dst,period=LIVE[dst],series=series,time_utc=iso(r.time_utc),
                       actual=round(sign*v,9),consensus=np.nan,source=r.source,reference=r.id,
                       clock='exact',vintage='first'))
        status.append((r.id,','.join(used) or 'no later eligible target'))
    if add:
        features=pd.concat([features,pd.DataFrame(add)],ignore_index=True)
    return events,features,dict(status),ends


def tidy(x):
    # Use standard JSON nulls for unobserved prices or probabilities.
    return json.loads(x.to_json(orient='records',date_format='iso',double_precision=12))


def calculate(path,asof=ASOF):
    asof=pd.Timestamp(asof)
    if asof.tzinfo is None or asof<pd.Timestamp(ASOF):
        raise ValueError('Use a zone-qualified time at or after the 26 December snapshot')
    asof=asof.tz_convert('UTC')
    z=read_updates(path,asof)
    events,f,status,ends=apply(z,asof)
    grades=pd.read_csv(T/'grades.csv')
    grades=grades[grades.run=='all']
    result=[]
    for early in (True,False):
        p,_=walk(events,f,asof=asof,early=early,audits=False)
        dated=p[p.period.eq(p.release.map(LIVE))&~p.model.isin(['unbiased','repeat'])].copy()
        dated['gate']=.5*dated.rule_sd
        dated['reference']=dated.model.eq(dated.release.map({k:v[0].name for k,v in RULES.items()}))
        dated=dated.merge(grades[['release','point','model','n','hits','grade','q']],
                          on=['release','point','model'],validate='1:1')
        dated['closed']=dated.release.map(ends)<=asof
        dated['mechanical']=dated.lean.map(LABELS)
        dated['approved']=dated.mechanical.where(dated.reference&dated.grade.eq('A'),'none')
        dated.loc[dated.closed,'approved']='closed'
        # Day 26 is the historical information reference. With a later
        # supplied poll it is a hold-inputs-fixed sensitivity, never a refresh.
        cols=['release','period','point','model','consensus','raw','gate','ready','mechanical','p',
              'prior_calls','n','hits','grade','q','reference','approved','closed']
        result.extend(tidy(dated[cols]))
    return dict(as_of=iso(asof),snapshot=ASOF,reference='day26' if asof==pd.Timestamp(ASOF) else 'final',
                updates=status,forecasts=result)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('csv',type=Path,nargs='?',default=ROOT/'inputs.csv')
    ap.add_argument('--as-of',default=ASOF)
    ap.add_argument('--output',type=Path)
    args=ap.parse_args()
    res=calculate(args.csv,args.as_of)
    body=json.dumps(res,indent=2,allow_nan=False)+'\n'
    if args.output:
        if not args.output.resolve().is_relative_to(ROOT) or args.output.suffix!='.json':
            raise ValueError('Choose a .json under research/c21')
        args.output.write_text(body)
    else:
        print(body,end='')


if __name__=='__main__':
    main()
