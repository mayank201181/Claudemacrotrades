"""Descriptive event study. Direction always refers to the numerical print."""
from itertools import combinations,product
import numpy as np
import pandas as pd
from design import RULES
from sources import T,save

REF={k:v[0].name for k,v in RULES.items()}
POST=['m30','m60','close','next']
HORIZONS=['drift','after30','pre60',*POST,'control30','control60']
RATES=['TU','TY','US10Y','CMT2','CMT10']
POLARITY={'TU':-1,'TY':-1}
STK=['SPX','SP500_CFD','ES','SPX_daily']


def keyed():
    w=pd.read_csv(T/'walk.csv')
    w=w[w.surprise.notna()&w.run.eq('all')].copy()
    e=w[(w.point=='final')&(w.model=='unbiased')][['time_utc','period','release','surprise','sd','year']]
    v=pd.read_csv(T/'market_windows.csv')
    d=pd.read_csv(T/'drift.csv')
    o=pd.read_csv(T/'market_origins.csv')
    l=pd.read_csv(T/'market_times.csv')
    cal=v.merge(l,on='time_utc',validate='m:1')
    base=e.merge(cal,on='time_utc',validate='m:m')
    k=['release','period','point','model','time_utc','last_input']
    w=w[w.ready & w.model.isin([r.name for group in RULES.values() for r in group])].copy()
    w=w.merge(o[k+['session_gap','usable']],how='left',on=k,validate='1:1')
    x=w.merge(cal,on='time_utc',validate='m:m').merge(d,on=['asset','unit','time_utc','last_input'],
                  how='left',validate='m:1')
    x['reference']=x.model.eq(x.release.map(REF))
    x['long_drift']=x.drift.where(x.session_gap>2)
    x[['drift','after30']]=x[['drift','after30']].where(x.usable.eq(True),axis=0)
    x['outcome']=np.select([x.lean==0,x.lean*x.surprise>0,x.lean*x.surprise<0],
                            ['silent','right','wrong'],'exact')
    x['side']=x.lean.map({1:'above',-1:'below',0:'silent'})
    polarity=np.where(x.asset.isin(['TU','TY']),-1,1)*np.where(x.release=='U3',-1,1)
    x['polarity']=polarity*np.where(x.asset.isin(STK)&(x.release=='AHE'),-1,1)
    x['position_sign']=x.lean*x.polarity
    x['ordinary']=x.surprise.abs()<x.sd
    return x,base


def group_move(f,keys,horizons):
    out=[]
    for h in horizons:
        z=f[f[h].notna()].copy()
        z['abs_move']=z[h].abs()
        z['signed']=z[h]*z.position_sign.replace(0,np.nan)
        z['follows']=(z.signed>0).where(z.signed.notna()).astype(float)
        g=z.groupby(keys,sort=False,observed=True)
        s=g.agg(n=(h,'size'),raw_mean=(h,'mean'),raw_med=(h,'median'),
                abs_mean=('abs_move','mean'),abs_med=('abs_move','median'),
                signed_mean=('signed','mean'),signed_med=('signed','median'),
                follows=('follows','mean')).reset_index()
        s['horizon']=h
        out.append(s)
    return pd.concat(out,ignore_index=True)


def market(x,base):
    # All dates and ordinary (sub-1-sigma) dates are unconditional, even
    # where a given rule was silent or unavailable. No artificial direction.
    bg=base.assign(position_sign=0,group='all')
    bg=pd.concat([bg,bg[bg.surprise.abs()<bg.sd].assign(group='ordinary')])
    regular=group_move(bg,['release','asset','unit','basis','group'],HORIZONS[2:])
    save(regular,'market_ordinary')
    call=x[x.lean!=0].copy()
    keys=['release','model','point','asset','unit','basis']
    tables=[group_move(call,keys+['outcome'],HORIZONS+['long_drift'])]
    t=tables[0]
    # Also sign matched control moves by the real event's direction.
    save(t,'market_calls')
    ref=call[call.reference]
    save(group_move(ref,keys+['outcome','side'],HORIZONS),'market_sides')
    # Like-for-like calendar controls. Don't take the ratio of two samples
    # with different counts where either the event or matched clock is missing.
    pairs=[]
    for h in ['30','60']:
        a='m'+h
        b='control'+h
        q=ref.dropna(subset=[a,b]).copy()
        q['move']=q[a].abs()
        q['control']=q[b].abs()
        q['larger']=q.move>q.control
        z=q.groupby(keys+['outcome']).agg(n=('move','size'),event_abs=('move','median'),
             control_abs=('control','median'),larger=('larger','mean')).reset_index()
        pairs.append(z.assign(horizon=a))
    save(pd.concat(pairs,ignore_index=True),'market_matched')
    parts=[]
    for h in ['drift','after30','pre60','long_drift']:
        df=call[call[h].notna()].copy()
        df['aligned']=np.sign(df.position_sign*df[h]).map({-1:'contrary',1:'aligned',0:'flat'})
        df['right']=df.outcome.eq('right')
        y=df.groupby(keys+['aligned']).agg(cases=('right','size'),right=('right','sum')).reset_index()
        post=group_move(df,keys+['aligned'],['m30','m60','close'])
        parts.append(post.merge(y,on=keys+['aligned'],how='outer').assign(pre_window=h))
    save(pd.concat(parts,ignore_index=True),'pricing')
    # Call-dependent control for the first new information date and a
    # separate flag for the clock-only one hour window.
    rows=[]
    for h in ['drift','pre60','long_drift']:
        a=ref[ref[h].notna()].copy()
        a['pre']=a[h]*a.position_sign
        a['aligned']=a.pre>0
        a['signed60']=a.m60*a.position_sign
        a['signed30']=a.m30*a.position_sign
        a['right']=a.outcome.eq('right')
        a['aligned60']=a.signed60.where(a.pre>0)
        a['opposed60']=a.signed60.where(a.pre<0)
        a['aligned30']=a.signed30.where(a.pre>0)
        a['opposed30']=a.signed30.where(a.pre<0)
        y=a.groupby(keys).agg(n=('pre','size'),pre_med=('pre','median'),aligned=('aligned','sum'),
          priced_n=('aligned60','count'),priced_med=('aligned60','median'),contrary_n=('opposed60','count'),
          contrary_med=('opposed60','median'),priced_30=('aligned30','median'),contrary_30=('opposed30','median'))
        rows.append(y.reset_index().assign(window=h))
    save(pd.concat(rows,ignore_index=True),'pricing_reference')
    # Isolate the latest period and dates without other scheduled US news.
    cuts=[('2010-18',ref.year<=2018),('2019-26',ref.year>=2019),('ex2020_21',~ref.year.isin([2020,2021])),
          ('no_other_60',ref.also_at_release.isna()&ref.inside_60.isna()),('ordinary',ref.ordinary)]
    splits=[group_move(ref[mask],keys+['outcome'],['m30','m60','close']).assign(cut=label)
             for label,mask in cuts]
    save(pd.concat(splits,ignore_index=True),'market_splits')
    # Event-level reference sample makes orientation and sparse starts auditable.
    cols=['time_utc','period','release','point','model','surprise','lean','outcome','ordinary','asset','unit',
          'polarity','last_input','session_gap','drift','after30','long_drift','pre60','m30','m60','close','next']
    save(ref[cols],'market_reference_events')


def joint(base):
    bls=['NFP','U3','AHE']
    y=base[base.release.isin(bls)].copy()
    b=y.drop_duplicates(['time_utc','release']).pivot(index='time_utc',columns='release',values='surprise')
    complete=b.dropna().copy()
    z=np.sign(complete).astype(int)
    z.U3=-z.U3
    data=complete.copy()
    data['strength_pattern']=z.apply(lambda r:''.join({1:'+',-1:'-',0:'0'}[r[k]] for k in bls),axis=1)
    data['net']=z.sum(axis=1)
    data['positive']=(z==1).sum(axis=1)
    data['negative']=(z==-1).sum(axis=1)
    data['opposed']=data.positive.gt(0)&data.negative.gt(0)
    data['all_agree']=data.net.abs()==3
    data['year']=data.index.str[:4].astype(int)
    nfp=y[y.release=='NFP'].copy()
    refs=nfp[nfp.asset=='TY'].set_index('time_utc')
    data['other_60']=refs.also_at_release.notna()|refs.inside_60.notna()
    for asset in RATES:
        f=nfp[nfp.asset==asset].set_index('time_utc')
        for h in POST:
            if f[h].notna().any():
                data[asset+'_'+h]=f[h]*POLARITY.get(asset,1)
    save(data.reset_index(),'joint_dates')
    aggs=[]
    co=[]
    ties=[]
    for tag,keep in [('all',data.year>=2010),('2010-18',data.year<=2018),('2019-26',data.year>=2019),
                     ('ex2020_21',~data.year.isin([2020,2021])),('no_other_60',~data.other_60)]:
        t=data[keep]
        h=z.loc[t.index]
        aggs.append(dict(part=tag,n=len(t),unanimous=t.all_agree.sum(),opposed=t.opposed.sum(),
             two_v_one=(t.opposed&(h!=0).all(axis=1)).sum(),exact_any=(h==0).any(axis=1).sum(),
             one_side_and_exact=(~t.opposed&~t.all_agree).sum(),all_exact=(h==0).all(axis=1).sum()))
        for a,b in combinations(bls,2):
            left=t[a]*(-1 if a=='U3' else 1)
            right=t[b]*(-1 if b=='U3' else 1)
            c=left*right
            co.append(dict(part=tag,left=a,right=b,n=len(t),agree=(c>0).sum(),disagree=(c<0).sum(),
                flat=(c==0).sum(),pearson=left.corr(right),spearman=left.rank().corr(right.rank()),
                sign_corr=h[a].corr(h[b])))
        for column in [col for col in data if col.split('_')[0] in RATES]:
            asset,horizon=column.split('_')
            side=np.sign(t[column])
            defs=[]
            for a,b in combinations(bls,2):
                third=next(k for k in bls if k not in [a,b])
                opposed=h[a]*h[b]<0
                for case,mask in [('any',opposed),('third_exact',opposed&(h[third]==0)),
                                  ('third_with_left',opposed&(h[a]==h[third])),
                                  ('third_with_right',opposed&(h[b]==h[third]))]:
                    defs.append((a,b,case,mask,h[a]))
            for k in bls:
                mask=t.opposed&(h!=0).all(axis=1)&(h[k]!=np.sign(t.net))
                defs.append((k,'other_two','lone_dissent',mask,h[k]))
            defs.append(('majority','minority','two_v_one',t.opposed&(h!=0).all(axis=1),np.sign(t.net)))
            for a,b,case,mask,sign in defs:
                ok=mask&side.notna()
                align=side[ok]*sign[ok]
                if not len(align):
                    continue
                ties.append(dict(part=tag,asset=asset,horizon=horizon,left=a,right=b,case=case,n=len(align),
                      follows_left=(align>0).sum(),follows_right=(align<0).sum(),flat=(align==0).sum(),
                      left_med=(t.loc[ok,column]*sign[ok]).median()))
    save(pd.DataFrame(aggs),'joint_summary')
    save(pd.DataFrame(co),'joint_pairs')
    save(pd.DataFrame(ties),'yield_disagreements')
    save(data.groupby('strength_pattern').agg(n=('NFP','size'),first=('year','min'),last=('year','max'),
        dates=('year',lambda x:'|'.join(k[:10] for k in x.index))).reset_index(),'joint_patterns')


if __name__=='__main__':
    x,base=keyed()
    joint(base)
    market(x,base)
