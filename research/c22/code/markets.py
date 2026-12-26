"""Aggregate checked-in event quotes. All returns end by that day's stated close."""
import numpy as np
import pandas as pd

from replay import read
from calendar_data import save
from evidence import walk
from transforms import signed_multiplier
from design import RULES

WINDOWS=['prior_drift','m30','m60','eod','cc']
ID=['release','period','time_utc']
PRIMARY={k:r[0].name for k,r in RULES.items()}


def quotes():
    x=read('market_events')
    y=read('daily_events')
    assert not x.duplicated(['asset','time_utc']).any()
    assert not y.duplicated(['asset','time_utc']).any()
    assert not set(x.asset)&set(y.asset)
    a=pd.concat([x,y],ignore_index=True)
    a=a.merge(read('event_calendar'),on='time_utc',validate='many_to_one')
    return a


def orient(a,s,fields=WINDOWS):
    m=np.array([signed_multiplier(k,r) for k,r in zip(a.asset,a.release)])
    a=a.copy()
    a[fields]=a[fields].mul(s*m,axis=0)
    return a


def summarize(a,keys,fields):
    z=a.groupby(keys,dropna=False,observed=True)[fields].agg(['count','mean','median'])
    z.columns=[k+'_'+t for k,t in z.columns]
    return z.reset_index()


def prices(x):
    # medians of raw price changes, not multiplied by a directional call.
    x=x[x.model.eq('unbiased')&x.surprise.notna()]
    s=x.surprise
    rows=[]
    for label,m in [('all',s.notna()),('ordinary',s.abs()<x.sd),('beat',s>0),('miss',s<0),('exact',s.eq(0)),
                    ('big_above',s>=x.sd),('big_below',s<=-x.sd),('no_other_flag',x.simultaneous.isna()&~x.joint_gdp_pce),
                    ('joint_gdp_pce',x.joint_gdp_pce)]:
        rows.append(x[m].assign(group=label))
    q=pd.concat(rows)
    fields=WINDOWS+['quiet30','quiet60','quiet_close']
    base=summarize(q,['release','asset','group'],fields)
    absolute=summarize(q.assign(**{k:q[k].abs() for k in fields}),['release','asset','group'],fields)
    save(base,'market_releases')
    save(absolute,'market_magnitude')


def calls(x):
    y=x[x.lean.ne(0)&x.surprise.notna()].copy()
    y['result']=np.select([y.surprise*y.lean>0,y.surprise*y.lean<0],['right','wrong'],default='exact')
    y['side']=y.lean
    y['reference']=y.model.eq(y.release.map(PRIMARY))
    y['big']=y.surprise.abs()>=y.sd
    y=orient(y,y.lean)
    y['size']='all'
    grouped=pd.concat([y,y.assign(side=0),y[y.big].assign(size='big',side=0),
                       y[y.surprise.abs()<y.sd].assign(size='ordinary',side=0)])
    cols=['release','model','asset','size','side','result']
    z=summarize(grouped,cols,WINDOWS)
    save(z,'market_calls')
    return y


def prepricing(y):
    d=read('input_drift')
    k=ID+['model','asset']
    assert not d.duplicated(k+['anchor']).any()
    raw=y.merge(d[k+['anchor','sessions','move']],on=k)
    # y already has oriented returns. Only orient raw pre-move here.
    raw=orient(raw,raw.lean,['move'])
    raw['span']=np.where(raw.sessions<=2,'short','long_spot')
    raw['aligned']=np.where(raw.move>0,'aligned','other')
    raw['aligned_share']=raw.move.gt(0).astype(float)
    raw['right']=raw.result.eq('right').astype(float)
    cols=['release','model','asset','anchor','span','aligned','result']
    # Main price test is by pre-move. Additional right/wrong split for every model.
    grouped=pd.concat([raw.assign(result='all'),raw.assign(aligned='all'),raw.assign(aligned='all',result='all')])
    summary=summarize(grouped,cols,['move','aligned_share','right','m30','m60','eod'])
    save(summary,'pricing')
    return raw


def fading():
    x=read('rounding_events')
    x=x[x.bucket.ne('missing')]
    q=read('market_events')
    q=q[q.asset.isin(['TU','TY','TNX'])]
    a=x.merge(q,on='time_utc')
    other={'core_m':'headline_m','headline_m':'core_m','core_y':'core_m','headline_y':'headline_m',
           'pce_m':'pce_y','pce_y':'pce_m','gdp':'deflator'}
    companion=x.set_index(['release','time_utc']).surprise.to_dict()
    prices=read('gdp_concurrent').query('item=="deflator"')
    companion.update({('deflator',r.time_utc):r.surprise for r in prices.itertuples()})
    a['companion_name']=a.release.map(other)
    a['companion']=[companion.get((r.companion_name,r.time_utc),np.nan) for r in a.itertuples()]
    a['agree']=np.select([a.companion.isna(),a.companion.eq(0),a.surprise*a.companion>0],
                         ['missing','flat','same'],default='other')
    b=a[a.bucket.ne('exact')].copy()
    b=orient(b,np.sign(b.surprise),['m30','m60','eod'])
    save(b[ID+['asset','bucket','surprise','true_gap','companion_name','companion','agree','m30','m60','eod']],'yield_event_paths')
    rows=[]
    for (release,asset,bucket),g in b.groupby(['release','asset','bucket']):
        for w in ['m30','m60']:
            for sample,h in [('all',g),('no_opposition',g[g.agree.isin(['flat','same'])])]:
                h=h.dropna(subset=[w,'eod'])
                first=h[h[w]>0]
                rows.append(dict(release=release,asset=asset,bucket=bucket,sample=sample,initial=w,
                    n=len(h),median_initial=h[w].median(),median_close=h.eod.median(),
                    median_paired_change=(h.eod-h[w]).median(),mean_paired_change=(h.eod-h[w]).mean(),
                    absolute_shrink=(h.eod.abs()<h[w].abs()).sum(),
                    initially_aligned=len(first),fades=(first.eod<first[w]).sum(),
                    flat_or_reverses=(first.eod<=0).sum(),reverses=(first.eod<0).sum(),
                    initial_if_aligned=first[w].median(),close_if_aligned=first.eod.median(),
                    paired_if_aligned=(first.eod-first[w]).median()))
    save(pd.DataFrame(rows),'yield_fade')


def gdp_follow(q):
    # Unthresholded sign, not a separate trade rule. Price drift is only a proxy
    # for incorporation. For NY include a separate longer vintage-date spot window.
    e=read('gdp_events')
    e=e[e.stage.eq('final')].copy()
    e['release']='gdp'
    e['model']=e.series
    e['side']=np.sign(e.gap.round(10))
    e=e[e.side.ne(0)]
    z=e.merge(q,on='time_utc')
    a=orient(z,z.side)
    a['result']=np.where(a.raw_right,'right',np.where(a.actual.eq(a.consensus),'exact','wrong'))
    d=read('input_drift')
    d=d[d.release.eq('gdp')]
    r=a.merge(d[ID+['asset','model','anchor','move','sessions']],on=ID+['asset','model'])
    r=orient(r,r.side,['move'])
    # The prior close column is common to both models, independently of input age.
    a['align']=a.prior_drift.gt(0).astype(float).where(a.prior_drift.notna())
    a['follows']=a.m30.gt(0).astype(float).where(a.m30.notna())
    sets=[a.assign(result='all',part='all'),a.assign(part='all'),
          a[a.paired].assign(result='all',part='both'),a[~a.joint_gdp_pce].assign(result='all',part='separate'),
          a[a.year.ge(2022)].assign(result='all',part='since_2022')]
    save(summarize(pd.concat(sets),['series','asset','part','result'],WINDOWS+['align','follows']),'gdp_follow')
    r['align']=r.move.gt(0).astype(float)
    save(summarize(r,['series','asset','anchor'],['move','align','m30','m60','eod']),'gdp_from_input')
    s=a[a.asset.isin(['TU','TY','DX','SP500','USDJPY'])]
    save(s[['series','period','time_utc','asset','side','gap','result','joint_gdp_pce','prior_drift','m30','m60','eod']],'gdp_market_paths')


def markets():
    p=walk()
    p=p[p.run.eq('all')&p.benchmark.eq('consensus')&p.surprise.notna()]
    p=p[~p.model.str.endswith(('_revised','_day26','_unadjusted'))]
    q=quotes()
    x=p.merge(q,on='time_utc')
    prices(x)
    y=calls(x)
    prepricing(y)
    fading()
    gdp_follow(q)


if __name__=='__main__':
    markets()
