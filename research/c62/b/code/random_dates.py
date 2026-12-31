"""Randomly reassign each event to a date in its own stratum. Sampling with
replacement. Equivalent values are compressed to their empirical distribution.
Calendar weights and direction are retained on the original events."""
from state_B import *
from matches import supported

def follow(tape,target,h):
    """Any time in the next h rows. Caller restricts to complete windows."""
    positive=pd.Series(tape>0).rolling(h).max().shift(-h).to_numpy()
    negative=pd.Series(tape<0).rolling(h).max().shift(-h).to_numpy()
    return np.where(target>0,positive,negative)

def random_dates():
    verify()
    rng=np.random.default_rng(6210)
    s=pd.read_pickle(WORK/'state.pkl')
    wk=np.asarray((s.index-pd.Timestamp(BASE)).days//7)
    era=np.asarray(s.index.year>=2019)
    seg=s.segment.to_numpy()
    tr=s.turn_mom.to_numpy()
    rows=[];B=2000
    def simulate(y,pool,events,keys,info):
        i=np.flatnonzero(events)
        result=np.empty((B,3))
        w=np.empty((len(i),3))
        for j,p in enumerate(PERIODS):
            mask=[np.ones(len(i),bool),~era[i],era[i]][j]
            weeks=wk[i][mask]
            cnt=np.bincount(weeks,minlength=NW)
            w[:,j]=0
            w[mask,j]=1/(cnt[weeks]*np.count_nonzero(cnt))
        obs=y[i]@w
        result[:]=0.
        strata=np.unique(keys[i])
        for k in strata:
            weights=w[keys[i]==k]
            choices=y[pool&(keys==k)]
            assert np.isfinite(choices).all() and len(choices)
            draws=rng.choice(choices,size=(B,len(weights)))
            result+=draws@weights
        for j,p in enumerate(PERIODS):
            a=result[:,j]
            v=w[:,j]>0
            rows.append(dict(**info,period=p,events=v.sum(),weeks=len(np.unique(wk[i][v])),
                 strata=len(np.unique(keys[i][v])),draws=B,observed=obs[j],null_mean=a.mean(),
                 null_lo95=np.quantile(a,.025),null_hi95=np.quantile(a,.975),difference=obs[j]-a.mean(),
                 p_upper=(1+(a>=obs[j]-1e-12).sum())/(B+1)))
    for frame in ['W_last','W_now']:
        side=s[frame+'_trend'].to_numpy()
        mo=s[frame+'_mom_sign'].to_numpy()
        base=(mo*side>0)&(s.unit.to_numpy()>0)
        keys=seg*4+2*era+(side>0)
        for h in (20,40,60):
            pool=base&supported(s,h)
            event=pool&(tr*side<0)
            for field,tape in [('mom',mo),('trend',side)]:
                y=follow(tape,-side,h)
                info=dict(frame=frame,h=h,target=field)
                simulate(y,pool,event,keys,dict(**info,measure='follow'))
                if frame=='W_last' and h==20 and field=='mom':
                    match=np.load(WORK/'last.npy')
                    elig=pool&(match[:,0]>=0)
                    d=y-y[match].mean(axis=1)
                    simulate(d,elig,event&elig,keys,dict(**info,measure='paired_lift'))
                    simulate(y,elig,event&elig,keys,dict(**info,measure='paired_follow'))
    save('random_dates.csv',rows)
if __name__=='__main__':random_dates()
