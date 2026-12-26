"""Ex-post attribution with loadings estimated on entry information only."""
import numpy as np
import pandas as pd

from fx import DAY, MAIN, bounds, load, save
from fx_search import controls, exact_tail

MODELS = {'equity':['SPX'], 'metals':['SPX','Copper','Gold'],
          'full':['SPX','Copper','Gold','China'], 'US_China_ETF':['SPX','Copper','Gold','FXI']}


def align(panel,clock,ctrl):
    # The US close is later than the European reference. Leave China at the
    # preceding date too, conservatively retaining the initial early-sample lag.
    dates = panel.index-(DAY if clock=='BIS' else 0*DAY)
    vals, stamps = {},{}
    for key in ['SPX','Copper','Gold','China','FXI']:
        x = ctrl[key].dropna()
        vals[key] = x.reindex(dates,method='ffill',tolerance=5*DAY).to_numpy()
        stamps[key] = x.index.to_series().reindex(dates,method='ffill',tolerance=5*DAY).to_numpy()
    vals['EURAUD'] = panel.EURAUD.to_numpy()
    return np.log(pd.DataFrame(vals,index=panel.index))*100,pd.DataFrame(stamps,index=panel.index)


def fit(data,changes,i,k):
    """Demean the regression columns. Do not credit fitted alpha to the partners."""
    hist = changes[max(0,i-251):i+1]
    valid = hist[np.isfinite(hist).all(axis=1)]
    move = data[k]-data[i]
    if len(valid)<180 or not np.isfinite(move).all():
        return None
    mu = valid.mean(axis=0)
    v = valid-mu
    b,_,rank,_ = np.linalg.lstsq(v[:,1:],v[:,0],rcond=None)
    if rank!=len(b):
        return None
    alpha = mu[0]-mu[1:]@b
    components = b*move[1:]
    leftover = move[0]-components.sum()
    return len(valid),move,b,components,leftover,alpha


def build():
    panels,ctrl = load()
    rows = []
    for sample,clock,years in MAIN:
        f = panels[clock]
        logs, stamps = align(f,clock,ctrl)
        for model,names in MODELS.items():
            a = logs[['EURAUD']+names].to_numpy()
            delta = np.diff(a,axis=0,prepend=np.nan)
            for year in years:
                i,j,k = bounds(f.index,year)
                result = fit(a,delta,i,k)
                if result is None:
                    continue
                n,move,b,contrib,resid,alpha = result
                _,_,pool = controls(f,year,np.isfinite(a[:,0]))
                ordinary = []
                for u in pool:
                    z = fit(a,delta,u,u+k-i)
                    if z is not None:
                        ordinary.append(z[4])
                # Same pre-entry beta on each half, even if a holiday eliminates the split mark.
                dec = a[j]-a[i]
                jan = a[k]-a[j]
                record = dict(sample=sample,clock=clock,model=model,year=year,entry=f.index[i],exit=f.index[k],
                              fit_start=f.index[max(0,i-252)],fit_end=f.index[i],n_fit=n,raw_log_pct=move[0],
                              explained_log_pct=contrib.sum(),residual_log_pct=resid,
                              alpha_per_day_log_pct=alpha,detrended_log_pct=resid-alpha*(k-i),
                              dec_resid_log_pct=dec[0]-b@dec[1:],jan_resid_log_pct=jan[0]-b@jan[1:],
                              ordinary_n=len(ordinary),ordinary_down=(np.array(ordinary)<0).mean() if ordinary else np.nan)
                for l,key in enumerate(names):
                    record.update({key+'_start':stamps[key].iat[i],key+'_end':stamps[key].iat[k],
                                   key+'_log_pct':move[l+1],key+'_beta':b[l],key+'_contrib_log_pct':contrib[l]})
                rows.append(record)
    df = save('fx_factors',rows)
    summary = []
    for (sample,model),g in df.groupby(['sample','model']):
        for case,sub in [('all',g),('SPX_up',g[g.SPX_log_pct>0]),('SPX_flat_or_down',g[g.SPX_log_pct<=0])]:
            n = len(sub)
            eligible = sub[sub.ordinary_n>=100]
            hits = (eligible.residual_log_pct<0).sum()
            summary.append(dict(sample=sample,model=model,condition=case,n=n,
                raw_down=(sub.raw_log_pct<0).sum(),raw_median_log_pct=sub.raw_log_pct.median(),
                raw_mean_log_pct=sub.raw_log_pct.mean(),residual_down=(sub.residual_log_pct<0).sum(),
                residual_median_log_pct=sub.residual_log_pct.median(),residual_mean_log_pct=sub.residual_log_pct.mean(),
                detrended_median_log_pct=sub.detrended_log_pct.median(),
                median_dec_residual_log_pct=sub.dec_resid_log_pct.median(),
                median_jan_residual_log_pct=sub.jan_resid_log_pct.median(),
                mean_explained_log_pct=sub.explained_log_pct.mean(),median_equity_beta=sub.SPX_beta.median(),
                ordinary_comparable_years=len(eligible) if case=='all' else np.nan,
                ordinary_down=eligible.ordinary_down.mean() if case=='all' else np.nan,
                residual_one_sided_p=exact_tail(eligible.ordinary_down,hits) if len(eligible) and case=='all' else np.nan,
                years='|'.join(sub.year.astype(str))))
    save('fx_factor_summary',summary)


if __name__=='__main__':
    build()
