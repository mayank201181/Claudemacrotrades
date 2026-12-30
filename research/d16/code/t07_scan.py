"""Fixed month-end anchors. No substitution of realised sales for forecast supply."""
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.stats import binom
from common import state,tff,nearest,FIELDS
from t07_market import I,ALL,CACHE_FILE,OUT,ROOT,END,CODES
from t07_freeze import CAL,PRESS,sha256

SIGNATURE='c50b448cf40b883ce73b3b19c27d20ba987334faa9d2950d7388a528192c19f9'
assert sha256(CAL.read_bytes()+PRESS.read_bytes()).hexdigest()==SIGNATURE
events=pd.read_csv(CAL,parse_dates=['start','S1','S5','S10','week_mon','week_fri','jobs_date'])
events['year']=events.month.str[:4].astype(int)
events['kind']=np.select([events.event=='labor',events.month.str.endswith('-01')],['Labor','Jan'],default='Others')
events['date']=events.S1
p=pd.read_pickle(CACHE_FILE)
assert p.index.equals(I)
CODES=dict(CODES)
MAIN=['Y10','Y30','Curve','Swap10','Swap30','Baa','Aaa','IG','LIB10','LIB30','OIS10','OIS30']
ALT={'Y30direct':'020604','Y30fed':'020604','CurveFed':'020604','F15_10':'043602','F15_30':'020604',
     'evirtz_10':'043602','evirtz_30':'020604'}
CODES.update(ALT)
H=(1,2,5,10)
ALLASSETS=MAIN+list(ALT)


def save(df,name):
    df.to_csv(OUT/('t07_'+name+'.csv'),index=False,float_format='%.7g')


def select(a,yr):
    if not a.startswith('Swap'):
        return a
    return ('LIB' if yr<=2021 else 'OIS')+a[-2:]


@lru_cache(None)
def prior(a):
    z=state(p[a],CODES[a],yield_asset=True)
    z['leg5']=np.nan
    z['legacy_swap']=np.nan
    if a=='Curve':
        z['leg5']=tff('044601').pos.reindex(I,method='ffill')
    if a=='LIB10':
        # Discontinued CFTC 10y swap contract. Never extend the last release.
        r=tff('246602')
        z['legacy_swap']=r.pos.reindex(I,method='ffill',tolerance=pd.Timedelta('8d')).where(I<=r.index.max())
    return z


def panel():
    combined=[]
    planned=[]
    for a in ALLASSETS:
        q=events.copy()
        q['asset']=a
        q['series']=[select(a,y) for y in q.year]
        q['pre_close']=np.nan
        q['proxy_30']=False
        for source,ix in q.groupby('series').groups.items():
            starts=pd.DatetimeIndex(q.loc[ix,'start'])
            s=prior(source).reindex(starts)
            x=p[source]
            q.loc[ix,'pre_close']=x.reindex(starts).values
            q.loc[ix,s.columns]=s.values
            for n in H:
                y=(100*x.diff(n).shift(-n)).where(x.rolling(n+1).count().shift(-n).eq(n+1)).round(6)
                q.loc[ix,'bp'+str(n)]=y.reindex(starts).values
            if source in ('Y30','Curve','Y30fed','CurveFed','LIB30','F15_30'):
                m=p.Y30direct.isna().rolling(11).max().shift(-10).reindex(starts)
                q.loc[ix,'proxy_30']=m.eq(1).values
        combined.append(q)
        code=select(a,2027)
        current=prior(code).loc[END].to_dict()
        planned.append(dict(asset=a,source=code,as_of=END,latest_mark=p[code].last_valid_index(),
                            value_pct=p[code].loc[END],**current))
    paths=pd.concat(combined,ignore_index=True)
    now=pd.DataFrame(planned).set_index('asset')
    save(paths[['kind','asset','series','month','start','date','pre_close','w5','w21','ma50','ma200','rv',
                'y5','y21','pos','pctile','leg5','legacy_swap']],'pre')
    save(now.reset_index(),'current')
    save(paths[['kind','asset','series','proxy_30','month','start','S1','S5','S10','jobs_5','jobs_week',
                'distance_10y_MA50_bp','status','bp1','bp2','bp5','bp10']],'paths')
    # January starts at the December turn. The first leg of every mature window is exactly zero.
    jj=paths[(paths.kind=='Jan')&paths.asset.isin(MAIN)].copy()
    jj['turn']=jj.start
    jj['to_turn_bp']=np.where(jj.pre_close.notna(),0.,np.nan)
    save(jj[['month','asset','start','turn','to_turn_bp','S5','bp5','S10','bp10']].rename(
        columns={'bp5':'turn_to_S5_bp','bp10':'turn_to_S10_bp'}),'turn')
    return paths,now


def buckets(f,a):
    yield ('none','all',np.ones(len(f),bool))
    for col in ('distance_10y_MA50_bp','jobs_5','jobs_week','jobs_10'):
        if col.startswith('jobs'):
            yield col,'yes',f[col].values
            yield col,'no',~f[col].values
        else:
            yield col,'above',f[col].gt(0).values
            yield col,'below',f[col].lt(0).values
    if a not in MAIN:return
    for jobs in (True,False):
        for positive in (True,False):
            sign='above' if positive else 'below'
            flag=f.distance_10y_MA50_bp.gt(0) if positive else f.distance_10y_MA50_bp.lt(0)
            yield 'jobs5_and_10y',('yes_' if jobs else 'no_')+sign,(flag&f.jobs_5.eq(jobs)).values
    for col in FIELDS+['leg5','legacy_swap']:
        if f[col].isna().all():continue
        cut={'pctile':50,'rv':1}.get(col,0)
        for name,flag in [('>'+str(cut),f[col]>cut),('<'+str(cut),f[col]<cut),
                          ('='+str(cut),f[col]==cut),('unknown',f[col].isna())]:
            if flag.any() or name[0] in '<>':
                yield col,name,flag.values


def metrics(x,m,prefix):
    z=x[m&np.isfinite(x)]
    n=len(z)
    k=int(np.sum(z>0))
    down=int(np.sum(z<0))
    vals=dict(n=n,up=k,down=down,flat=n-k-down,up_rate=k/n if n else np.nan,
              median_bp=np.median(z) if n else np.nan)
    return {prefix+label:v for label,v in vals.items()}


def summarize(paths):
    rows=[]
    for a,f in paths.groupby('asset',sort=False):
        month=f.kind.ne('Labor').to_numpy()
        jan=f.kind.eq('Jan').to_numpy()
        others=f.kind.eq('Others').to_numpy()
        labor=f.kind.eq('Labor').to_numpy()
        for split,side,group in buckets(f,a):
            for h in (H if split=='none' else (5,10)):
                x=f['bp'+str(h)].values
                r=dict(asset=a,split=split,bucket=side,h=h,window=f'last prior close to S{h}')
                for label,m in [('jan_',jan),('other_',others),('labor_',labor),('all_',month)]:
                    r.update(metrics(x,m&group,label))
                n,k,b=r['jan_n'],r['jan_up'],r['all_up_rate']
                r['tail']=((binom.sf(k-1,n,b) if k/n>=b else binom.cdf(k,n,b)) if n else np.nan)
                r['delta_pp']=100*(r['jan_up_rate']-b)
                r['jan_minus_other_bp']=r['jan_median_bp']-r['other_median_bp']
                rows.append(r)
    z=pd.DataFrame(rows)
    core=z.split.isin(['none','distance_10y_MA50_bp','jobs_5','jobs_week','jobs_10','jobs5_and_10y'])
    save(z[core],'comparison')
    save(z[~core],'state')


def neighbors(paths,now):
    # Same five Treasury setups across all outcomes, plus own-market nearest where observable.
    cases=paths[(paths.kind=='Jan')&(paths.status=='complete')].copy()
    groups={a:f.copy() for a,f in cases.groupby('asset')}
    rows=[]
    for focus in ['Y10']+[a for a in MAIN if a!='Y10']:
        q=groups[focus]
        if pd.isna(now.loc[focus,'value_pct']):continue
        result=nearest(q,now.loc[focus])
        for rank,(_,s) in enumerate(result.iterrows(),1):
            sample=cases[(cases.date==s.date)&(cases.asset.isin(MAIN) if focus=='Y10' else cases.asset.eq(focus))]
            for row in sample.itertuples():
                rows.append(dict(as_of=END,match_market=focus,rank=rank,distance=s.distance,
                                 blocks=s.blocks,asset=row.asset,start=row.start,signal=row.S1,S5=row.S5,
                                 bp5=row.bp5,S10=row.S10,bp10=row.bp10))
    save(pd.DataFrame(rows),'nearest')
    # Last fully observed setup gives an additional set of own-market neighbours on expired inputs.
    pairs=[]
    for a in MAIN:
        g=groups[a]
        recorded=g[g.pre_close.notna()].sort_values('date')
        if len(recorded)<2:continue
        target=recorded.iloc[-1]
        earlier=recorded.iloc[:-1]
        for j,(_,s) in enumerate(nearest(earlier,target).iterrows(),1):
            pairs.append(dict(asset=a,reference_january=target.date,reference_state=target.start,rank=j,
                              blocks=s.blocks,distance=s.distance,start=s.start,S5=s.S5,bp5=s.bp5,S10=s.S10,bp10=s.bp10))
    save(pd.DataFrame(pairs),'last_complete_peers')


if __name__=='__main__':
    paths,now=panel()
    summarize(paths)
    neighbors(paths,now)
    print(now.loc[['Y10','Y30','Curve','IG','Baa','OIS10','OIS30']].to_string())
