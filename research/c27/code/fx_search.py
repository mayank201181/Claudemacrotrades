"""Shared-date, year-stratified placebo. No shuffling currencies or individual daily returns."""
import numpy as np
import pandas as pd
from scipy.stats import beta

from fx import (CCY, PAIRS, DIRECTIONS, CATEGORIES, SPENT, FRESH, bounds, levels,
                load, save, pct, years)

SEED = 271226
N = 50_000
CAP = 2500


def bh(p):
    p = np.asarray(p,dtype=float)
    order = np.argsort(p)
    q = p[order]*len(p)/np.arange(1,len(p)+1)
    adj = np.minimum.accumulate(q[::-1])[::-1]
    return np.minimum(adj[np.argsort(order)],1.)


def pval(v,t):
    return (1+np.sum(np.asarray(v)>=t-1e-10,axis=0))/(len(v)+1)


def interval(h,n):
    return (0 if h==0 else beta.ppf(.025,h,n-h+1),
            1 if h==n else beta.ppf(.975,h+1,n-h))


def controls(f,y,eligible):
    """Ordinary anchors start and finish in year y, with no shared year-turn returns."""
    d = f.index
    i,_,k = bounds(d,y)
    h = k-i
    first = d.searchsorted(pd.Timestamp(y,1,8),side='right')-1
    start = np.arange(first,i-h+1)
    good = np.r_[0,(~eligible).cumsum()]
    start = start[good[start+h+1]==good[start]]
    assert len(start)>180 and eligible[i:k+1].all()
    return i,k,start


def panel(f,anchors,pairs):
    x = np.column_stack([levels(f,p) for p in pairs])
    eligible = np.isfinite(x).all(axis=1)
    observed, pools, audit = [],[],[]
    for y in anchors:
        i,k,a = controls(f,y,eligible)
        observed.append(pct(x[i],x[k]))
        pools.append(pct(x[a],x[a+k-i]))
        audit.append(dict(year=y,h=k-i,eligible=len(a),first=f.index[a[0]],last=f.index[a[-1]],
                          actual_entry=f.index[i],actual_exit=f.index[k],pairs=len(pairs)))
    return np.array(observed),pools,audit


def exact_tail(probs,hit):
    pmf = np.ones(1)
    for p in probs:
        pmf = np.convolve(pmf,[1-p,p])
    return pmf[hit:].sum()


def check_fresh(f):
    actual,pools,audit = panel(f,FRESH,['EURAUD'])
    ret = actual[:,0]
    probs = np.array([(p[:,0]<0).mean() for p in pools])
    hits = int((ret<0).sum())
    median = np.median(ret)
    tail = exact_tail(probs,hits)
    lo,hi = interval(hits,len(ret))
    passed = bool(len(ret)>=16 and tail<=.10 and median<0 and hits>probs.sum())
    reversed_ = bool(median>0 and hits/len(ret)<probs.mean())
    for a,p in zip(audit,probs):
        a['down_probability'] = p
    return dict(n=len(ret),down=hits,down_rate=hits/len(ret),median_pct=median,matched_rate=probs.mean(),
                exact_one_sided_p=tail,ci_low=lo,ci_high=hi,fresh_pass=passed,reversed=reversed_),audit


def scores(dn,up,exp_dn,exp_up,sd_dn,sd_up):
    return np.maximum((dn-exp_dn)/sd_dn,(up-exp_up)/sd_up)


def experiment(actual,pools,pairs,rng,tag):
    n,m = actual.shape
    assert m==45
    probs = np.array([(p<0).mean(axis=0) for p in pools])
    pu = np.array([(p>0).mean(axis=0) for p in pools])
    ed,eu = probs.sum(axis=0),pu.sum(axis=0)
    sd,su = ((probs*(1-probs)).sum(axis=0)**.5,(pu*(1-pu)).sum(axis=0)**.5)
    assert min(sd.min(),su.min())>0
    dn,up = (actual<0).sum(axis=0),(actual>0).sum(axis=0)
    z = scores(dn,up,ed,eu,sd,su)
    k = pairs.index('EURAUD')
    observed = actual[:,k]
    maxz, best, extremes, observed_joint, cross = [],[],[],[],[]
    rows = []
    # Each draw reuses one start per year across all crosses and both directions.
    # A second test compares raw directional counts and equally adverse median moves.
    def best_with_median(moves,cut):
        downs = (moves<0).sum(axis=1)
        ups = (moves>0).sum(axis=1)
        med = np.median(moves,axis=1)
        inv = np.median(-100*moves/(100+moves),axis=1)
        return np.maximum(np.where(med<=cut+1e-10,downs,0),np.where(inv<=cut+1e-10,ups,0)).max(axis=1)
    for start in range(0,N,CAP):
        size = min(CAP,N-start)
        a = np.stack([p[rng.integers(0,len(p),size=size)] for p in pools],axis=1)
        sdns = (a<0).sum(axis=1)
        sups = (a>0).sum(axis=1)
        s = scores(sdns,sups,ed,eu,sd,su)
        maxz.extend(s.max(axis=1))
        cross.append(s)
        best.extend(np.maximum(sdns,sups).max(axis=1))
        observed_joint.extend(best_with_median(a,np.median(observed)))
        if n==20:
            extremes.extend(best_with_median(a,-.58))
    cross = np.vstack(cross)
    p = pval(cross,z)
    q = bh(p)
    for j,pair in enumerate(pairs):
        lo,hi = interval(dn[j],n)
        rows.append(dict(sample=tag,pair=pair,n=n,down=dn[j],up=up[j],median_pct=np.median(actual[:,j]),
                         down_ci_low=lo,down_ci_high=hi,ordinary_down=ed[j]/n,ordinary_up=eu[j]/n,
                         best_side='down' if (dn[j]-ed[j])/sd[j]>=(up[j]-eu[j])/su[j] else 'up',
                         z=z[j],two_sided_p=p[j],bh45_q=q[j],best45_p=pval(maxz,z[j])))
    summary = dict(sample=tag,n=n,draws=N,down=dn[k],median_pct=np.median(observed),
                   ordinary_down=ed[k]/n,p_single=p[k],q_45=q[k],p_max=pval(maxz,z[k]),
                   p_best_count=pval(best,dn[k]),p_best_count_and_median=pval(observed_joint,dn[k]),
                   p_best_15_of_20=pval(best,15) if n==20 else np.nan,
                   p_best_15_and_minus_058=pval(extremes,15) if n==20 else np.nan,
                   winners=int((q<=.10).sum()),max_z_pair=pairs[int(z.argmax())],max_z=z.max(),
                   eur_rank=int((z>z[k]+1e-10).sum()+1))
    hist = pd.Series(best).value_counts().sort_index()
    hist = [dict(sample=tag,best_count=a,draws=b,at_least=pval(best,a)) for a,b in hist.items()]
    return rows,summary,hist


def peers(actual,pools):
    rows = []
    for p,sign in DIRECTIONS.items():
        if p=='EURAUD':
            continue
        k = PAIRS.index(p)
        hits = int((sign*actual[:,k]>0).sum())
        ps = [(sign*a[:,k]>0).mean() for a in pools]
        rows.append(dict(pair=p,role=CATEGORIES[p],direction=sign,n=len(actual),
                         hits=hits,median_pct=np.median(actual[:,k]),
                         ordinary_rate=np.mean(ps),one_sided_p=exact_tail(ps,hits)))
    df = pd.DataFrame(rows)
    df['bh6_q'] = bh(df.one_sided_p)
    save('fx_peers',df)
    byyear = []
    for y,a in zip(SPENT,actual):
        r = dict(year=y,eur_aud=a[PAIRS.index('EURAUD')])
        for fam in ['core','extension','control']:
            v = [a[PAIRS.index(p)]*s for p,s in DIRECTIONS.items() if CATEGORIES[p]==fam]
            r[fam+'_wins'] = int((np.array(v)>0).sum())
            r[fam+'_signed_mean_pct'] = np.mean(v)
        byyear.append(r)
    save('fx_peer_years',byyear)


def robustness(panels):
    out = []
    for clock,yy in [('RBA',FRESH),('NY17',SPENT)]:
        actual,pools,_ = panel(panels[clock],yy,['EURAUD'])
        ret = actual[:,0]
        yy = np.array(yy)
        scenarios = {'all':np.ones(len(yy),bool),'first10':yy<yy.min()+10,'later':yy>=yy.min()+10,
                     'drop_two_best':~np.isin(yy,yy[np.argsort(ret)[:2]])}
        if clock=='RBA':
            scenarios.update(DEM_only=yy<=1997,exclude_transition=yy!=1998,EUR_only=yy>=1999)
        scenarios.update({f'drop_{year}':yy!=year for year in yy})
        for s,mask in scenarios.items():
            keep = ret[mask]
            probs = [(p[:,0]<0).mean() for p,j in zip(pools,mask) if j]
            hits = int((keep<0).sum())
            out.append(dict(clock=clock,case=s,n=len(keep),down=hits,down_rate=hits/len(keep),
                            median_pct=np.median(keep),mean_pct=np.mean(keep),ordinary_rate=np.mean(probs),
                            one_sided_p=exact_tail(probs,hits),years='|'.join(map(str,yy[mask]))))
    save('fx_robustness',out)


def run():
    panels,_ = load()
    fresh,fr_audit = check_fresh(panels['RBA'])
    a,pp,spent_audit = panel(panels['NY17'],SPENT,PAIRS)
    for row,pool in zip(spent_audit,pp):
        row['down_probability'] = (pool[:,PAIRS.index('EURAUD')]<0).mean()
    save('fx_shuffle_anchors',fr_audit+spent_audit)
    rng = np.random.default_rng(SEED)
    allrows,stats,hist = [],[],[]
    for tag,sl in [('2005-25',slice(None)),('2005-24',slice(None,-1)),('2006-25',slice(1,None))]:
        rows,summary,h = experiment(a[sl],pp[sl],PAIRS,rng,tag)
        allrows += rows
        stats.append(summary)
        hist += h
    x = stats[0]
    passed = bool(x['down']>x['ordinary_down']*x['n'] and x['median_pct']<0 and
                  x['p_max']<=.10 and x['q_45']<=.10)
    grade = 'D' if fresh['reversed'] else 'ABC'[2-int(fresh['fresh_pass'])-int(passed)]
    save('fx_search',allrows)
    save('fx_placebo',stats)
    save('fx_best_histogram',hist)
    save('fx_grade',[dict(**fresh,search_pass=passed,grade=grade)])
    peers(a,pp)
    robustness(panels)


if __name__=='__main__':
    run()
