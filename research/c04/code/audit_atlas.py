"""Independent full scan in chronological order, using the source panels.

Deliberately no imports of production search, distance or outcome code.
Only the compressed input receipt is read from the public release.
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np
from numba import njit
import pandas as pd

KEY={'NKY':'N225','GOLD':'GOLD_FUT'}
BAG=['SPX','DXY','US10Y','BRENT','GOLD','VIX']
RATE={'US2Y','US10Y','US2Y10Y','JP10Y','UK10Y'}
H=(5,10,20,60)


@njit(cache=True)
def chronological(x,index,width):
    # x[i] is a normalized historical path, ending at zero. x[-1] is today.
    n,m,k=x.shape
    result=np.empty((n-1,3))
    prev=np.full(m+1,np.inf)
    curr=np.full(m+1,np.inf)
    for ix in range(n-1):
        prev[:]=np.inf
        prev[0]=0.
        ss=0.
        for i in range(m):
            start=max(0,i-width)
            end=min(i+width+1,m)
            curr[start]=np.inf
            if end<m:
                curr[end+1]=np.inf
            for j in range(start,end):
                u=0.
                for a in range(k):
                    u+=(x[ix,i,a]-x[-1,j,a])**2
                curr[j+1]=u+min(prev[j],curr[j],prev[j+1])
                if i==j:
                    ss+=u
            prev,curr=curr,prev
        corr=0.
        for a in range(k):
            z=x[ix,:,a]
            y=x[-1,:,a]
            dz=z-z.mean()
            dy=y-y.mean()
            denom=np.sqrt((dz*dz).sum()*(dy*dy).sum())
            if denom==0:
                corr=-np.inf
                break
            corr+=(dz*dy).sum()/denom
        result[ix,0]=np.sqrt(ss/(m*k))
        result[ix,1]=1-corr/k
        result[ix,2]=np.sqrt(prev[m]/(m*k))
    return result


def ledger(panel,w,rate):
    # Compute contiguous segment membership via a rolling worst gap.
    dates=panel.index
    changes=panel.diff()
    for a,r in zip(panel.columns,rate):
        if not r:
            changes[a]=100*changes[a]/panel[a].shift().abs()
    risk=changes.rolling(60).std().to_numpy()
    risk=np.where(risk>1e-12,risk,np.nan)
    gaps=dates.to_series().diff().dt.days
    span=max(w,60)
    t=len(dates)-1
    if t<span or gaps.iloc[-span:].max()>14 or not np.isfinite(risk[-1]).all():
        return np.empty(0,int),np.empty((0,3))
    valid=(gaps.rolling(span+60).max().shift(-60)<=14).to_numpy()
    valid[t-span-60:]=False
    valid[:span]=False
    ends=np.flatnonzero(valid & np.isfinite(risk).all(axis=1))
    q=panel.to_numpy()
    def at(e):
        e=np.r_[e,t]
        step=q[e[:,None]+np.arange(-w,1)]-q[e,None]
        step/=np.where(np.array(rate),1.,abs(q[e])/100)[:,None,:]
        return step/risk[e,None,:]
    d=np.vstack([chronological(at(e),e,min(5,max(w//10,1))) for e in np.array_split(
        ends,1+len(ends)//2000)])
    return ends,d


def load(panel,a):
    f=pd.read_csv(panel/'bars'/(KEY.get(a,a)+'.csv'),parse_dates=['date'],
                  float_precision='round_trip')
    return f.set_index('date').close.dropna().rename(a)


def swings(panels,public):
    """Independently reconstruct all dates and leg moves without using the ranker."""
    s=pd.read_csv(public/'swings.csv.gz',dtype={'window':str})
    key=['asset','window','method','rank']
    assert not s.duplicated(key).any()
    members=[]
    for prefix,source in [('','analogs_now.csv'),('BASKET · ','basket_now.csv')]:
        t=pd.read_csv(public/source,dtype={'window':str})
        t['asset']=prefix+t.asset
        members.append(t.rename(columns={'end':'match'}))
    baseline=pd.concat(members,ignore_index=True)
    joint=s[s['rank']>0].merge(baseline[key+['start','match']],on=key+['start','match'],validate='1:1')
    assert len(joint)==len(baseline)==(s['rank']>0).sum()
    cols=['net','net_chart','daily_sigma']
    axes=[]
    for field in ['high','low']:
        for leg in ['to_','from_']:
            axes.extend([leg+field,leg+field+'_chart',leg+field+'_local_sd'])
    n=0
    for asset,rows in s.groupby('asset'):
        ticker=asset.split(' · ')[-1]
        a=(pd.concat([load(panels,c) for c in BAG],axis=1,join='inner')[ticker]
           if asset!=ticker else load(panels,ticker))
        idx=a.index
        level=a.values
        rate=ticker in RATE
        for rec in rows.to_dict('records'):
            end=idx.get_loc(rec['match'])
            if rec['rank']==0:
                assert end==len(a)-1
            begin=end-rec['sessions']
            assert idx[begin].date().isoformat()==rec['start']
            assert rec['calendar_days']==(idx[end]-idx[begin]).days
            x=level[begin:end+1]
            src=level[end-60:end+1]
            sd=np.std(np.diff(src) if rate else 100*np.diff(src)/abs(src[:-1]),ddof=1)
            scale=1.0 if rate else 100.0/abs(x[-1])
            def change(i,j):
                return (x[j]-x[i])*(1 if rate else 100/abs(x[i]))
            expected=[change(0,-1),(x[-1]-x[0])*scale/sd,sd]
            for tag,op in [('high',max),('low',min)]:
                pos=list(x).index(op(x))
                assert rec[tag+'_date']==idx[begin+pos].date().isoformat()
                assert rec['since_'+tag]==end-(begin+pos)
                for i,j in [(0,pos),(pos,-1)]:
                    native=change(i,j)
                    expected.extend((native,(x[j]-x[i])*scale/sd,native/sd))
            assert np.allclose([rec[c] for c in cols+axes],expected,atol=1e-9,rtol=1e-9,equal_nan=True)
            n+=1
    return n


def verify(panels,public):
    counts=pd.read_csv(public/'search_coverage.csv',dtype={'window':str})
    single=pd.read_csv(public/'analogs_now.csv',dtype={'window':str})
    basket=pd.read_csv(public/'basket_now.csv',dtype={'window':str})
    tally=[]
    def good(k,m):
        tally.append(dict(check=k,status='PASS',detail=m))
    dates_checked=ranked=outcomes=groups=0
    for a,views in counts.groupby('asset',sort=False):
        group=a=='BASKET'
        legs=BAG if group else [a]
        table=basket if group else single[single.asset==a]
        f=pd.concat([load(panels,l) for l in legs],axis=1,join='inner')
        rates=[l in RATE for l in legs]
        assert f.index.is_unique and f.index.is_monotonic_increasing
        calendar=f.index.strftime('%Y-%m-%d').to_numpy()
        for label,methods in views.groupby('window',sort=False):
            w=methods.sessions.iloc[0]
            if pd.isna(w):
                assert not methods.retained.sum()
                continue
            w=int(w)
            if label=='turn':
                pivot=f.iloc[len(f)-w-11:len(f)-w+10,0]
                assert pivot.iloc[10]==(pivot.max() if methods.turn.iloc[0]=='high' else pivot.min())
            ends,d=ledger(f,w,rates)
            dates_checked+=len(ends)
            for m,code in enumerate(('vol','shape','dtw')):
                v=methods[methods.method==code].iloc[0]
                g=table[(table.window==label)&(table.method==code)]
                assert len(g)==v.retained*len(legs)
                assert np.isfinite(d[:,m]).sum()==v.eligible,(a,label,code,v.eligible,len(ends))
                picks=[]
                for ix in np.argsort(d[:,m],kind='stable'):
                    e=ends[ix]
                    if np.isfinite(d[ix,m]) and all(abs(e-p)>=60 for p in picks):
                        picks.append(e)
                        if len(picks)==5:
                            break
                assert len(picks)==v.retained
                for rank,e in enumerate(picks,1):
                    gg=g[g['rank']==rank]
                    assert set(gg.asset)==set(legs)
                    assert (gg.end==calendar[e]).all() and (gg.start==calendar[e-w]).all(),(a,label,code,rank,gg.end.tolist(),calendar[e])
                    assert e+60<len(calendar)-1-max(w,60)
                    ix=np.searchsorted(ends,e)
                    col=gg.iloc[0]
                    assert np.allclose([col.vol_rms,1-col.correlation,col.dtw_rms],d[ix],atol=3e-8,rtol=2e-8)
                    assert np.isclose(col.distance,d[ix,m],atol=3e-8,rtol=2e-8)
                    ranked+=1
                    for row in gg.itertuples():
                        x=f[row.asset].to_numpy()
                        is_rate=row.asset in RATE
                        block=x[e-60:e+1]
                        s=np.std(np.diff(block)*(1 if is_rate else 100/np.abs(block[:-1])),ddof=1)
                        assert np.isclose(row.daily_vol,s,rtol=1e-8)
                        fixed=x[e:e+61].min()<=0
                        for h in H:
                            q=x[e:e+h+1]
                            paths=(q-q[0])*(1 if is_rate else 100/abs(q[0]))
                            peak,trough=np.maximum.accumulate(q),np.minimum.accumulate(q)
                            dd=((q-peak)*(1 if is_rate else 100/(abs(q[0]) if fixed else peak))).min()
                            up=((q-trough)*(1 if is_rate else 100/(abs(q[0]) if fixed else trough))).max()
                            keys=('next','next_vol','min','max','drawdown','runup','drawdown_vol','runup_vol')
                            z=s*np.sqrt(h)
                            reference=[paths[-1],paths[-1]/z,paths.min(),paths.max(),dd,up,dd/z,up/z]
                            vals=[getattr(row,k.split('_')[0]+'_'+str(h)+('_vol' if '_' in k else '')) for k in keys]
                            assert np.allclose(reference,vals,rtol=2e-9,atol=1e-9)
                            assert calendar[e+h]==getattr(row,'expiry_'+str(h))
                            outcomes+=1
                groups+=1
    good('Independent search',f'{dates_checked:,} eligible paths scored from earliest to latest separately for each window, including turns and the basket.')
    good('Top five and distance',f'{ranked:,} ordered endpoints in {groups:,} search groups matched across all distances. Absolute tolerance 3e-8 plus 2e-8 relative for independent rolling SD and reverse time summation.')
    good('Separation','Each match and its full 60-observation continuation end strictly before the live path and volatility interval. Selected endpoints at least 60 apart.')
    good('Outcomes',f'{outcomes:,} leg-horizons checked for dates, native and scaled moves, extrema, drawdown and run-up. Tolerance 1e-9 plus 2e-9 relative for CSV rounding.')
    for label,table in [('analogs',single),('basket',basket)]:
        from_csv=pd.read_csv(public/(label+'_spread.csv'),dtype={'window':str})
        for h in H:
            agg=table.groupby(['asset','window','method'])[f'next_{h}'].agg(['min','median','max','count',lambda s:(s>0).sum()])
            ref=from_csv[from_csv.horizon==h].set_index(['asset','window','method']).reindex(agg.index)
            assert np.allclose(agg.to_numpy(),ref[['minimum','median','maximum','n','up']].to_numpy(),atol=1e-8,rtol=3e-9)
        good(label+' summaries',f'{len(from_csv):,} groups independently checked for n, higher, median and range.')
    if (public/'swings.csv.gz').exists():
        n=swings(panels,public)
        good('Swing timing and amplitudes',f'{n:,} complete lookbacks. Both extremes, observation ages, calendar spans and local change scales independently reconciled.')
    return tally


def compare(out,twin):
    def digest(base):
        return {str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.glob('**/*')
                if p.is_file() and p.name not in {'checks.csv','wide_checks.csv','wide_flags.csv'} and 'wide' not in p.relative_to(base).parts}
    x,y=digest(out),digest(twin)
    assert x==y,[k for k in set(x)|set(y) if x.get(k)!=y.get(k)]
    return dict(check='Raw replay',status='PASS',detail=f'{len(x)} public files, including chart bytes and HTML, identical on two independent builds from the same downloads.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('panels',type=Path)
    p.add_argument('public',type=Path)
    p.add_argument('--twin',type=Path)
    opts=p.parse_args()
    results=verify(opts.panels,opts.public)
    if opts.twin:
        results.append(compare(opts.public,opts.twin))
    print(pd.DataFrame(results).to_string(index=False))
    pd.DataFrame(results).to_csv(opts.public/'checks.csv',index=False)
