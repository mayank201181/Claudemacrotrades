"""Independent checks only, leaving all precommitted estimates and grading unchanged.

1. Reconcile the raw Monte Carlo tail with the exact stratified probability.
2. Replace the entire UKG vote with the full ICE NBP history. Other votes stay
   fixed. Never add a second market vote for the same implementation.
3. Test sensitivity to blank records on England bank holidays. Omit an
   unpriced M1 holiday only for matching, and an empty high/low holiday only
   for a trailing range. Never fill a price or modify an event endpoint.
"""
from math import comb
from unittest.mock import patch
import json
import holidays
import numpy as np
import pandas as pd
from inputs import BASE, CACHE, common
from cases import reference, excursions, save
import diagnose
import direct_gas


def annual_check(curve, cases, stats):
    ref=reference(curve.M1).dropna()
    active=cases[cases.counted]
    law=np.array([1.])
    years=[]
    for y,rows in active.groupby(active.d0.dt.year):
        q=ref.loc[str(y)]
        h,m,n=int((q<0).sum()),len(q),len(rows)
        pmf=[comb(h,k)*comb(m-h,n-k)/comb(m,n) for k in range(n+1)]
        law=np.convolve(law,pmf)
        years.append(dict(year=int(y),observations=n,eligible=m,lower=h))
    assert np.isclose(law.sum(),1)
    assert np.isclose(law @ np.arange(len(law)),stats['expected'])
    p=float(law[stats['hits']:].sum())
    se=(p*(1-p)/stats['shuffles'])**.5
    assert abs(stats['raw_p']-p)<5*se
    return dict(exact_raw_p=p,mc_standard_error=se,by_year=years)


def direct_check(cases, windows):
    original=cases[cases.fresh & cases.hit.notna() & (cases.asset!='UKG=F')]
    nbh=pd.read_csv(BASE/'direct_results.csv')
    uk=nbh[(nbh.ric=='NGLNMc1') & (nbh['sample']=='grouped advance')].iloc[0]
    actual=windows[(windows.ric=='NGLNMc1') & windows.grouped &
                   (windows.endpoint==1) & (windows.start!=windows.end)].dropna(subset=['pct'])
    assert uk.n==len(actual) and uk.hits==(actual.pct<0).sum()
    assert set(actual.effective)==set(cases[cases.counted].effective)
    assert not set(original.effective).intersection(actual.effective)
    n=int(uk.n+len(original))
    hits=int(uk.hits+original.hit.sum())
    base=(uk.n*uk.base_lower/uk.base_n+(original.base_hits/original.base_n).sum())/n
    return dict(n=n,hits=hits,base=base,excess=hits/n-base)


def rollup(windows):
    keys=['effective','event']
    q=pd.read_csv(BASE/'by_cutoff.csv',parse_dates=['effective'])
    for data,label in [(windows,'ric'),(pd.read_csv(BASE/'nickel_windows.csv',
                                                parse_dates=['effective','start','end']),'asset')]:
        x=data[(data.endpoint==1)&data.start.ne(data.end)]
        add=x.pivot(index=keys,columns=label,values='pct')
        q=q.merge(add.reset_index(),how='left',on=keys,validate='1:1')
    save(q,'all_cutoffs')


def holiday_sensitivity(curve, cases, windows):
    cal=holidays.country_holidays('GB',subdiv='ENG',years=range(2004,2027))
    gaps=curve.index[curve.M1.isna() & curve.index.normalize().isin(pd.to_datetime(list(cal)))]
    assert not cases.loc[cases.counted,'d0'].isin(gaps).any()
    events=pd.read_csv(CACHE/'events.csv',parse_dates=['effective'])
    with patch.object(diagnose,'save',lambda frame,name:save(frame,'holiday_'+name)):
        m=diagnose.matches(curve.drop(gaps),events,cases)
    tapes=direct_gas.load()
    out=[]
    for label in ['NBP1','TTF1']:
        ric=direct_gas.FILES[label][2]
        x=tapes[label]
        pending=windows[(windows.ric==ric) & windows.group.isin(['advance','policy'])
                        & windows.MAE.notna() & windows.range20.isna()]
        for w in pending.itertuples():
            i=x.index.get_loc(w.start)
            prior=x.iloc[i-19:i+1]
            omit=[d for d,row in prior.iterrows() if d.date() in cal
                  and pd.isna(row.high) and pd.isna(row.low) and d<w.start]
            if not omit:
                continue
            z=x.drop(omit)
            j=z.index.get_loc(w.start)
            res=excursions(z,j,z.index.get_loc(w.end))
            assert np.allclose([res['MAE'],res['MFE']],[w.MAE,w.MFE])
            out.append(dict(ric=ric,effective=w.effective,endpoint=w.endpoint,
                            start=w.start,end=w.end,unit=w.unit,
                            omitted=' | '.join(f'{d.date()} {cal[d.date()]}' for d in omit),
                            first_bar=z.index[j-19],**res))
    save(out,'holiday_ranges')
    return dict(blank_holidays=[str(d.date()) for d in gaps],matched_cases=m)


def main():
    curve=pd.read_csv(common.CACHE/'curve.csv',index_col='trade_date',parse_dates=True)
    cases=pd.read_csv(BASE/'ledger.csv',parse_dates=['effective','d0'])
    windows=pd.read_csv(BASE/'direct_windows.csv',parse_dates=['effective','start','end'])
    stats=json.loads((BASE/'stats.json').read_text())
    rollup(windows)
    out=dict(annual=annual_check(curve,cases,stats),
             substitute_ICE_NBP=direct_check(cases,windows),
             holiday=holiday_sensitivity(curve,cases,windows))
    report=json.dumps(out,indent=2)+'\n'
    (BASE/'audit.json').write_text(report)
    print(report)


if __name__=='__main__':
    main()
