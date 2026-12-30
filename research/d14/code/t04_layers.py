"""What changed conditional closure frequencies? Separate missing-data composition from filtering."""
import math
import numpy as np
import pandas as pd
from t04_gaps import cases,REGIMES,state,HORIZONS,read
from t04_links import MAIN
from t04_verify import T,W,SIG,save,price

ERAS=['all','1995-2015','2016+']
KEYS=['fixed','p90','p95']
SIX=[k for k in REGIMES if k!='curve_positive']

def states():
    pre=pd.read_pickle(W/'gaps.pkl')
    signs=pd.read_pickle(W/'signs.pkl').add_prefix('link_')
    x=pre.join(signs,on='date')
    now=state(price('^GSPC').index)
    x=x.join(now[REGIMES].add_prefix('end_'),on='date')
    for k in ['pre','end']:
        names=REGIMES if k=='pre' else ['end_'+v for v in REGIMES]
        today=x[x.date.eq(SIG)].iloc[0]
        assert today[names].notna().all()
    return x

def any_match(x,cols,today):
    matched=x[cols].eq(today[cols]).all(axis=1)
    return matched.astype(float).where(x[cols].notna().all(axis=1))

def filters(x):
    today=x[x.date.eq(SIG)].iloc[0]
    base=pd.DataFrame(index=x.index)
    base['all']=1.
    for k in MAIN:
        base['weak_'+k]=x['link_'+k]
    breadth=x.link_weak_count
    asia=x.link_asia_count
    base['at_most_one_weak']=(breadth<=1).astype(float).where(breadth.notna())
    base['asia_at_most_one_weak']=(asia<=1).astype(float).where(asia.notna())
    base['no_fx_weakness']=any_match(x,['link_KRW=X','link_TWDREF'],today)
    base['hold_up_in_all_but_tw']=any_match(x,['link_'+k for k in MAIN],today)
    # Prior snapshot is known before the signal. End snapshot uses same-date marks and is descriptive.
    for stamp,label in [('pre_',''),('end_','end_')]:
        for k in REGIMES:
            base[stamp+k]=x[label+k]
        block=[label+k for k in SIX]
        nmatch=x[block].eq(today[block]).sum(axis=1).where(x[block].notna().all(axis=1))
        for n in (4,5,6):
            base[stamp+f'match{n}of6']=(nmatch>=n).astype(float).where(nmatch.notna())
        for n in (2,3,4,5):
            base[stamp+f'first{n}']=any_match(x,block[:n],today)
        base[stamp+'asia_then_rates']=any_match(x,[*block[:3]],today).where(asia.notna())*base.asia_at_most_one_weak
        base[stamp+'breadth_then_rates']=any_match(x,[*block[:3]],today).where(breadth.notna())*base.at_most_one_weak
        base[stamp+'breadth_then_match4']=base[stamp+'match4of6']*base.at_most_one_weak
    return base

def prob(n,hits,total,successes):
    if not (n and total) or n>10:return np.nan
    p=successes/total
    r=range(hits,n+1) if hits>=n*p else range(hits+1)
    return sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in r)

def record(z,flags,chosen):
    now=z[z.date.eq(SIG)].index[0]
    rows=[]
    for h in HORIZONS:
        g=z[z.h.eq(h)&z.complete]
        for era in ERAS:
            for key in KEYS:
                q,b=cases(g,key,era)
                y=q.closed.to_numpy(dtype=int)
                ref=b.closed.to_numpy(dtype=int)
                med=q.fwd_rel.to_numpy()
                own=q.index
                for name in chosen:
                    a=flags.loc[own,name].to_numpy()
                    baseline=flags.loc[b.index,name].to_numpy()
                    known=np.isfinite(a)
                    target=flags.loc[now,name]
                    assert target in [0,1]
                    take=a==target
                    other=a==1-target
                    matched=baseline==target
                    n=int(take.sum())
                    k=int(y[take].sum())
                    rate=k/n if n else np.nan
                    known_r=y[known].mean() if known.any() else np.nan
                    other_r=y[other].mean() if other.any() else np.nan
                    rows.append(dict(group=key,era=era,h=h,layer=name,target=int(target),
                        n=n,closed=k,rate=rate,chip_led=q.chip_led.to_numpy()[take].sum(),
                        retained=q.retained.to_numpy()[take].sum(),median_rel=np.median(med[take]) if n else np.nan,
                        opposite_state_n=other.sum(),opposite_state_closed=y[other].sum(),opposite_state_rate=other_r,
                        eligible_n=known.sum(),eligible_closed=y[known].sum(),eligible_rate=known_r,
                        pp_vs_eligible=100*(rate-known_r),pp_vs_other=100*(rate-other_r),
                        unfiltered_n=len(y),unfiltered_closed=y.sum(),unfiltered_rate=y.mean() if len(y) else np.nan,
                        all_opposite_weeks_n=len(ref),all_opposite_weeks_closed=ref.sum(),
                        all_opposite_weeks_median_rel=b.fwd_rel.median(),
                        same_filter_base_n=matched.sum(),same_filter_base_closed=ref[matched].sum(),
                        same_filter_base_median_rel=np.median(b.fwd_rel.to_numpy()[matched]) if matched.any() else np.nan,
                        thin='THIN' if 0<n<=10 else '',dates=' '.join(q.date[take].dt.strftime('%Y-%m-%d')) if n<=10 else '',
                        chance_vs_base=prob(n,k,len(ref),ref.sum()),
                        chance_vs_same_filter=prob(n,k,matched.sum(),ref[matched].sum())))
    return pd.DataFrame(rows)

def run():
    z=states()
    mask=filters(z)
    q=z[z.group.isin(KEYS)&z.h.eq(5)]
    cols=['group','date','era',*REGIMES,*['end_'+k for k in REGIMES],*['link_'+k for k in MAIN],'link_weak_count','link_asia_count']
    save(q[cols],'layer_inputs')
    out=record(z,mask,mask.columns)
    save(out,'layers')
    # One row per layer links eras directly. Positive means more full closures relative to the same rows before filtering.
    pairs=out[out.era!='all'].pivot(index=['group','h','layer'],columns='era',
                                     values=['n','closed','rate','eligible_n','eligible_closed','pp_vs_eligible',
                                             'opposite_state_n','opposite_state_closed','all_opposite_weeks_n','all_opposite_weeks_closed'])
    pairs.columns=['_'.join(col) for col in pairs]
    save(pairs.reset_index(),'eras')
    print(out.query('group=="p90" and era=="2016+" and h==20')[['layer','target','n','closed','opposite_state_n','opposite_state_closed','pp_vs_eligible']].round(1).to_string(index=False))
if __name__=='__main__':run()
