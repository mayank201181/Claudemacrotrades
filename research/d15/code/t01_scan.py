"""Rebuild payroll paths and paired descriptive tables. Run t01_inputs and t01_marks first."""
import json
from io import StringIO
import numpy as np
import pandas as pd
import pandas_market_calendars as mc

import common
from t01_calendar import events
from t01_inputs import C33, D, WORK, readgit, sources
from t01_marks import START, END, SYMBOLS

CODES = dict(USDJPY='097741',EURUSD='099741',Gold=None,TU='042601',TY='043602')
WINDOWS = {
    'h1':'08:30− to 09:30 NY, 60m',
    'to_c':'09:30 NY to C0, same session',
    'c1':'C0 to C1, 1 session',
    'c2':'C0 to C2, 2 sessions',
    'day2':'C1 to C2, 1 session',
    'after1':'09:30 NY to C1, next close',
    'after2':'09:30 NY to C2, second following close',
    'total0':'08:30− NY to C0, same session',
    'total1':'08:30− NY to C1, next close',
    'total2':'08:30− NY to C2, second following close',
    'daily':'prior close to C0, 1 session',
}
GROUPS = ['miss','beat','ordinary','all']
CUTS = dict(w5=0,w21=0,ma50=0,ma200=0,rv=1,y5=0,y21=0,pos=0,pctile=50)
USD = 'USDJPY'


def read(asset):
    return pd.read_csv(WORK/f'{asset}_panel.csv',index_col=0,parse_dates=True)


def calc(x,asset):
    """Never count a missing intermediate close as an observed path."""
    r = x[['tape','mark','clock']].copy()
    for n in (1,2):
        r[f'd{n}'] = x.index.to_series().shift(-n)
        r[f'c{n}_clock'] = x.clock.shift(-n)
        r[f'c{n}_source'] = x.mark.shift(-n)
    ok = x.whole.eq(True) & x.p.notna() & x.h.notna()
    p = x.p.where(ok)
    h = x.h.where(ok)
    c = x.c
    prev = c.shift()
    c1 = c.shift(-1)
    c2 = c.shift(-2).where(c1.notna())
    if asset=='Gold':
        spot = x.mark.eq('XAU')
        prev = prev.where(spot.eq(spot.shift()))
        c1 = c1.where(spot.eq(spot.shift(-1)))
        c2 = c2.where(c1.notna() & spot.eq(spot.shift(-2)))
        p = p.where(x.tape.eq(x.mark))
        h = h.where(x.tape.eq(x.mark))
    # All price changes in bp of price. TU and TY never change sign to yield convention.
    r['h1'] = (h/p-1)*1e4
    r['daily'] = (c/prev-1)*1e4
    r['to_c'] = (c/h-1)*1e4
    r['c1'] = (c1/c-1)*1e4
    r['c2'] = (c2/c-1)*1e4
    r['day2'] = (c2/c1-1).where(c.notna())*1e4
    for n,level in enumerate([c,c1,c2]):
        r[f'total{n}'] = (level/p-1).where(c.notna())*1e4
        if n:
            r[f'after{n}'] = (level/h-1).where(c.notna())*1e4
    for a,b,total in [('h1','to_c','total0'),('to_c','c1','after1'),('c1','day2','c2'),
                      ('h1','after2','total2')]:
        residual = (1+r[a]/1e4)*(1+r[b]/1e4)-1-r[total]/1e4
        assert residual.abs().max()<1e-10
    assert not (r.c1.isna() & r.c2.notna()).any()
    return r


def labelled(val,cut):
    return pd.Series(np.select([val.gt(cut),val.le(cut)],['high','low'],'unknown'),index=val.index)


def bins(s):
    return pd.cut(s,[-np.inf,-50,-25,0,25,50,np.inf],
                  labels=['≤−50','(−50,−25]','(−25,0]','(0,25]','(25,50]','>50']).astype('object')


def splits(q):
    yield 'sample','full',q.index==q.index
    for k in ['jobless_sign','pay_sign','bundle','weekday','jp','fed','yen200','h1_size','yen_h1_size',
              'h1_dir','yen_h1_dir','jobs_z_bin','period_band']:
        for v,part in q.groupby(k,sort=True):
            yield k,v,q.index.isin(part.index)
    for tag,keep in [('H1 down and C0 below P',q.h1.lt(0)&q.total0.lt(0)),
                     ('H1 up and C0 above P',q.h1.gt(0)&q.total0.gt(0)),
                     ('C0 below P',q.total0.lt(0)),('C0 above P',q.total0.gt(0))]:
        yield 'closed move',tag,keep
    for k,cut in CUTS.items():
        if q[k].notna().any():
            lab = labelled(q[k],cut)
            for v in ['high','low','unknown']:
                yield k,v,lab.eq(v).to_numpy()
    for tag,keep in [('since 2019',q.index.year>=2019),
                     ('without 2021–24',~q.index.year.isin(range(2021,2025))),
                     ('C33 pair dates on misses',~((q.group=='miss')&(q.index=='2020-04-03')))]:
        yield 'period',tag,keep
    for tag,keep in [('2021–24',q.index.year.isin(range(2021,2025))),
                     ('without 2021–24',~q.index.year.isin(range(2021,2025))),
                     ('since 2019',q.index.year>=2019),('Fri',q.weekday.eq('Fri'))]:
        yield 'H1 down',tag,keep & q.h1.lt(0)
    if q.asset.iloc[0]==USD:
        for k,cut in CUTS.items():
            for label in ['high','low']:
                yield 'H1 down by '+k,label,q.h1.lt(0)&labelled(q[k],cut).eq(label)
        for k in ['jobless_sign','pay_sign','bundle','weekday','jp','fed']:
            for v in sorted(q[k].dropna().unique()):
                yield 'H1 down by '+k,v,q.h1.lt(0)&q[k].eq(v)
    if q.asset.iloc[0]=='Gold':
        yield 'clock','2014 onward',q.index.year>=2014


def stats(v,prefix=''):
    v = v[np.isfinite(v)]
    n = len(v)
    return {prefix+'n':n,prefix+'up':(v>0).sum(),prefix+'down':(v<0).sum(),
            prefix+'median_bp':np.median(v) if n else None,
            prefix+'median_abs_bp':np.median(abs(v)) if n else None}


def tabulate(q):
    records = []
    asset=q.asset.iloc[0]
    values=q[list(WINDOWS)].to_numpy()
    groups=q.group.to_numpy()
    for dim,level,flag in splits(q):
        flag=np.asarray(flag)
        masks={b:flag&(groups==b) if b!='all' else flag for b in GROUPS}
        mats={k:values[v] for k,v in masks.items()}
        for i,(w,name) in enumerate(WINDOWS.items()):
            data=dict(asset=asset,split=dim,level=level,leg=w,window=name)
            for k in GROUPS:
                data.update(stats(mats[k][:,i],k+'_'))
            records.append(data)
    return pd.DataFrame(records)


def prior(x,asset,e):
    prices=x.state_c
    early=asset in ['Gold','TU','TY']
    if early:
        # Use a common US cash-session grid for derivative state proxies only.
        grid = mc.get_calendar('NYSE').schedule(START,END).index
        prices=prices.reindex(grid)
    state=common.state(prices,CODES[asset],early=early)
    ends=prices.index.searchsorted(e.index,side='left')-1
    assert (ends>0).all()
    snap=state.iloc[ends].set_axis(e.index)
    snap['pre']=state.index[ends]
    assert (snap.pre<e.index).all()
    return snap,state.loc[END],prices


def yearlegs(asset,s,e):
    out=[]
    for day,stop in zip(e.index,s.index.searchsorted(e.index)-1):
        for k in [5,21]:
            start=stop-k
            if s.index[start].year==s.index[stop].year:
                continue
            split=s.index.searchsorted(pd.Timestamp(s.index[stop].year,1,1))-1
            def bp(i,j):
                p=s.iloc[i:j+1]
                return 1e4*(p.iloc[-1]/p.iloc[0]-1) if p.notna().all() else np.nan
            out.append([asset,day,k,s.index[start],s.index[split],s.index[stop],split-start,
                        stop-split,bp(start,split),bp(split,stop)])
    return pd.DataFrame(out,columns=['asset','release','pre_sessions','start','dec31_or_final_close',
                                     'pre_end','first_sessions','second_sessions','first_bp','second_bp'])


def drift(paths,e):
    prices=paths.copy()
    prices['group']=e.group
    index=prices.index
    valid=(index.year>=2007)&(index.year==prices.d2.dt.year)&(index<=e.index.max())
    # 08:30 to 09:30 must be intact for the conditioned control. Do not span a year end.
    rows=[]
    for era,include in [('2007–26',valid),('2021–24',index.year.isin(range(2021,2025))),
                        ('without 2021–24',~index.year.isin(range(2021,2025))),('since 2019',index.year>=2019)]:
        for cond,rule in [('all',valid),('H1 down',prices.h1.lt(0)),('H1 down ≥25 bp',prices.h1.le(-25))]:
            for which in ['all days','Fridays only']:
                filtered=prices[valid & include & rule & ((which=='all days') | (index.weekday==4))]
                for w,window in WINDOWS.items():
                    row=dict(era=era,condition=cond,calendar=which,leg=w,window=window)
                    for g in GROUPS+['other_dates']:
                        ok=filtered.group.eq(g) if g in GROUPS[:3] else (
                            filtered.group.notna() if g=='all' else filtered.group.isna())
                        row.update(stats(filtered.loc[ok,w].to_numpy(),g+'_'))
                    rows.append(row)
    return pd.DataFrame(rows)


def scan():
    e=events()
    yen=read(USD)
    e['yen200']=labelled(prior(yen,USD,e)[0].ma200,0)
    yenpaths=calc(yen,USD)
    e['yen_h1_size']=bins(yenpaths.h1).reindex(e.index)
    e['yen_h1_dir']=np.where(yenpaths.h1.reindex(e.index)<0,'down','flat/up')
    e['jobs_z_bin']=np.select([e.jobs_z.abs().ge(1),e.jobs_z.abs().lt(1)],['|z|≥1','|z|<1'],'warm-up')
    e['period_band']=np.select([e.index.year<2019,e.index.year<2021,e.index.year<2025],
                               ['2007–18','2019–20','2021–24'],'2025–26')
    recs,neighbours,targets,annual,checks=[],[],[],[],[]
    for a in SYMBOLS:
        x=read(a)
        snap,target,s=prior(x,a,e)
        paths=calc(x,a)
        q=e.join(snap).join(paths)
        q['asset']=a
        q['h1_size']=bins(q.h1)
        q['h1_dir']=np.select([q.h1.lt(0),q.h1.gt(0),q.h1.eq(0)],['down','up','flat'],'missing')
        q['state_asset']=SYMBOLS[a]
        q['pos_contract']=CODES[a]
        assert not (q.d2.dt.year.ne(q.index.year) & q.d2.notna()).any()
        # No outcome field participates in distance. Keep distinct payroll scenarios.
        for scenario in ['all','miss','beat','ordinary']:
            subset=q if scenario=='all' else q[q.group.eq(scenario)]
            subset=subset.dropna(subset=['c1','c2'])
            near=common.nearest(subset,target).assign(scenario=scenario)
            assert len(near)==5
            neighbours.append(near)
        annual.append(yearlegs(a,s,e))
        targets.append(dict(asset=a,as_of=END,**target.to_dict()))
        recs.append(q)
        for d in common.AUDIT:
            if d not in x.index:
                assert d.weekday()>=5 or d.day==25
                checks.append(dict(asset=a,date=d,mark='closed'))
                continue
            assert np.isfinite(x.loc[d,'c']) and np.isfinite(s.loc[d])
            checks.append(dict(asset=a,date=d,mark=x.loc[d,'mark'],time_NY=x.loc[d,'clock'],
                               state_filled=True))
    panel=pd.concat(recs)
    assert panel.shape[0]==5*239
    assert panel.loc[panel.asset.eq(USD)&panel.group.eq('miss'),'h1'].lt(0).sum()==43
    # C33 comparison restricted to measurement and date, never to longer returns.
    ref=pd.read_csv(StringIO(readgit(C33+':research/c33/moves.csv')),
                    usecols=['kind','date','market','h1_z','h1_matched_z'],parse_dates=['date'])
    ref=ref.loc[ref.kind.eq(4)&ref.market.eq(USD)].set_index('date')
    assert ref.index[ref.h1_matched_z.isna()].strftime('%F').tolist()==['2020-04-03']
    assert (np.sign(ref.h1_z)==np.sign(yenpaths.loc[ref.index,'h1'])).all()
    for name,data in [('paths',panel),('nearest',pd.concat(neighbours))]:
        data.reset_index().set_index(['asset','date']).to_csv(D/f't01_{name}.csv',float_format='%.6f')
    gold=panel.loc[panel.asset.eq('Gold')].copy()
    gc=read('Gold').yahoo
    gold['gc_daily_c2']=((gc.shift(-2)/gc-1)*1e4).where(gc.shift(-1).notna())
    gold['spot_only']=(gold.mark.eq('XAU') & gold.c1_source.eq('XAU') & gold.c2_source.eq('XAU'))
    gold[['group','c2','gc_daily_c2','spot_only']].to_csv(D/'t01_gold_check.csv',float_format='%.6f')
    t = pd.concat([tabulate(f) for f in recs],ignore_index=True)
    assert (t.miss_n+t.beat_n+t.ordinary_n==t.all_n).all()
    assert (t.miss_up+t.beat_up+t.ordinary_up==t.all_up).all()
    assert (t.miss_down+t.beat_down+t.ordinary_down==t.all_down).all()
    for k in GROUPS:
        assert (t[k+'_down']+t[k+'_up']<=t[k+'_n']).all()
    t['THIN_n1_to_9']=t.apply(lambda r:','.join(k for k in GROUPS if 0<r[k+'_n']<10),axis=1)
    for name,df in [('splits',t),('drift',drift(yenpaths,e)),('year_turn',pd.concat(annual)),
                    ('audit',pd.DataFrame(checks)),('targets',pd.DataFrame(targets))]:
        df.to_csv(D/f't01_{name}.csv',index=False,float_format='%.4f')
    ledger=[json.loads((WORK/(item[0]+'.json')).read_text()) for item in sources()]
    assert all(x['url']==y[1] for x,y in zip(ledger,sources()))
    pd.DataFrame(ledger).to_csv(D/'t01_sources.csv',index=False)
    print(t[(t.split=='sample') & t.leg.isin(['h1','to_c','c1','c2'])].to_string(index=False))
    return panel

if __name__=='__main__':
    scan()
