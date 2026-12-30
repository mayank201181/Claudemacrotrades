"""Strict non-overlapping signal and response, NY and native clocks. No forecast fitting."""
from hashlib import sha256

import numpy as np
import pandas as pd
from scipy.stats import binom

from common import state, nearest, tff, END
from t11_sources import D, W, ASSETS, EAST, TFF, save, select, build_series

PINS={'ny_months':'a7f300a88386ae1074f3230e3fb4e1789f45a9716ba82ec699449451abf25e17',
      'dates':'363095049a3ff81358b013afeb7130ec64f6ec4e7d35c08848a131a745cc54b4'}
ATTR={'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}
HORIZONS=['next1','next2','rest_month','rest_year','after_month']


def frozen():
    for k,p in PINS.items():
        assert sha256((D/f't11_{k}.csv').read_bytes()).hexdigest()==p
    return pd.read_csv(D/'t11_dates.csv',
                       parse_dates=['prior','signal','before_last','month_end','year_end','us_date'])


def returns(x,source,rows):
    """Fail an interval if a required mark, including an interior close, is missing."""
    idx=x.index
    prices=x.to_numpy()
    missing=np.r_[0,np.isnan(prices).cumsum()]
    def loc(k):
        indices=idx.get_indexer(rows[k])
        assert np.all(indices>=0)
        return indices
    def change(i,j):
        assert np.all(i<=j) and np.all(j<len(x))
        valid=missing[j+1]==missing[i]
        d=prices[j]-prices[i] if source=='UST10' else prices[j]/prices[i]-1
        return np.where(valid,100*d,np.nan)
    a=loc('prior')
    i=loc('signal')
    m=loc('month_end')
    y=loc('year_end')
    assert np.all(i>a) and np.all(m>=i+2) and np.all(y>=m)
    assert np.all(idx[i].year==idx[y].year)
    d=change(a,i)
    assert np.isfinite(d).all()
    out=rows.copy()
    out['anchor_mark']=prices[a]
    out['signal_mark']=prices[i]
    out['opening']=d
    out['next1']=change(i,i+1)
    out['next2']=change(i,i+2)
    out['rest_month']=np.where(rows.month_complete,change(i,m),np.nan)
    out['rest_year']=np.where(rows.year_complete,change(i,y),np.nan)
    out['after_month']=np.where(rows.year_complete&(m<y),change(m,y),np.nan)
    out['month_so_far']=np.where(~rows.month_complete,change(i,m),np.nan)
    out['year_so_far']=np.where(~rows.year_complete,change(i,y),np.nan)
    out['month_sessions']=m-i
    out['year_sessions']=y-i
    out['next1_date']=idx[i+1]
    out['next2_date']=idx[i+2]
    out['signal_dec_close']=rows.prior.where(rows.prior.dt.year.lt(rows.year))
    out['to_dec_close']=np.where(rows.prior.dt.year.lt(rows.year),0.,np.nan)
    out['from_dec_close']=np.where(rows.prior.dt.year.lt(rows.year),d,np.nan)
    return out


def cases(series,q):
    cases=[]
    targets=[]
    for source,g in q[q.status=='eligible'].groupby('source',sort=False):
        asset=g.asset.iloc[0]
        s=series[source]
        code=TFF.get(asset)
        z=returns(s,source,g)
        pre=state(s,code,early=source in EAST,yield_asset=asset=='UST10')
        if asset=='UST10':
            # Same-time government yield fixes. Positioning still uses the prior
            # published file as TFF may be released after the Treasury mark.
            pre[['y5','y21']]=state(s,yield_asset=True)[['y5','y21']]
        for when,prefix in [('prior',''),('before_last','day_before_')]:
            for field in ATTR:
                z[prefix+field]=pre[field].reindex(z[when]).to_numpy()
        if source==select(asset,2027):
            targets.append(dict(asset=asset,source=source,date=END,
                                code=code,tff_release=tff(code).index.max() if code else None,
                                **pre.loc[END].to_dict()))
        cases.append(z)
    return pd.concat(cases).sort_values(['asset','year','month','rule','n_days']),pd.DataFrame(targets)


def assess(f,scope,eligible=None):
    """Arrays for 1 group and 1 horizon. Exclude flat forecasts. Flat outcomes count as misses."""
    a=f['opening']
    b=f[scope]
    mask=(np.isfinite(a)&np.isfinite(b)&(a!=0))
    if eligible is not None:
        mask=mask & eligible
    return a,b,mask


def result(a,b,mask,dates):
    v=b[mask]
    sig=a[mask]
    up=v>0
    down=v<0
    positive=sig>0
    hit=positive&up | ~positive&down
    n=len(v)
    h=int(hit.sum())
    p=int(up.sum())
    q=int(down.sum())
    npred=int(positive.sum())
    drift=max(p,q)
    rate=h*100/n if n else np.nan
    independent=(npred*p+(n-npred)*q)/n**2 if n else np.nan
    tail=np.nan
    if 0<n<10:
        tail=(binom.cdf(h,n,independent) if h<=n*independent else binom.sf(h-1,n,independent))
    def mid(x):
        return np.median(x) if len(x) else np.nan
    return dict(n=n,hit=h,hit_pct=rate,up=p,down=q,flat=n-p-q,drift=drift,
                drift_pct=100*drift/n if n else np.nan,independent_pct=100*independent,
                up_signal=npred,up_and_up=int((positive&up).sum()),
                down_signal=n-npred,down_and_down=int((~positive&down).sum()),
                median=mid(v),after_up=mid(v[positive]),after_down=mid(v[~positive]),
                thin='THIN' if 0<n<10 else '',chance_pct=100*tail,
                dates=' '.join(dates[mask]) if 0<n<10 else '')


def compare(values,base):
    return dict(**values,**{'all_'+k:v for k,v in base.items()
                             if k not in ['dates','thin','chance_pct']})


def summarise(c,target):
    panels=[]
    months=[]
    pre=[]
    closest=[]
    sides=[]
    coverage=[]
    for (asset,rule,count),g in c.groupby(['asset','rule','n_days']):
        keys=dict(asset=asset,rule=rule,n_days=count)
        jan=g.month.eq(1).to_numpy()
        all_five=g.overlap.eq(count).to_numpy()
        dates=g.signal.dt.strftime('%Y-%m-%d').to_numpy()
        years=g.year.to_numpy()
        mon=g.month.to_numpy()
        values={k:g[k].to_numpy() for k in ['opening',*HORIZONS]}
        for win in HORIZONS:
            a,b,ok=assess(values,win)
            base=result(a,b,ok,dates)
            key=keys|dict(window=win)
            bands={'January':jan,'February to December':~jan,
                   'January since 2000':jan&(years>=2000),'January before 2000':jan&(years<2000)}
            if rule=='US' and count==5:
                bands['January all five US dates open']=jan&all_five
            if win in ('rest_month','rest_year','after_month'):
                for direction,side in [('up',a>0),('down',a<0)]:
                    # Chance against unconditional directional frequency for
                    # that January horizon, not against a coin toss.
                    ordinary=result(a,b,ok&side,dates)
                    row=result(a,b,ok&side&jan,dates)
                    unconditional=result(a,b,ok&jan,dates)
                    prior=unconditional[direction]
                    total=unconditional['n']
                    chance=np.nan
                    if 0<row['n']<10 and total:
                        h,n,p=row['hit'],row['n'],prior/total
                        chance=100*(binom.cdf(h,n,p) if h<=n*p else binom.sf(h-1,n,p))
                    row['chance_pct']=chance
                    sides.append(key|dict(start=direction,same_jan=prior,jan_n=total,
                                          jan_median=unconditional['median'])|compare(row,ordinary))
            for label,flag in bands.items():
                cmp=base
                if label=='January since 2000':
                    cmp=result(a,b,ok&(years>=2000),dates)
                elif label=='January before 2000':
                    cmp=result(a,b,ok&(years<2000),dates)
                elif label=='January all five US dates open':
                    cmp=result(a,b,ok&all_five,dates)
                panels.append(key|dict(sample=label)|compare(result(a,b,ok&flag,dates),cmp))
            if win in ('rest_month','rest_year','after_month'):
                for i in range(1,13):
                    months.append(key|dict(month=i)|compare(result(a,b,ok&(mon==i),dates),base))
            coverage.append(key|dict(eligible_jan=int(jan.sum()),neutral_signal=int((jan&(a==0)).sum()),
                                     unknown_or_unfinished=int((jan&(a!=0)&~np.isfinite(b)).sum()),
                                     scored=int((jan&ok).sum())))
            if win not in ('rest_month','rest_year','next1','next2'):
                continue
            for when in (['prior','day_before'] if count==5 else ['prior']):
                for field,cut in ATTR.items():
                    v=g[('day_before_' if when=='day_before' else '')+field].to_numpy()
                    for side,flag in [('above',v>cut),('at_or_below',v<=cut)]:
                        cmp=result(a,b,ok&flag,dates)
                        row=result(a,b,ok&flag&jan,dates)
                        pre.append(key|dict(asof=when,field=field,side=side)|compare(row,cmp))
        h=g[jan&np.isfinite(values['rest_month'])&np.isfinite(values['rest_year'])&(values['opening']!=0)].copy()
        h['date']=h.signal
        matches=nearest(h,target.loc[asset])
        for n,(_,r) in enumerate(matches.iterrows(),1):
            fields=['prior','signal','distance','blocks','opening','next1','next2','month_end',
                    'rest_month','year_end','rest_year','after_month',*ATTR]
            closest.append(keys|dict(rank=n)|{k:r[k] for k in fields})
    return {'summary':panels,'months':months,'pre':pre,'nearest':closest,'sample':coverage,'sides':sides}



def split_year_control(c,series):
    """A February start has less time to December. Extend to next January, etc.
    Always publish the two legs separately, never a single through-turn return.
    """
    cols=['asset','rule','n_days','source','year','month','signal','year_end','opening','rest_year']
    raw=c.loc[(c.month>1)&c.rest_year.notna()&(c.opening!=0),cols].copy()
    eligible=[]
    for source,g in raw.groupby('source'):
        s=series[source]
        idx=s.index
        y=s.to_numpy()
        missing=np.r_[0,np.isnan(y).cumsum()]
        begin=idx.get_indexer(g.year_end)
        boundary=pd.to_datetime(dict(year=g.year+1,month=g.month,day=1))
        last=idx.searchsorted(boundary)-1
        valid=(boundary<=END)&(boundary<=idx[-1]+pd.Timedelta(days=1))&(last>begin)
        valid &= missing[last+1]==missing[begin]
        # Avoid crossing source switches even where a discontinued file still
        # provides later dates. Rates and prices must remain on the same tape.
        valid &= np.array([select(a,t+1)==source for a,t in zip(g.asset,g.year)])
        g=g.loc[valid].copy()
        end=last[valid]
        prior=begin[valid]
        g['end']=idx[end]
        g['january_to_end']=100*(y[end]-y[prior] if source=='UST10' else y[end]/y[prior]-1)
        eligible.append(g)
    panel=pd.concat(eligible)
    rows=[]
    for keys,g in panel.groupby(['asset','rule','n_days']):
        dates=g.signal.dt.strftime('%Y-%m-%d').to_numpy()
        a=g.opening.to_numpy()
        for win in ['rest_year','january_to_end']:
            b=g[win].to_numpy()
            base=result(a,b,np.ones(len(g),bool),dates)
            for m in range(1,13):
                # m=1 is the pool of February through December, shown in full.
                mask=(g.month.eq(m) if m>1 else g.month.gt(1)).to_numpy()
                rows.append(dict(asset=keys[0],rule=keys[1],n_days=keys[2],
                                 month=str(m) if m>1 else 'Feb to Dec',window=win,
                                 **compare(result(a,b,mask,dates),base)))
    save(panel[panel.rule.eq('US')][['asset','n_days','source','signal','opening','year_end','rest_year',
                                    'end','january_to_end']],'turns')
    save(pd.DataFrame(rows),'turn_summary')


def study(series=None):
    q=frozen()
    if series is None:
        series=build_series()
    c,target=cases(series,q)
    save(target,'target')
    # The date ledger contains every frequency and month. Publish observed
    # reactions plus C12 states separately for the January rows.
    light=['asset','year','month','rule','n_days','signal','opening','next1','next2',
           'rest_month','rest_year','after_month','month_so_far','year_so_far']
    save(c[light],'outcomes')
    save(c[c.month.eq(1)],'january')
    split_year_control(c,series)
    s=summarise(c,target.set_index('asset'))
    for k,v in s.items():
        save(pd.DataFrame(v),k)
    return c,target


if __name__=='__main__':
    study()
