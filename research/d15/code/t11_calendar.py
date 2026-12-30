"""Freeze all calendar-driven S&P, local and US-time observations before analysing signs."""
from hashlib import sha256
import pandas as pd
import numpy as np

from t11_sources import ASSETS, END, D, W, build_series, select, sessions, save, inventory


def calendar():
    ny=sessions('XNYS')
    dates=[]
    for p in pd.period_range('1975-01','2027-01',freq='M'):
        days=ny[(ny.year==p.year)&(ny.month==p.month)]
        assert 15<=len(days)<=23
        dates.append(dict(year=p.year,month=p.month,prior=ny[ny<days[0]][-1],
                          first=days[0],fifth=days[4],scheduled=len(days),
                          month_final=days[-1],year_final=ny[ny.year==p.year][-1],
                          observed=int((days<=END).sum())))
    a=pd.DataFrame(dates)
    assert len(a)==625 and (a.year.le(2026)).sum()==624
    assert (a.loc[a.month_final<=END,'observed']==a.loc[a.month_final<=END,'scheduled']).all()
    return a


def plans(series):
    grid=calendar()
    assert series['SPX'].loc['1975':].index.equals(sessions('XNYS')[
        (sessions('XNYS').year>=1975)&(sessions('XNYS')<=END)])
    save(grid,'ny_months')
    # Dated local grids are defined before any price comparisons. An absent
    # scheduled close never advances the clock to the next available quote.
    records=[]
    starts={key:s.first_valid_index() for key,s in series.items()}
    ny=sessions('XNYS')
    ny_open={r.first:ny[ny.searchsorted(r.first):ny.searchsorted(r.first)+5] for r in grid.itertuples()}
    for asset in ASSETS:
        for r in grid[grid.year<=END.year].itertuples():
            k=select(asset,r.year)
            x=series[k]
            idx=x.index
            start=pd.Timestamp(r.year,r.month,1)
            after=start+pd.offsets.MonthBegin(1)
            begin=idx.searchsorted(start)
            end=idx.searchsorted(after)-1
            last=idx.searchsorted(pd.Timestamp(r.year+1,1,1))-1
            for count,sig in [(1,r.first),(5,r.fifth)]:
                for rule in ('US','local'):
                    signal=idx.searchsorted(sig) if rule=='US' else begin+count-1
                    base=idx.searchsorted(r.first)-1 if rule=='US' else begin-1
                    # Absence before listing is distinct from a holiday or an empty price.
                    if begin==0 or begin>=len(x) or base<0 or starts[k]>=start:
                        why='no prior history'
                    elif signal>=len(x) or idx[signal]>=after or (rule=='US' and idx[signal]!=sig):
                        why='no local session on signal date'
                    elif x.iloc[base:signal+1].isna().any():
                        why='unknown signal mark'
                    else:
                        why='eligible'
                    live=why=='eligible'
                    ms=idx[signal] if live else pd.NaT
                    span=ny_open[r.first][:count]
                    overlap=len(span.intersection(idx))
                    records.append(dict(asset=asset,source=k,year=r.year,month=r.month,rule=rule,
                        n_days=count,us_date=sig,overlap=overlap,status=why,
                        prior=idx[base] if live else pd.NaT,
                        before_last=idx[signal-1] if live else pd.NaT,signal=ms,
                        actual_sessions=signal-base if live else np.nan,
                        month_end=idx[end] if live else pd.NaT,year_end=idx[last] if live else pd.NaT,
                        month_complete=r.month_final<=END,year_complete=r.year_final<=END))
    cases=pd.DataFrame(records)
    assert len(cases)==9*52*12*2*2
    assert not cases.duplicated(['asset','year','month','rule','n_days']).any()
    save(cases,'dates')
    audit=cases.groupby(['asset','rule','n_days','status']).agg(
        months=('month','size'),januaries=('month',lambda a:a.eq(1).sum())).reset_index()
    save(audit,'calendar_audit')
    return cases


def build():
    x=build_series()
    inventory(x)
    q=plans(x)
    return x,q


if __name__=='__main__':
    x,q=build()
    print(q.query('rule=="US" and month==1 and status=="eligible"').groupby(['asset','n_days']).size())
    for k in ['ny_months','dates']:
        print(k,sha256((D/f't11_{k}.csv').read_bytes()).hexdigest())
