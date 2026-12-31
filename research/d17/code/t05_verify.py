"""Independent arrays for the correction clock, all event returns, layers and December attribution."""
import argparse
from math import comb
import numpy as np
import pandas as pd
from common import D, END, daily

def read(name):
    return pd.read_csv(D/'cases'/f't05_{name}.csv')

def assert_clock(s,v):
    cases=read('cases')
    summary=read('summary')
    # Partition at rolling records, independently of the streaming signal engine.
    top=s.rolling(252).max()
    cycle=s.eq(top).cumsum()
    floor=s.groupby(cycle).cummin()
    fresh=s.le(top*.9) & s.lt(floor.shift())
    # A renewed low replaces the prior one before the below-threshold test.
    dates=s.index
    seen=fresh.cumsum()
    j=pd.Series(np.arange(len(s)),index=dates)
    age=j-j.where(fresh).ffill()
    age=age.where(s.ge(floor.where(fresh).ffill()))
    # Include the first fresh record close if reached within 10 sessions and then retire.
    last_cycle=cycle.where(fresh).ffill()
    ok=cycle.shift().eq(last_cycle) & age.between(1,10)
    candidates=read('candidates')
    expected=list(dates[ok&v.notna()].strftime('%Y-%m-%d'))
    actual=candidates.loc[candidates.eligible,'date'].tolist()
    assert expected==actual, (set(actual)^set(expected))
    by_rule={}
    for rule,k in [('lt17',pd.Series(17.,index=dates)),('ltmed',v.rolling(252).median().round(3))]:
        hits=(v<k)&ok
        allhits=j[hits].groupby(seen[hits]).min().values
        first=j[hits].groupby(last_cycle[hits]).min().values
        rows=cases[cases.rule.eq(rule)]
        assert list(dates[allhits].strftime('%Y-%m-%d'))==rows.date.to_list()
        assert list(dates[first].strftime('%Y-%m-%d'))==rows.loc[rows.primary,'date'].to_list()
        assert rows.low_dd.le(-10.).all() and rows.age.between(1,10).all()
        by_rule[rule]=first
        for i in allhits:
            q=rows.loc[rows.date.eq(str(dates[i].date()))].iloc[0]
            assert q.low_date==str(dates[i-int(age.iloc[i])].date())
            assert q.cut==k.iloc[i] and v.iloc[i]==q.vix and q.vix<q.cut
        # Check non-overlapping correction counts and event vs post-low medians from raw returns.
        for h in (5,10,21,63):
            r=100*(s.shift(-h)/daily('^GSPC').open.reindex(s.index).shift(-1)-1)
            a=r.iloc[first].dropna()
            b=r[ok&v.notna()&k.notna()].dropna()
            t=summary[(summary.rule==rule)&(summary.era=='all')&(summary.h==str(h))&(summary.base=='post_low')].iloc[0]
            assert (len(a),len(b),a.gt(0).sum(),b.gt(0).sum())==(t.n,t.base_n,t.spx_up,t.base_spx_up)
            np.testing.assert_allclose([a.median(),b.median()],[t.spx_median_pct,t.base_spx_median_pct],atol=1e-7)
    return by_rule

def check_prices(hist,v):
    w=read('windows')
    legs=read('legs')
    for r in pd.concat([w,read('live')]).itertuples():
        if r.status=='pending':
            assert r.end>'2026-12-30' and pd.isna(r.rv) and pd.isna(r.spx_pct)
            continue
        p=hist.loc[r.vol_start:r.end]
        assert len(p)==r.sessions+1
        rv=100*np.sqrt(252*np.mean(np.diff(np.log(p.close.to_numpy()))**2))
        px=hist.loc[r.spx_start,r.spx_entry]
        ret=100*(p.close.iloc[-1]/px-1)
        delta=v.loc[r.end]-v.loc[r.vol_start]
        np.testing.assert_allclose([r.rv,r.spx_pct,r.vix_delta,r.rv_minus_vix],
                                   [rv,ret,delta,rv-v.loc[r.vol_start]],rtol=1e-7,atol=1e-7)
        if r.h=='30cal':
            cut=pd.Timestamp(r.date)+pd.Timedelta(days=30)
            assert hist.loc[:cut].index[-1]==pd.Timestamp(r.end)
            fixed=100*np.sqrt(365/30*np.sum(np.diff(np.log(p.close.to_numpy()))**2))
            np.testing.assert_allclose([r.calendar_rv,r.calendar_gap],[fixed,fixed-v.loc[r.vol_start]],atol=1e-7)
    a=legs[legs.leg=='to_Dec'].set_index(['date','h']).sort_index()
    b=legs[legs.leg=='from_Dec'].set_index(['date','h']).sort_index()
    assert a.index.is_unique and a.index.equals(b.index)
    assert (a.end==b.vol_start).all()
    active=b.status.eq('complete')
    a=a[active]
    b=b[active]
    assert (a.end.str.endswith(('12-29','12-30','12-31'))).all()
    px=np.where(a.sessions.to_numpy()>0,a.spx_entry_px,b.spx_entry_px)
    np.testing.assert_allclose((1+a.spx_pct/100)*(1+b.spx_pct/100),b.spx_end_px/px,atol=1e-7)
    np.testing.assert_allclose(a.vix_delta+b.vix_delta,b.vix_end-a.vix_start,atol=1e-7)
    var=np.r_[0.,np.cumsum(np.diff(np.log(hist.close.to_numpy()))**2)]
    endpoints=hist.index.get_indexer(pd.to_datetime(b.end))
    origins=hist.index.get_indexer(pd.to_datetime(a.vol_start))
    assert ((endpoints-origins)==(a.sessions+b.sessions).values).all()
    np.testing.assert_allclose(a.rv.fillna(0)**2*a.sessions+b.rv**2*b.sessions,
                               252e4*(var[endpoints]-var[origins]),rtol=1e-7,atol=1e-6)
    z=a.index.get_level_values('h')=='30cal'
    np.testing.assert_allclose((a.calendar_variance_piece+b.calendar_variance_piece)[z],
                               (365/30*1e4*(var[endpoints]-var[origins]))[z],atol=1e-6)
    print('Event prices and year-end attribution',len(w),'windows,',len(a),'closed crossing pairs')

def check_linked():
    from scan_inputs import credit, rates, fx, dxy
    q=pd.concat([read('cases'),read('monitor')],ignore_index=True)
    y=fx('USDJPY')
    a=y*fx('AUDUSD')
    h=credit()
    t=rates()
    g=dxy()
    vv=daily('^VVIX').close
    for z in q.itertuples():
        assert pd.Timestamp(z.treasury_date)==t.loc[:pd.Timestamp(z.date)-pd.Timedelta(days=1)].index[-1]
        assert z.hy_date==str(h.index[h.index.get_loc(z.date)-2].date())
        assert z.hy_low_date==str(h.index[h.index.get_loc(z.low_date)-2].date())
        np.testing.assert_allclose(100*(h.loc[z.hy_date]-h.loc[z.hy_low_date]),z.hy_change,atol=1e-6)
        for k,name in [(y,'usdjpy_change'),(a,'audjpy_change')]:
            series=k.loc[z.low_date:z.date]
            if series.isna().any():
                assert pd.isna(getattr(z,name))
            else:
                assert abs(100*(series.iloc[-1]/series.iloc[0]-1)-getattr(z,name))<1e-6
        if pd.notna(z.vvix_change):
            np.testing.assert_allclose(vv.loc[z.date]-vv.loc[z.low_date],z.vvix_change,atol=.0001)
        np.testing.assert_allclose(t.Y10.loc[:z.treasury_date].tail(50).mean(),z.ten50,atol=1e-6)
        np.testing.assert_allclose(g.loc[:z.date].tail(50).mean(),z.dxy50,atol=1e-6)
        np.testing.assert_allclose(t.slope_bp.loc[z.treasury_date],z.slope_bp,atol=1e-6)

def check_chance():
    tests=0
    for name in ('summary','alternatives','layers','splits','turns'):
        df=read(name)
        for r in df.itertuples():
            assert 0<=r.n<=r.base_n
            if r.n==0 or r.n==r.base_n:
                continue
            for k in ('spx_up','vix_up','rv_under'):
                tests+=1
                wins=getattr(r,k)
                big=getattr(r,'base_'+k)
                mass=[comb(big,i)*comb(r.base_n-big,r.n-i)/comb(r.base_n,r.n) for i in range(r.n+1)]
                p=min(1,2*min(sum(mass[:wins+1]),sum(mass[wins:])))
                assert abs(p-getattr(r,k+'_p'))<1e-7
                assert abs(min(1,p*r.screen_tests)-getattr(r,k+'_adj'))<1e-7
    assert tests==df.screen_tests.iloc[0]
    print('Exact finite-population tails',tests)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--raw',action='store_true',help='also check long FX, HY, DXY and rates')
    args=parser.parse_args()
    x=daily('^GSPC').loc['1987':]
    v=daily('^VIX').close.round(2).reindex(x.index)
    assert x.index[-1]==END
    result=assert_clock(x.close,v)
    check_prices(x,v)
    check_chance()
    if args.raw:
        check_linked()
    print('Scan 5 verified', {k:len(v) for k,v in result.items()},'raw linked checks',args.raw)
