"""Describe the previously frozen roster. Rates are fractions except where explicitly labelled."""
import math

import numpy as np
import pandas as pd

from t01_inputs import OUT

WINDOWS = ['m30','m60','intraday_close','d0','d1','reopen']
SIGN = {'AUDUSD':1,'USDCNH':-1,'HG':1,'HSCEI':1}
PAIR=['agree','disagree']


def signatures(events):
    p=events[events.eligibility.eq('pair')].copy()
    p['hit']=p.official_surprise*p.private_surprise>0
    p['beat']=p.private_surprise>0
    p['side']=np.where(p.official_surprise>0,'beat','miss')
    p['size']=pd.cut(p.official_sigma.abs(),[0,.5,1,np.inf],right=False,
                     labels=['<0.5','0.5 to <1','>=1'])
    p['when']=np.where(p.official_utc.dt.date==p.private_utc.dt.date,'same day','later')
    p['year_turn']=np.where(p.official_utc.dt.year!=p.private_utc.dt.year,'cross turn','same year')
    for col in ('new_orders','export_orders','issue_day_orders'):
        p[col+'_level']=np.sign(p[col]-50).map({1:'>50',0:'=50',-1:'<50'})
    overall=p.hit.mean()
    always_beat=p.beat.mean()>=.5
    records=[]
    for keys in [[],['side'],['size'],['side','size'],['calendar'],['when'],['era'],
                 ['year_turn'],['new_orders_level'],['export_orders_level'],
                 ['issue_day_orders_level'],['side','new_orders_level'],['side','export_orders_level']]:
        sample=p.dropna(subset=keys)
        for k,g in sample.groupby(keys,observed=True) if keys else [('all',p)]:
            n=len(g); hits=int(g.hit.sum()); up=int(g.beat.sum())
            records.append(dict(split='+'.join(keys) if keys else 'all',
                                subset=' '.join(k) if isinstance(k,tuple) else k,n=n,
                                same=hits,same_rate=hits/n,private_beats=up,
                                sample_mode='beat' if always_beat else 'miss',
                                sample_mode_hits=up if always_beat else n-up,
                                subset_mode='beat' if up>n/2 else 'miss' if up<n/2 else 'tie',
                                subset_mode_hits=max(up,n-up),subset_mode_rate=max(up,n-up)/n,
                                covered_n=len(sample),covered_rate=sample.hit.mean(),
                                all_n=len(p),all_rate=overall,all_mode_rate=max(p.beat.mean(),1-p.beat.mean()),
                                thin_dates=' '.join(g.period) if n<=10 else ''))
    stats=pd.DataFrame(records)
    stats.to_csv(OUT/'t01_hit.csv',index=False,float_format='%.6f')
    return stats


def measures(frame,h):
    x=frame[h].dropna()
    a=frame[h]*frame.align_direction
    a=a.dropna()
    return dict(n=len(x),up=int((x>0).sum()),up_rate=(x>0).mean(),median_bp=x.median(),
                abs_median_bp=x.abs().median(),directional_n=len(a),follow=int((a>0).sum()),
                follow_rate=(a>0).mean(),aligned_median_bp=a.median())


def codebook(x):
    for var in ['w5','w21','ma50','ma200','y5','y21','rv','pos','pctile']:
        if x[var].isna().all():
            continue
        eps=1e-8
        cut={'rv':1,'pctile':50}.get(var,0)
        labels = ('below','above') if var in ('ma50','ma200','rv','pctile') else (
            ('short','long') if var=='pos' else ('down','up'))
        for kind,mask in [(labels[0],x[var].lt(cut-eps)),(labels[1],x[var].gt(cut+eps)),
                          ('equal',(x[var]-cut).abs().le(eps)),('unknown',x[var].isna())]:
            if mask.any():
                yield var,kind,x[mask]


def reactions(events):
    d=pd.read_csv(OUT/'t01_marks.csv')
    rows=[]; splits=[]; states=[]
    for (asset,release),full in d.groupby(['asset','release']):
        full=full.copy()
        full['align_direction']=full.side.map({'beat':1,'miss':-1}) * SIGN[asset]
        full['sigma']=full.period.map(events.set_index('period')[release+'_sigma'])
        full['ordinary']=full.sigma.abs()<.5
        groups=['all','ordinary','paired','agree','disagree','agree beat','agree miss',
                'disagree beat','disagree miss']
        if release=='official':
            groups += ['agree clean60','disagree clean60']
        for h in WINDOWS:
            baseline=measures(full,h)
            ordinary=measures(full[full.ordinary],h)
            meta=dict(asset=asset,release=release,window=h,
                      **{'all_'+k:v for k,v in baseline.items()},
                      **{'ordinary_'+k:v for k,v in ordinary.items()})
            for k in groups:
                if k=='all':
                    x=full
                elif k=='ordinary':
                    x=full[full.ordinary]
                elif k=='paired':
                    x=full[full.pair_status.isin(PAIR)]
                else:
                    status,*tag=k.split()
                    x=full[full.pair_status.eq(status)]
                    if tag==['clean60']:
                        x=x[~x.concurrent_private_60m]
                    elif tag:
                        x=x[x.side.eq(tag[0])]
                rows.append(dict(group=k,**meta,**measures(x,h)))
        for k in ['all','paired','agree','disagree']:
            x=full if k=='all' else full[full.pair_status.isin(PAIR if k=='paired' else [k])]
            for h in WINDOWS:
                sample=measures(x,h)
                all_release=measures(full,h)
                # Conditional and unconditional comparisons on exactly this window.
                for var,level,p in codebook(x):
                    stats=measures(p,h)
                    if not stats['n'] and not sample['n']:
                        continue
                    splits.append(dict(asset=asset,release=release,group=k,window=h,
                                       pre=var,state=level,**stats,
                                       **{'group_'+j:v for j,v in sample.items()},
                                       **{'all_'+j:v for j,v in all_release.items()}))
            if k=='paired' and release=='official':
                for var,level,g in codebook(x):
                    states.append(dict(asset=asset,pre=var,state=level,n=len(g),
                                    hits=g.pair_status.eq('agree').sum(),
                                    rate=g.pair_status.eq('agree').mean(),all_n=len(x),
                                    all_rate=x.pair_status.eq('agree').mean()))
    result=pd.DataFrame(rows)
    result.to_csv(OUT/'t01_reactions.csv',index=False,float_format='%.5f')
    pd.DataFrame(splits).to_csv(OUT/'t01_splits.csv',index=False,float_format='%.5f')
    pd.DataFrame(states).to_csv(OUT/'t01_sign_state.csv',index=False,float_format='%.5f')
    return result


def main():
    e=pd.read_csv(OUT/'t01_events.csv',parse_dates=['official_utc','private_utc'])
    assert len(e)==203 and e.period.is_unique
    s=signatures(e)
    print(s.loc[:22,['split','subset','n','same','sample_mode_hits','subset_mode_hits']])
    a=reactions(e)
    print(a[(a.release=='private') & a.window.eq('m30') & a.group.isin(['all','ordinary','agree','disagree'])][
        ['asset','group','directional_n','follow','aligned_median_bp','n','up','median_bp','abs_median_bp']].to_string(index=False))


if __name__=='__main__':
    main()
