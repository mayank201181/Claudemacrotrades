"""Independent checks on dates, levels, outcomes, comparison counts and the digest."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from common import tff_file
from t09_inputs import history

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data'


def move(x,y,asset):
    if asset=='India10y':
        return 100*(y-x)
    if asset=='VIX_points':
        return y-x
    return 100*(y/x-1)


def main():
    market,_=history()
    market['VIX_points']=market['IndiaVIX']
    p=pd.read_csv(D/'t09_paths.csv',parse_dates=['budget','jan_start','pre','d0_date','d1_date','d2_date'])
    z=pd.read_csv(D/'t09_splits.csv')
    b=pd.read_csv(D/'t09_budgets.csv',parse_dates=['date','prior_month','forecast_date'])
    assert b.date.is_unique and len(b)==26 and set(b.date.dt.year)==set(range(2005,2027))
    assert b.groupby(b.date.dt.year).size().eq(2).sum()==4
    assert b.election_year.sum()==8 and (b.date-pd.offsets.MonthEnd(1)==b.prior_month).all()
    assert b.forecast_comparable.sum()==1 and b.gap_INR_trn.notna().sum()==1
    assert np.allclose(b.gap_INR_trn.dropna(),-1.17)
    assert (b.forecast_date.dropna()<b.loc[b.forecast_date.notna(),'date']).all()
    assert p.groupby('asset').size().eq(26).all()
    for r in p.itertuples():
        s=market[r.asset]
        if r.budget<s.index[0]:
            assert pd.isna(r.pre) and pd.isna(r.run) and pd.isna(r.d0)
            continue
        i=s.index.searchsorted(r.budget)
        q=s.iloc[i-1:i+3]
        assert q.index.tolist()==[r.pre,r.d0_date,r.d1_date,r.d2_date] and q.notna().all()
        assert np.allclose(q,[r.pre_px,r.d0_px,r.d1_px,r.d2_px],rtol=1e-6)
        expected=[move(q.iloc[a],q.iloc[c],r.asset) for a,c in [(0,1),(0,2),(0,3),(1,2),(2,3),(1,3)]]
        assert np.allclose(expected,[r.d0,r.d1,r.d2,r.next,r.second,r.after],atol=1e-6)
        jan=s.loc[pd.Timestamp(r.budget.year,1,1):r.pre]
        assert jan.index[0]==r.jan_start and len(jan)-1==r.run_n and jan.isna().sum()==r.holes
        if jan.isna().any():
            assert pd.isna(r.run)
        else:
            assert np.isclose(r.run,move(jan.iloc[0],jan.iloc[-1],r.asset),atol=1e-6)
        if r.budget.weekday()>=5:
            assert r.d0_date==(r.budget if r.asset in ['Nifty','IndiaVIX','VIX_points']
                               else r.budget+pd.offsets.BDay(1))
    assert p.loc[(p.asset=='IndiaVIX')&(p.d0>0),'budget'].tolist()==[pd.Timestamp('2026-02-01')]
    assert p.loc[(p.asset=='Nifty')&(p.budget==pd.Timestamp('2010-02-26')),'d1_date'].iloc[0]==pd.Timestamp('2010-03-02')
    assert p.loc[(p.asset=='IndiaVIX')&(p.budget==pd.Timestamp('2026-02-01')),'d2_date'].iloc[0]==pd.Timestamp('2026-02-03')
    for row in z[z.split=='all'].itertuples():
        f=p[p.asset==row.asset][row.metric]
        assert row.above==(f>0).sum() and row.n==f.count()
        assert np.isclose(row.median,f.median(),atol=1e-6)
        if row.metric not in ('d0','d1','d2'):
            continue
        h=int(row.metric[1])
        s=market[row.asset]
        win=s.rolling(h+2).count().eq(h+2)
        day=s.index.to_series()
        if h:
            win=win & day.dt.year.eq(day.shift(h+1).dt.year)
        win=win & day.shift(h).ge(pd.Timestamp('2005-01-01'))
        obs=move(s.shift(h+1),s,row.asset).where(win)
        assert row.base_n==obs.count() and row.base_above==(obs>0).sum()
        assert np.isclose(row.base_median,obs.median(),atol=1e-6)
    form=pd.read_csv(D/'t09_formation.csv',parse_dates=['start','end'])
    assert form.loc[form.start.dt.year!=form.end.dt.year,'leg'].eq('from Dec close').all()
    lengths=form.groupby(['asset','pre','lookback']).sessions.sum().reset_index()
    assert (lengths.sessions==lengths.lookback).all()
    states=pd.read_csv(D/'t09_states.csv')
    assert set(states.yield_date.dropna())<=set(form.loc[form.asset=='US2y','pre'])
    thin=z.n.between(1,10)
    assert z.thin.eq('THIN').equals(thin)
    assert (z.loc[thin,'dates'].str.split().str.len()==z.loc[thin,'n']).all()
    assert z.loc[thin,'iid_chance_same_or_more_extreme'].between(0,1).all()
    f=pd.read_csv(D/'t09_february.csv').query("asset=='IndiaVIX'")
    assert f.run.count()==17 and f.run.gt(0).sum()==16 and f.run.tail(10).gt(0).sum()==10
    assert pd.read_csv(D/'t09_nearest.csv').groupby('asset').size().eq(5).all()
    assert pd.read_csv(D/'t09_today.csv').as_of.eq('2026-12-24').all()
    alt=pd.read_csv(D/'t09_vix_alternative_summary.csv')
    assert list(alt.above)==[1,3,2]
    assert json.loads((ROOT/'detail/t09.json').read_text())['n']==22
    for y in range(2010,2027):
        names=tff_file(y).Market_and_Exchange_Names
        assert not names.str.contains('INDIA|INR|RUPEE|NIFTY|SENSEX',case=False).any()
    for path in (ROOT/'detail').glob('t09*.md'):
        anchor=path.parent
        for href in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            assert href.startswith('https://') or (anchor/href).is_file(),href
    print('26 budgets. All 130 asset paths including missing rows, calendar exceptions, summary bases, links and digest reconciled.')


if __name__=='__main__':
    main()
