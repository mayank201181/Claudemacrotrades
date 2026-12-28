"""Frozen annual expanding-window logistic models and current-curve refit."""
import os
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[key]='1'
from data import *
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.special import expit
SEED=check()['seed']
H=(1,5,10)
GAP=['gap_pct','gap_sd']
MORE=['move5_sd','move20_sd','rv20','boj','us','log_days']
FULL=GAP+MORE
SPECS={'base':[],'level':GAP,'full':FULL,**{c:[c] for c in GAP},**{c:GAP+[c] for c in MORE}}
class Fit:
    """Transformations see training rows only. Missing is neutral after scaling."""
    def __init__(self,x,y,cols):
        self.cols=cols
        self.n=len(y)
        self.hits=int(np.sum(y))
        self.constant=not cols or not 0<self.hits<self.n
        self.single=not 0<self.hits<self.n
        if self.constant:
            self.value=(self.hits+.5)/(self.n+1) if self.single else self.hits/self.n
            return
        m=x[cols].to_numpy(dtype=float)
        self.mu=np.nansum(m,axis=0)/np.maximum(np.isfinite(m).sum(axis=0),1)
        self.scale=np.sqrt(np.nansum((m-self.mu)**2,axis=0)/np.maximum(np.isfinite(m).sum(axis=0),1))
        self.scale[self.scale<1e-10]=1
        lr=LogisticRegression(C=1,solver='lbfgs',random_state=SEED,max_iter=2000,tol=1e-10)
        lr.fit(self.transform(x),np.asarray(y,dtype=int))
        assert lr.n_iter_[0]<2000
        self.beta=lr.coef_[0]
        self.alpha=lr.intercept_[0]
    def transform(self,x):
        raw=x[self.cols].to_numpy(dtype=float)
        return np.nan_to_num((raw-self.mu)/self.scale,nan=0.)
    def predict(self,x):
        if self.constant:return np.repeat(self.value,len(x))
        return expit(self.alpha+self.transform(x)@self.beta)
    def details(self):
        d=dict(rows=self.n,hits=self.hits,single_class=self.single)
        if not self.constant:
            d.update(intercept=self.alpha,coefficients=dict(zip(self.cols,self.beta)),
                     training_mean=dict(zip(self.cols,self.mu)),training_scale=dict(zip(self.cols,self.scale)))
        return d
def labels(d,h):
    events=d.buy.astype(float).where(d.certified.eq(1))
    y=events.rolling(h).max().shift(-h)
    end=d.index.to_series().shift(-h)
    known=pd.to_datetime(d.released)
    # Last date on which all h outcomes were publicly resolved, never t itself.
    availability=pd.concat([known.shift(-i) for i in range(1,h+1)],axis=1).max(axis=1)
    return y,end,availability
def xdata(d,h,public=False):
    x=d.copy()
    if public:
        for c in ('regime','line','gap_pct','gap_sd','days_since','near'):x[c]=x['public_'+c]
    x['log_days']=np.log1p(x.days_since)
    x['us']=x[f'us{h}']
    return x
def scenarios(d,levels,force=True):
    # Change only the terminal mark, using 19 fixed and one recomputed daily changes.
    a=d.iloc[-21:].close.to_numpy()
    v=np.asarray(levels,dtype=float)
    x=pd.concat([d.tail(1)]*1).iloc[np.zeros(len(v),dtype=int)].reset_index(drop=True)
    s=np.diff(a[:-1])/a[:-2]*100
    final=(v/a[-2]-1)*100
    sd=np.sqrt((s@s+final**2-(s.sum()+final)**2/20)/19)
    x['close']=v
    x['sd']=sd
    x['rv20']=sd*np.sqrt(252)
    for h in (5,20):
        x[f'move{h}_pct']=(v/a[-h-1]-1)*100
        x[f'move{h}_sd']=x[f'move{h}_pct']/sd
    for prefix in ('','public_'):
        x[prefix+'gap_pct']=(v/x[prefix+'line']-1)*100
        x[prefix+'gap_sd']=x[prefix+'gap_pct']/sd
    if force:x['boj']=1.
    return x
def n_clusters(d,mask,h):
    # Positive windows within an episode point to the same first purchase.
    idx=np.flatnonzero(mask)
    b=np.flatnonzero(d.buy.to_numpy())
    if not len(idx):return 0
    k=np.searchsorted(b,idx,side='right')
    b=np.append(b,len(d)+h)
    pos=b[k]
    return len(np.unique(d.episode.cumsum().to_numpy()[pos[pos<=idx+h]]))
def live(d):
    last=d.iloc[-1]
    at=float(last.close)
    req=np.arange(162.5,165.01,.5)
    grid=np.arange(np.ceil(at*100),np.ceil(max(at*1.1,req.max())*100)+1)/100
    levels=np.r_[at,req,grid]
    trial=scenarios(d,levels)
    trial.loc[0,'boj']=last.boj
    assert np.allclose(trial.loc[0,['rv20','move5_sd','move20_sd','gap_pct','gap_sd']].astype(float),last[['rv20','move5_sd','move20_sd','gap_pct','gap_sd']].astype(float))
    out=dict(as_of_utc=CUT.isoformat(),bar_end_utc=pd.Timestamp(d.index[-1]).tz_localize('America/New_York').replace(hour=17).tz_convert('UTC').isoformat(),
        bar_date=str(d.index[-1].date()),close=at,price_source=last.source,unit='JPY per USD, bid',line=last.line,
        certified_through=str(d.index[d.certified.eq(1)][-1].date()),days_since_known_purchase=int(last.days_since),
        assumptions='No unreported purchase in uncertified tail. The first forecast session is already in progress. Instant-date A is a reaction function. Disclosure-only A can have no positive training outcomes.',
        peak_domain='current, plus 0.01 yen grid upwards through at least 10% above current. No global maximizer claimed.',
        rate_unit='fraction',scenario_definition='Replace only final close. Recompute both gaps, both speeds and volatility. BoJ on. No verbal variable in primary.',
        features={k:float(last[k]) if pd.notna(last[k]) else None for k in ['gap_pct','gap_sd','move5_pct','move20_pct','move5_sd','move20_sd','rv20','boj','us1','us5','us10','verbal','gdelt']},
        horizons={},models={},primary='A_full')
    out['inference']='n = distinct supported episodes. Overlapping days are descriptive. Single-class fits use Jeffreys frequency only.'
    _,calendar_grid=schedule(d.index)
    for h in H:
        out['horizons'][str(h)]=[str(t.date()) for t in calendar_grid[len(d):len(d)+h]]
    curves=pd.DataFrame({'close':levels,'grid':np.arange(len(levels))>=len(req)+1})
    for public in (False,True):
        for u in ('A','B'):
            for spec,cols in [('full',FULL),('level',GAP),('base',[]),('with_transcript',FULL+['verbal']),('matched_no_transcript',FULL)]:
                proxy='transcript' in spec
                if public and spec!='full':continue
                name=('published_' if public else '')+u+'_'+spec
                pred={}
                fits={}
                for h in H:
                    y,end,avail=labels(d,h)
                    x=xdata(d,h,public)
                    xs=xdata(trial,h,public)
                    use=y.notna()&((x.regime==1) if u=='A' else True)
                    if proxy:use&=d.verbal.notna()&(d.index.year>=2015)
                    if public:use&=avail.le(pd.Timestamp(CUT.date()))
                    assert use.any()
                    fit=Fit(x[use],y[use],cols)
                    pred[h]=fit.predict(xs)
                    fits[str(h)]=dict(**fit.details(),episodes=n_clusters(d,use,h),last_origin=str(x.index[use][-1].date()))
                    curves[name+'_'+str(h)]=pred[h]
                ids=np.r_[0,np.arange(1+len(req),len(levels))]
                peak=ids[np.argmax(pred[5][ids])]
                scenarios_out=[dict(close=float(levels[i]),**{f'p{h}':float(pred[h][i]) for h in H}) for i in range(len(req)+1)]
                point=dict(scenarios=scenarios_out,fit=fits,upper_grid=float(grid[-1]),peak_close=float(levels[peak]),peak_p5=float(pred[5][peak]),
                        peak_at_boundary=bool(peak==ids[0] or peak==ids[-1]),highest_requested_close=float(req[np.argmax(pred[5][1:1+len(req)])]),
                        peak_by_horizon={str(h):dict(close=float(levels[ids[np.argmax(pred[h][ids])]]),p=float(pred[h][ids].max())) for h in H})
                for cut in (.25,.50):
                    hit=ids[pred[5][ids]>cut]
                    point['first_over_'+str(int(cut*100))]=float(levels[hit[0]]) if len(hit) else None
                out['models'][name]=point
    main=out['models'][out['primary']]
    out.update(now=main['scenarios'][0],scenarios=main['scenarios'][1:],first_over_25=main['first_over_25'],first_over_50=main['first_over_50'],peak_p5=main['peak_p5'],peak_close=main['peak_close'])
    curves.to_csv(ROOT/'work'/'curves.csv',index=False)
    (ROOT/'today.json').write_text(json.dumps(out,indent=2,allow_nan=False,default=lambda x:x.item())+'\n')
    return out
def today_md(out):
    m=out['models']['A_full']
    a=m['scenarios'][0]
    def fmt(row):return ' / '.join(f'{row["p"+str(h)]:.2%}' for h in H)
    def cross(k):
        v=m[f'first_over_{k}']
        return f'{v:.3f}' if v is not None else f'not reached through {m["upper_grid"]:.2f}'
    def row(p,mark):
        return '| '+mark+' | '+' | '.join(f'{p[f"p{h}"]:.2%}' for h in H)+' |'
    result=['# Japan | Yen purchase risk into the BoJ', '',
        f'**{fmt(a)}** over the next **1 / 5 / 10 sessions**. Regime A, full refit without warnings. Treat as conditional model estimates. The {out["bar_date"]} 17:00 New York bid was **{out["close"]:.3f}**. The first session is already under way. The BoJ decision falls in the five-session window.',
        '',f'Last two years’ highest pre-purchase mark **{out["line"]:.3f}**. Current gap {out["features"]["gap_pct"]:+.2f}%. Annualised 20-day realised vol {out["features"]["rv20"]:.2f}%.',
        '','| USDJPY close | 1 session | 5 sessions | 10 sessions |','|---:|---:|---:|---:|',
        *[row(p,f'**{p["close"]:.3f}**' if i==0 else f'{p["close"]:.1f}') for i,p in enumerate(m['scenarios'])],
        '',f'Only the final mark changes. BoJ on, volatility and moves recomputed. Five-session peak **{m["peak_p5"]:.2%} at {m["peak_close"]:.3f}** from current through {m["upper_grid"]:.2f}. First above 25% — {cross(25)}. First above 50% — {cross(50)}.',
        '',f'All-day B gives **{fmt(out["models"]["B_full"]["scenarios"][0])}**. A level alone gives **{fmt(out["models"]["A_level"]["scenarios"][0])}**.',
        '',f'As of 17 Dec 2026, 17:54 Singapore. MoF outcomes certified through {out["certified_through"]}. Assumes no later undisclosed purchase. A uses historical purchases immediately, before quarterly publication. The published-only A fit has {out["models"]["published_A_full"]["fit"]["5"]["hits"]} positive five-session rows. **n = {m["fit"]["5"]["episodes"]} purchase episodes** behind the five-session fit, never the overlapping days. GDELT unavailable. [Checks and data](study.md) · [All curves and inputs](today.json)']
    (ROOT/'today.md').write_text('\n'.join(result)+'\n')
if __name__=='__main__':
    d=read('daily.csv')
    out=live(d)
    today_md(out)
    print((ROOT/'today.md').read_text())
