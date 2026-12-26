"""Earlier metals, Shanghai and six-pair checks. The primary grade is untouched."""
import numpy as np
import pandas as pd
from fx import CATEGORIES, DIRECTIONS, FRESH, INPUT, bounds, load, save
from fx_factors import align, fit
from fx_search import bh, controls, exact_tail, panel


def extra_peers(f):
    pairs = [p for p in DIRECTIONS if p!='EURAUD']
    actual,pools,audit = panel(f,FRESH,pairs)
    output=[]
    for i,pair in enumerate(pairs):
        s = DIRECTIONS[pair]
        h = int((s*actual[:,i]>0).sum())
        rates = [(s*p[:,i]>0).mean() for p in pools]
        output.append(dict(pair=pair,role=CATEGORIES[pair],direction=s,n=len(actual),hits=h,
                           median_pct=np.median(actual[:,i]),ordinary_rate=np.mean(rates),
                           one_sided_p=exact_tail(rates,h)))
        for a,r in zip(audit,rates):
            a[pair+'_prob']=r
    df = pd.DataFrame(output)
    df['bh6_q'] = bh(df.one_sided_p)
    save('fx_early_peers',df)
    save('fx_early_anchors',audit)


def extra_factors(f,ctrl):
    parts = pd.read_csv(INPUT/'fx_legacy.csv.gz',index_col='date',parse_dates=['date'])
    for k in ['Copper','Gold','China']:
        ctrl[k]=parts[k].dropna()
    v,t = align(f,'BIS',ctrl)
    rows=[]
    for model,keys in [('metals',['SPX','Copper','Gold']),
                       ('full',['SPX','Copper','Gold','China'])]:
        a=v[['EURAUD']+keys].to_numpy()
        changes=np.diff(a,axis=0,prepend=np.nan)
        for y in FRESH:
            i,j,k = bounds(f.index,y)
            obj = fit(a,changes,i,k)
            if obj is None:
                continue
            n,move,beta,contrib,resid,alpha = obj
            d = a[j]-a[i]
            e = a[k]-a[j]
            _,_,pool = controls(f,y,np.isfinite(a[:,0]))
            ordinary = [z[4] for u in pool if (z:=fit(a,changes,u,u+k-i)) is not None]
            row=dict(year=y,model=model,entry=f.index[i],split=f.index[j],exit=f.index[k],
                     fit_start=f.index[i-252],n_fit=n,raw_log_pct=move[0],
                     explained_log_pct=sum(contrib),residual_log_pct=resid,
                     dec_resid_log_pct=d[0]-beta@d[1:],jan_resid_log_pct=e[0]-beta@e[1:],
                     detrended_log_pct=resid-alpha*(k-i),ordinary_n=len(ordinary),
                     ordinary_down=np.mean(np.array(ordinary)<0) if ordinary else np.nan)
            for l,key in enumerate(keys):
                row.update({key+'_start':t[key].iat[i],key+'_end':t[key].iat[k],
                            key+'_log_pct':move[l+1],key+'_beta':beta[l],key+'_contrib_log_pct':contrib[l]})
            rows.append(row)
    df=save('fx_early_factors',rows)
    stats=[]
    for model,g in df.groupby('model'):
        comparable = g[g.ordinary_n>=100]
        hits = (comparable.residual_log_pct<0).sum()
        stats.append(dict(model=model,n=len(g),raw_down=(g.raw_log_pct<0).sum(),
                          raw_median_log_pct=g.raw_log_pct.median(),raw_mean_log_pct=g.raw_log_pct.mean(),
                          residual_down=(g.residual_log_pct<0).sum(),residual_median_log_pct=g.residual_log_pct.median(),
                          residual_mean_log_pct=g.residual_log_pct.mean(),detrended_median_log_pct=g.detrended_log_pct.median(),
                          ordinary_comparable_years=len(comparable),ordinary_down=comparable.ordinary_down.mean(),
                          residual_one_sided_p=exact_tail(comparable.ordinary_down,hits),
                          years='|'.join(g.year.astype(str)),matched_years='|'.join(comparable.year.astype(str))))
    save('fx_early_factor_summary',stats)


if __name__=='__main__':
    p,c=load()
    extra_peers(p['BIS'])
    extra_factors(p['BIS'],c.copy())
