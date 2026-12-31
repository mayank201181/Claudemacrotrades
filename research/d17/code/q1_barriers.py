"""Expiry attribution of D17's existing distance benchmark C at the requested cut.
No new trading rule, fitting, optimised horizon or significance test.
"""
from common import D, END, daily, states
from t01_engine import Series
import numpy as np
import pandas as pd


def main():
    cases = D/'cases'
    calendar = pd.read_csv(cases/'forward_clock.csv')
    q = calendar[(calendar.reference=='last observed') & (calendar.end=='2027-03-31')]
    assert list(q.sessions)==[1,60]
    n = int(q.sessions.sum())
    data = daily('^GSPC')
    s = Series(data,'C')
    ix = s.index
    assert pd.isna(s.c).sum()==0 and ix[-1]==END
    events,record,trough,normal = s.episodes(10,50)
    e = events[-1]
    assert ix[e.signal]==pd.Timestamp('2026-12-24')
    u = s.c[e.peak]/s.c[-1]
    l = s.c[e.low2]/s.c[-1]
    a = s.j[normal & (ix.year>=1950) & (s.j+n<s.stop)]
    paths = np.lib.stride_tricks.sliding_window_view(s.c,n+1)[a,1:] / s.c[a,None]
    first_up = np.where((paths>u).any(axis=1),(paths>u).argmax(axis=1)+1,n+1)
    first_dn = np.where((paths<l).any(axis=1),(paths<l).argmax(axis=1)+1,n+1)
    outcome = np.where(first_up<first_dn,'upper',np.where(first_dn<first_up,'lower','neither'))
    tm = np.minimum(first_up,first_dn)
    # Compare to the separate first-passage implementation and original +63 diagnostic.
    hit, j = s.races(a,s.c[a]*u,s.c[a]*l)
    assert np.all((outcome=='upper')==((hit==1)&(j<=a+n)))
    assert np.all((outcome=='lower')==((hit==0)&(j<=a+n)))
    saved = pd.read_csv(cases/'t01_today.csv').iloc[0]
    ok = a+63<len(ix)
    assert ok.sum()==saved.n_63_C
    assert abs(((hit==1)&(j<=a+63))[ok].mean()-saved.p_63_C)<1e-8
    f = pd.DataFrame(dict(start=ix[a],end=ix[a+n],first=outcome,first_date=pd.Series(
        ix[np.minimum(a+tm,len(ix)-1)]).where(tm<=n),above_upper_at_end=paths[:,-1]>u,
        below_lower_at_end=paths[:,-1]<l,both=(first_up<=n)&(first_dn<=n),
        step1_end=ix[a+1],step1_pct=(paths[:,0]-1)*100,
        next60_pct=(paths[:,-1]/paths[:,0]-1)*100,total_pct=(paths[:,-1]-1)*100))
    # Also preserve the literal December mark in historical windows crossing year-end.
    year_end = pd.Series(s.j,index=ix).groupby(ix.year).max()
    turn = year_end.loc[ix[a].year].to_numpy()
    cross = (turn>=a) & (turn<a+n)
    f['turn'] = pd.Series(ix[turn]).where(cross)
    f['to_turn_pct'] = np.where(cross,(s.c[turn]/s.c[a]-1)*100,np.nan)
    f['from_turn_pct'] = np.where(cross,(s.c[a+n]/s.c[turn]-1)*100,np.nan)
    f['to_turn_first'] = pd.Series(np.where(a+tm<=turn,outcome,'neither')).where(cross)
    f['from_turn_first'] = pd.Series(np.where(a+tm<=turn,'already resolved',outcome)).where(cross)
    for x,y in [('to_turn_pct','from_turn_pct'),('step1_pct','next60_pct')]:
        z = f[x].notna()
        np.testing.assert_allclose((1+f.loc[z,x]/100)*(1+f.loc[z,y]/100),1+f.loc[z,'total_pct']/100)
    b = states(data.close).iloc[a].reset_index(drop=True)
    f = pd.concat([f,b],axis=1)
    f['one_to_turn'] = turn==a+1
    assert len(f)==len(f.start.unique()) and f.end.max()<=END
    f.to_csv(cases/'q1_barrier_paths.csv',index=False,float_format='%.7f')
    rows = []
    def add(kind, group, df):
        rows.append(dict(split=kind,bucket=group,n=len(df),start_min=df.start.min(),
            start_max=df.start.max(),last_exit=df.end.max(),one_session_upper=int((df.first_date.eq(df.step1_end)&df['first'].eq('upper')).sum()),
            one_session_lower=int((df.first_date.eq(df.step1_end)&df['first'].eq('lower')).sum()),
            **{name:int((df['first']==name).sum()) for name in ('upper','lower','neither')},
            both=df.both.sum(),terminal_above=df.above_upper_at_end.sum(),terminal_below=df.below_lower_at_end.sum(),
            first_leg_mean_pct=df.step1_pct.mean(),second_leg_mean_pct=df.next60_pct.mean(),
            full_mean_pct=df.total_pct.mean()))
    add('ordinary','all',f)
    for k in ['trend','era','w5','w21','vix','fed','one_to_turn']:
        for bucket, part in f.groupby(k):
            add(k,bucket,part)
    r = pd.DataFrame(rows)
    assert (r[['upper','lower','neither']].sum(axis=1)==r.n).all()
    r.to_csv(cases/'q1_barrier_counts.csv',index=False,float_format='%.7f')
    print(r[(r.bucket=='all')|(r.bucket=='BB')|(r.bucket==True)].to_string(index=False))


if __name__=='__main__':
    main()
