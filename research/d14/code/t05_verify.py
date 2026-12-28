"""D14 §5. Independent spot, calendar and count checks, with the event file fixed."""
import numpy as np
import pandas as pd
from t05 import OUT,START,GRID,market,signals,LABELS,EXTRAS,read


def table(key,dates=()):
    return pd.read_csv(OUT/f'05_{key}.csv',parse_dates=list(dates))


def quick_checks():
    x,y,other_s,other_v,vvix=market()
    t,known,sig=signals(x)
    grid=x.index
    print('Overlap checks',len(other_s),len(other_v))
    for name,pre in [('VVIX',vvix),('SKEW',pd.read_csv(read('raylia529_skew.csv'),index_col=0,parse_dates=[0]).value)]:
        raw=pre.reindex(x.index)
        fallback=x.index[raw.isna() & y[name].notna() & (x.index<=pre.index.max())]
        print('Yahoo fills for',name,'before archive end',fallback.tolist())
        print('Archive repairs',name,(raw.notna()&y[name].isna()).sum())
    frozen=table('events',['date'])
    # Rebuild the three main signals from integer VIX cents, rolling slices
    # and a sorted-window quantile. Test date membership, not just counts.
    cols=['VIX','VVIX','SKEW']
    v,u,w=(x[k].values for k in cols)
    found={k:[] for k in ['A','B','C','AB','AC','BC','ABC']}
    for i in range(grid.searchsorted(START),len(grid)):
        A=round(100*v[i])<1600 and 4*round(100*v[i])<=3*round(100*v[i-5])
        B=u[i]==np.min(u[i-251:i+1])
        C=w[i]>w[i-5] and w[i]>=np.percentile(w[i-251:i+1],90)
        for k,p in [('A',A),('B',B),('C',C),('AB',A and B),('AC',A and C),('BC',B and C),('ABC',A and B and C)]:
            if p:
                found[k].append(grid[i])
    for key,dates in found.items():
        assert dates==frozen.loc[frozen.group.eq(key),'date'].tolist(),key
    paths=table('paths',['entry','end'])
    spot=x.GSPC.to_numpy()
    for r in paths.itertuples():
        i=grid.get_loc(r.entry)
        j=grid.get_loc(r.end)
        assert j-i==r.h
        p=spot[i:j+1]
        dd=100*min(p[b]/p[a]-1 for b in range(len(p)) for a in range(b+1))
        rv=100*np.sqrt(252*np.mean(np.log(p[1:]/p[:-1])**2))
        assert np.isclose(r.dd,dd) and np.isclose(r.gap,rv-v[i])
        assert np.isclose(r.spx,100*(p[-1]/p[0]-1))
        assert np.isclose(r.vix_change,v[j]-v[i])
        assert np.isclose(r.put,r.put_out-r.put_in,equal_nan=True,atol=1e-6)
        assert np.isclose(r.call,r.call_out-r.call_in,equal_nan=True,atol=1e-6)
        assert np.isfinite(r.put)==np.isfinite(w[i:j+1]).all()
    summary=table('summary')
    for row in summary[(summary.split=='all')&(summary.leg=='full')].itertuples():
        key=row.group
        a=paths[paths[key]&paths.h.eq(row.h)]
        assert row.n==len(a) and row.put_n==a.put.notna().sum()
        assert row.base_n==known[key].loc[START:].iloc[:-row.h].sum()
        if len(a):
            assert np.isclose(row.dd_med,a.dd.median())
            assert np.isclose(row.put_med,a.put.median())
    # Compare to the shared C12 prior-date rank and terminal marks.
    risk=table('risk_nearest')
    same=table('nearest')
    for r in same.itertuples():
        key={'pre-23 Dec context only / all dates':'all_dates',
             'pre-23 Dec context only / two or more':'two_plus'}.get(r.comparison,r.comparison)
        if key not in ['all_dates',*LABELS]:
            continue
        sample=risk[(risk.group==key)&(risk.asset==r.asset)&(risk.target_prior==r.as_of)&(risk['rank']==r.rank)]
        assert len(sample)==2 and set(sample.entry)=={r.anchor},(r.anchor,key)
        if r.asset=='^GSPC':
            assert np.allclose(sample.spx,[r.d5,r.d10],atol=.0001)
    # Held-to-expiry ledgers never roll a day-30 weekend into the next month.
    expiry=table('expiry_paths',['entry','expiry'])
    end=GRID[GRID.searchsorted(expiry.entry+pd.Timedelta(days=30),side='right')-1]
    assert end.equals(pd.DatetimeIndex(expiry.expiry))
    assert np.isclose(expiry.put,expiry.put_out-expiry.put_in,equal_nan=True,atol=1e-6).all()
    print('Checked',len(paths),'event paths and',len(expiry),'expiry records, including turn legs')


if __name__=='__main__':
    quick_checks()
