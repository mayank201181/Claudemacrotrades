"""Walk-forward fits, paired episode-block uncertainty, buckets and warning leads."""
from model import *
from itertools import product
import warnings
INFER='episode clusters, counts of overlapping origins are descriptive'
def blocks(d,y):
    # Every forecast has a single episode block. Negative years are not independent events.
    pos=np.arange(len(d))
    ep=np.flatnonzero(d.episode.eq(1))
    nearest=np.abs(pos[:,None]-ep).argmin(axis=1)
    buys=np.flatnonzero(d.buy.eq(1))
    hit=np.flatnonzero(y.eq(1))
    nextbuy=buys[np.searchsorted(buys,hit,side='right')]
    nearest[hit]=np.searchsorted(ep,nextbuy,side='right')-1
    return pd.Series(d.index[ep[nearest]].strftime('%Y-%m-%d'),index=d.index)
def losses(y,p):
    p=np.clip(p,1e-15,1-1e-15)
    return np.column_stack(((y-p)**2,-(y*np.log(p)+(1-y)*np.log1p(-p))))
def compare(cl,y,a,b):
    diff=a-b
    nk=len(np.unique(cl))
    key=np.unique(cl,return_inverse=True)[1]
    totals=np.bincount(key)
    sums=np.stack([np.bincount(key,weights=d) for d in diff.T])
    weights=np.random.default_rng(SEED).multinomial(nk,np.full(nk,1/nk),size=2000)
    v=(weights@sums.T)/(weights@totals)[:,None]
    lo,hi=np.quantile(v,[.05,.95],axis=0)
    drop=(sums.sum(axis=1)-sums.T)/(totals.sum()-totals)[:,None] if nk>1 else np.full((1,2),np.nan)
    significance='COIN FLIP'
    if len(np.unique(cl[y==1]))>=3:
        if (diff.mean(axis=0)<0).all() and (hi<0).all():significance='USEFUL'
        if (diff.mean(axis=0)>0).all() and (lo>0).all():significance='DEAD'
    result={'verdict':significance}
    for k,metric in enumerate(('brier','logloss')):
        result.update({f'delta_{metric}':diff[:,k].mean(),f'{metric}_delta_p05':lo[k],f'{metric}_delta_p95':hi[k],
                       f'{metric}_delta_loo_min':drop[:,k].min(),f'{metric}_delta_loo_max':drop[:,k].max()})
    return result
def score_rows(f,meta,specs,fold):
    y=f.y.to_numpy()
    cl=f.episode_block.to_numpy()
    scores={k:losses(y,f[k].to_numpy()) for k in specs}
    common=dict(**meta,fold=fold,origins=len(f),hits=int(y.sum()),no_hits=int((y==0).sum()),rate=y.mean(),
        n_episode_blocks=len(np.unique(cl)),n_hit_episodes=len(np.unique(cl[y==1])),inference=INFER)
    for k in specs:
        baseline='base' if k in ['base','level']+GAP else ('full' if k=='full_plus_warning' else 'level')
        s=scores[k]
        base=scores[baseline]
        r=dict(**common,model=k,comparison=baseline,mean_probability=f[k].mean(),brier=s[:,0].mean(),
               logloss=s[:,1].mean(),base_brier=scores['base'][:,0].mean(),base_logloss=scores['base'][:,1].mean(),
               level_brier=scores['level'][:,0].mean(),level_logloss=scores['level'][:,1].mean())
        if fold=='pooled' and k!='base':r.update(compare(cl,y,s,base))
        else:r.update(delta_brier=s[:,0].mean()-base[:,0].mean(),delta_logloss=s[:,1].mean()-base[:,1].mean())
        yield r
def walk(d):
    results=[]
    panels=[]
    audit=[]
    for h in H:
        y,end,avail=labels(d,h)
        groups=blocks(d,y)
        sets=['instant','published','transcript']
        if d.gdelt.notna().any():sets+=['gdelt']
        for sample in sets:
            public=sample=='published'
            warnings_only=sample in ('transcript','gdelt')
            x=xdata(d,h,public)
            specs=SPECS.copy() if sample=='instant' else {k:SPECS[k] for k in ['base','level','full']}
            if warnings_only:
                if sample=='gdelt':x['verbal']=x.gdelt
                specs.update(warning=GAP+['verbal'],full_plus_warning=FULL+['verbal'])
            for u in ('A','B'):
                meta=dict(universe=u,horizon=h,sample=sample)
                eligible=y.notna()&((x.regime==1) if u=='A' else True)
                if warnings_only:eligible&=x.verbal.notna()&(x.index.year>=2015)
                folds=[]
                for year in range(2011,2027):
                    jan=pd.Timestamp(year=year,month=1,day=1)
                    tr=eligible&end.lt(jan)
                    if public:tr&=avail.lt(jan)
                    te=eligible&(d.index.year==year)
                    single=y[tr].nunique()<2
                    status=('no test rows' if not te.any() else 'no train rows' if not tr.any() else 'single class Jeffreys' if single else 'logistic')
                    audit.append(dict(**meta,year=year,status=status,n_train=tr.sum(),train_hits=y[tr].sum(),last_train_origin=d.index[tr].max(),
                            last_train_target=end[tr].max(),last_train_release=avail[tr].max(),n_test=te.sum(),test_hits=y[te].sum(),
                            train_hit_episodes=groups[tr&y.eq(1)].nunique(),test_hit_episodes=groups[te&y.eq(1)].nunique(),inference=INFER))
                    if not tr.any() or not te.any():continue
                    assert end[tr].max()<jan and (not public or avail[tr].max()<jan)
                    f=pd.DataFrame({'y':y[te].astype(int),'episode_block':groups[te],'fit_class':status})
                    xx=x[tr]
                    yy=y[tr]
                    xt=x[te]
                    for k,cols in specs.items():
                        model=Fit(xx,yy,cols)
                        f[k]=model.predict(xt)
                    results.extend(score_rows(f,meta,specs,str(year)))
                    folds.append(f)
                if folds:
                    allf=pd.concat(folds)
                    results.extend(score_rows(allf,meta,specs,'pooled'))
                    panels.append(allf.assign(**meta))
    pred=pd.concat(panels)
    scores=pd.DataFrame(results)
    scores['regressor_set']=scores.model.map({**{k:'+'.join(v) or 'intercept' for k,v in SPECS.items()},'warning':'gap_pct+gap_sd+verbal','full_plus_warning':'+'.join(FULL+['verbal'])})
    scores.to_csv(ROOT/'model_oos.csv',index=False,float_format='%.12g')
    pd.DataFrame(audit).to_csv(ROOT/'folds.csv',index=False)
    pred.to_csv(ROOT/'predictions.csv.gz',float_format='%.13g',compression={'method':'gzip','mtime':1})
    verdicts=scores.loc[(scores.fold=='pooled')&scores.verdict.notna()].copy()
    verdicts.to_csv(ROOT/'verdicts.csv',index=False,float_format='%.12g')
    print(scores.query('fold=="pooled" and horizon==5')[['universe','sample','origins','hits','n_hit_episodes','model','brier','logloss','delta_brier','delta_logloss','verdict']].to_string(index=False))
    return pred,scores
def buckets(d):
    results=[]
    warn=[]
    for h in H:
        y,_,_=labels(d,h)
        block=blocks(d,y)
        for source in ['instant','published']:
            x=xdata(d,h,source=='published')
            z=pd.DataFrame({'y':y,'cluster':block,'level':np.select([x.line.isna(),x.near.eq(1)],['absent','near'],'far'),
                    'speed':np.where(x.fast.eq(1),'fast','slow'),'BoJ':np.select([x.boj.isna(),x.boj.eq(1)],['unknown','in'],'out')})
            def counts(a):
                return dict(n_origins=len(a),hits=int(a.y.sum()),rate=a.y.mean(),n_episode_blocks=a.cluster.nunique(),
                            n_hit_episodes=a.loc[a.y==1,'cluster'].nunique(),inference=INFER)
            for u in ('A','B'):
                allowed=y.notna()&((x.regime==1) if u=='A' else True)
                for first in (1991,2011,2022):
                    sub=z[allowed&(z.index.year>=first)]
                    cells=sub.groupby(['level','speed','BoJ'])
                    for level,speed,bj in product(['near','far']+(['absent'] if u=='B' else []),['fast','slow'],['in','out']+(['unknown'] if first<1998 else [])):
                        key=(level,speed,bj)
                        a=cells.get_group(key) if key in cells.groups else sub.iloc[:0]
                        results.append(dict(universe=u,sample=source,from_year=first,horizon=h,level=level,speed=speed,boj=bj,**counts(a)))
                if source!='instant':continue
                for name in ['gdelt','verbal']:
                    for basis in ['trailing_5','same_session','escalation']:
                        w=x[name].copy() if basis=='trailing_5' else tier_daily(x,'verbal_proxy.csv' if name=='verbal' else 'verbal.csv')
                        if basis=='escalation':w=w.where(w>w.shift(1).rolling(5).max())
                        for tier in [0,1,2,3,'any_warning','all_observed']:
                            tier_mask=(w>0) if tier=='any_warning' else w.notna() if tier=='all_observed' else w.eq(tier)
                            a=z[allowed&(z.index.year>=2015)&tier_mask]
                            warn.append(dict(series='MoF/FSA proxy' if name=='verbal' else 'GDELT',basis=basis,tier=tier,horizon=h,universe=u,
                                  coverage='unavailable' if x[name].isna().all() else 'partial',**counts(a)))
    pd.DataFrame(results).to_csv(ROOT/'buckets.csv',index=False)
    pd.DataFrame(warn).to_csv(ROOT/'warning_hits.csv',index=False)
def tier_daily(d,file):
    a=read(file).loc[:d.index[-1]]
    pos=d.index.searchsorted(a.index)
    st=a.tier.groupby(pos).max()
    st[a.tier.isna().groupby(pos).any()]=np.nan
    return pd.Series(st.reindex(np.arange(len(d))).values,index=d.index)
if __name__=='__main__':
    d=read('daily.csv')
    pred,scores=walk(d)
    buckets(d)
