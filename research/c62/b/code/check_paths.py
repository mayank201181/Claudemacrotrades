"""Independent checks of descriptive option outputs. Run after touch.py."""
from touch import read, OUT, paths, BARRIERS, np, pd


def scalar_checks(b,s,p,h,rng):
    unit = s.unit.to_numpy()
    seg = b.segment.to_numpy()
    era = np.asarray(b.index.year>=2019)
    warm = b.groupby('segment').cumcount().to_numpy()>=22
    ii = np.arange(len(b)-h-1)
    valid = ii[warm[ii] & (unit[ii]>0) & (seg[ii]==seg[ii+h+1]) & (era[ii]==era[ii+h+1])]
    assert np.array_equal(np.flatnonzero(p.range_u.notna()),valid)
    # Six draws per segment plus every simultaneous first encounter.
    picks = set(np.flatnonzero(p[['tie1','tie1p5','tie2']].eq(1).any(axis=1)))
    for group in np.unique(seg):
        pool = valid[seg[valid]==group]
        picks.update(rng.choice(pool,size=min(len(pool),6),replace=False))
    scale = np.where(b['class']=='yields',100.,1.)
    c,hi,lo = [b[name].to_numpy()*scale for name in ['close','high','low']]
    hl = b.basis.eq('high_low').to_numpy()
    max_abs = 0.
    n = 0
    for t in sorted(picks):
        a = t+1
        f = range(a+1,a+h+1)
        prior = range(t-21,t)
        u = 1.2533*sum(abs(c[i]-c[i-1]) for i in prior)/21
        assert np.isclose(unit[t],u,rtol=1e-10,atol=1e-11)
        def rms(index):
            return (sum((c[i]-c[i-1])**2 for i in index)/len(index))**.5
        def spread(index):
            return (max(hi[i] for i in index)-min(lo[i] for i in index))/u
        v = dict(range_u=spread(f),range_21_u=spread(prior),
                 range_ratio=spread(f)/spread(prior),
                 range_scaled=spread(f)/spread(prior)*(21/h)**.5,
                 rv_u=rms(f)/u,rv_21_u=rms(prior)/u,rv_ratio=rms(f)/rms(prior),
                 end_1u=abs(c[a+h]-c[a])<=u,end_sqrt_u=abs(c[a+h]-c[a])<=h**.5*u,
                 high_low=all(hl[i] for i in f),close_only=not any(hl[i] for i in f),
                 mixed=len(set(hl[i] for i in f))>1,prior_high_low=all(hl[i] for i in prior),
                 close_range_u=(max(c[i] for i in f)-min(c[i] for i in f))/u)
        for k,tag in BARRIERS:
            level = k*h**.5*u
            up = [i-a for i in f if hi[i]-c[a]>=level]
            down = [i-a for i in f if c[a]-lo[i]>=level]
            times = up+down
            first = min(times) if times else 0
            edge = dict(up=bool(up),down=bool(down),first_up=first in up and first not in down,
                        first_down=first in down and first not in up,tie=first in up and first in down,
                        both=bool(up and down),neither=not times,first_day_mass=first,
                        close_up=any(c[i]-c[a]>=level for i in f),
                        close_down=any(c[a]-c[i]>=level for i in f))
            v.update({name+tag:y for name,y in edge.items()})
        assert len(v)==p.shape[1]
        expected = np.asarray([v[z] for z in p.columns],float)
        err = np.max(abs(p.iloc[t].to_numpy()-expected))
        max_abs = max(max_abs,err)
        assert err<1e-8,(t,h,err)
        n += len(v)
    return dict(check='direct path reconstruction',h=h,eligible=len(valid),
                cases=len(picks),comparisons=n,max_abs_error=max_abs)


def weekly_checks(s,p,h,match,df):
    # Rebuild pooled and split estimates by pandas grouping, using anchor sign.
    positive = s.W_last_trend.to_numpy()>0
    signal = (s.W_last_trend*s.D_mom_sign).to_numpy()
    era = np.asarray(s.index.year<2019)
    weeks = s.index.to_period('W-FRI')
    keep = p.range_u.notna().to_numpy()
    d = df[(df.h==h)&(df['group']=='all')&(df.frame=='W_last')&(df.judge=='trend')&(df.k==2)]
    keys = ['range_u','rv_ratio','end_1u','end_sqrt_u','weekly','other','first_weekly','first_other']
    raw = p[['range_u','rv_ratio','end_1u','end_sqrt_u','up2','down2','first_up2','first_down2']].to_numpy()
    n = 0
    max_abs = 0.
    for sample in ['observed','paired','matched']:
        for state,flag in [('conflict',signal<0),('agreement',signal>0)]:
            for period,sel in [('through_2018',era),('2019_2026',~era),('all',True)]:
                current = d[(d.period==period)&(d.state==state)&(d['sample']==sample)]
                t = np.flatnonzero(flag & keep & sel & ((sample=='observed')|(match[:,0]>=0)))
                v = raw[t] if sample!='matched' else sum(raw[match[t,j]] for j in range(5))/5
                v[~positive[t],4:] = v[~positive[t]][:,[5,4,7,6]]
                wm = pd.DataFrame(v,columns=keys).groupby(weeks[t]).mean()
                assert len(current)==1 and current.n.iloc[0]==len(t) and current.weeks.iloc[0]==len(wm)
                err = (wm.mean()-current[keys].iloc[0]).abs().max()
                max_abs = max(max_abs,err)
                assert err<1e-8,(sample,state,period,h,err)
                n += 1
    return dict(check='weekly arm and five-donor means',h=h,eligible=keep.sum(),
                cases=n,comparisons=n*len(keys),max_abs_error=max_abs)


def main():
    rng = np.random.default_rng(620320)
    b = read()
    s = pd.read_pickle('work/state.pkl')
    match = np.load('work/match.npy',allow_pickle=False)
    df = pd.read_csv(OUT/'touch.csv')
    out = []
    for h in (5,20,60):
        p = paths(b,s,h)
        out.append(scalar_checks(b,s,p,h,rng))
        out.append(weekly_checks(s,p,h,match,df))
        del p
    pd.DataFrame(out).to_csv(OUT/'path_checks.csv',index=False,float_format='%.9g')
    print(pd.DataFrame(out).to_string(index=False))


if __name__=='__main__':
    main()
