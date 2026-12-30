"""Release sign, ordinary releases and clock matches. No call selection."""
import numpy as np
import pandas as pd
from market_stats import keyed,group_move,HORIZONS,REF
from sources import T,save


def run():
    x,b=keyed()
    d=pd.to_datetime(b.time_utc,utc=True).dt.strftime('%m-%d')
    b['holiday']=(d>='12-24')|(d<='01-02')
    groups={'above':b.surprise>0,'below':b.surprise<0,'exact':b.surprise==0,
            'near':b.surprise.abs()<=.5*b.sd,'large':b.surprise.abs()>=b.sd,
            'ordinary':b.surprise.abs()<b.sd,'all':b.surprise.notna(),'holiday':b.holiday,
            'no_overlap':b.also_at_release.isna()&b.inside_60.isna()}
    # Overlapping descriptive groups. These are raw changes in quoted assets.
    y=pd.concat([b[mask].assign(case=name,position_sign=0) for name,mask in groups.items()],ignore_index=True)
    stats=group_move(y,['release','asset','unit','basis','case'],HORIZONS[2:])
    save(stats.drop(columns=['signed_mean','signed_med','follows']),'market_by_print')
    control=[]
    for h in ['30','60']:
        v=y.dropna(subset=['m'+h,'control'+h]).copy()
        v['event_move']=v['m'+h].abs()
        v['no_event_move']=v['control'+h].abs()
        v['larger']=v.event_move>v.no_event_move
        g=v.groupby(['release','asset','case']).agg(n=('time_utc','size'),event_med=('event_move','median'),
           matched_med=('no_event_move','median'),larger=('larger','sum')).reset_index()
        control.append(g.assign(window='m'+h))
    save(pd.concat(control,ignore_index=True),'market_baseline')
    # Are subsequent responses smaller after pre-positioning? Separate the
    # eventual right and wrong groups to avoid changing their weights.
    out=[]
    k=['release','model','point','asset','outcome']
    for label in ['drift','after30','pre60','long_drift']:
        z=x[x.reference&(x.lean!=0)&x[label].notna()].copy()
        z['pre']=np.sign(z[label]*z.position_sign).map({1:'aligned',0:'flat',-1:'contrary'})
        out.append(group_move(z,k+['pre'],['m30','m60']).assign(window=label))
    save(pd.concat(out,ignore_index=True),'pricing_outcomes')
    # Calendar effects are known well in advance. Never assign the start
    # of the month as a false announcement time.
    zero=b.drop_duplicates(['release','period']).groupby('release').agg(
            observations=('time_utc','size'),holidays=('holiday','sum'),
            other_at_release=('also_at_release','count'),other_inside_hour=('inside_60','count'))
    save(zero.reset_index(),'market_overlaps')


if __name__=='__main__':
    run()
