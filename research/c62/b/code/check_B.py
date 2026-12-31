"""Independent pairing, counts, spread, multiplicity, and shifted-state audit."""
from state_B import *
from matches import rank21,supported
def run():
    verify()
    s=pd.read_pickle(WORK/'state.pkl').reset_index()
    b=states.read()
    e=pd.read_csv(OUT/'events_B.csv.gz',parse_dates=['date'])
    np.testing.assert_array_equal(e.date,s.date)
    assert (e.market==s.market).all() and (e.id==e.index).all()
    rng=np.random.default_rng(62089)
    checks=[]
    def check(name,n,err,tol=1e-8):
        checks.append(dict(check=name,comparisons=n,max_error=err,tolerance=tol))
        assert err<tol,checks[-1]
    t=pd.read_csv(OUT/'tests_B.csv').set_index(['test','period'])
    touch=pd.read_csv(OUT/'touch.csv')
    touch=touch.query("group=='all' and sample=='observed' and frame=='W_last' and judge=='trend' and k==2 and h==20")
    for period in PERIODS:
        j=touch[touch.period==period].set_index('state')
        for test,col in [('P11','range_u'),('P12','weekly')]:
            a=t.loc[(test,period)]
            check('touch '+test+' '+period,2,max(abs(a.left-j.loc['conflict',col]),abs(a.right-j.loc['agreement',col])))
    seg=s.segment.to_numpy()
    g=s.date.dt.year.le(2018).to_numpy()
    daily=s.D_trend.to_numpy()
    dist=s.distance.to_numpy()
    rank=rank21(b)
    good=np.isfinite(dist)&(s.unit.to_numpy()>0)
    no=s.turn_mom.to_numpy()==0
    mom=s.W_last_mom_sign.to_numpy()
    weekly=s.W_last_trend.to_numpy()
    valid20=supported(b,20)
    valid61=supported(b,61)
    # Brute force candidate sorting on a sample, independent of the C++ search.
    for key in ['match','daily','last','now','slow','nonturn']:
        ix=np.load(WORK/(key+'.npy'))
        ids=rng.choice(np.flatnonzero(ix[:,0]>=0),300,replace=False)
        bad=0
        judge=s[dict(slow='D_proxy',now='W_now_trend').get(key,'W_last_trend')].to_numpy()
        mm=s.W_now_mom_sign.to_numpy() if key=='now' else mom
        for i in ids:
            a=np.flatnonzero((seg[:i-60]==seg[i])&good[:i-60])
            if key=='match':
                a=a[np.isfinite(rank[a])&valid61[a]]
            else:
                a=a[(daily[a]==daily[i])&(daily[a]!=0)]
                if key=='daily':a=a[valid61[a]]
                else:
                    a=a[valid20[a]&no[a]]
                    if key!='nonturn':a=a[(mm[a]==mm[i])&(judge[a]==judge[i])]
            d=(dist[i]-dist[a])**2
            if key=='match':d+=(rank[i]-rank[a])**2
            choice=a[np.argsort(d,kind='stable')[:5]]
            bad+=int(not np.array_equal(ix[i],choice))
        check(key+' nearest five',len(ids),bad)
    ids=np.flatnonzero(e.p10_event)
    assert (e.turn_mom.iloc[ids].to_numpy()*weekly[ids]<0).all()
    assert (e.turn_mom.iloc[ids].to_numpy()*mom[ids]<0).all()
    ix=np.load(WORK/'last.npy')
    members=np.column_stack([ids,ix[ids]])
    x=np.zeros(members.shape,bool)
    for j in range(1,21):x|=mom[members+j]==-weekly[ids,None]
    check('direct P10 events and donors',members.size,
          max(abs(e.follow.to_numpy()[ids]-x[:,0]).max(),abs(e.p10_match.to_numpy()[ids]-x[:,1:].mean(axis=1)).max()))
    # Independent signed tape join on market and wrapped date, shifted off calendar.
    schedule=pd.read_csv(OUT/'placebos_B.csv')
    day=(e.date-pd.Timestamp(BASE)).dt.days.to_numpy()
    md=pd.factorize(e.market)[0]*NW*7
    key=pd.Index(md+day)
    signed=s.turn_mom.to_numpy()
    direction=np.sign(weekly)
    risk=(direction*signed<0)&(signed*mom<0)
    group=direction*s.D_mom_sign.to_numpy()
    err=[]
    c=b.close.to_numpy()*np.where(b['class'].eq('yields'),100,1)
    hi=b.high.to_numpy()*np.where(b['class'].eq('yields'),100,1)
    lo=b.low.to_numpy()*np.where(b['class'].eq('yields'),100,1)
    u=s.unit.to_numpy()
    entry=np.roll(c,-1)
    above=np.maximum.reduce([np.roll(hi,-j) for j in range(2,22)])-entry
    below=entry-np.minimum.reduce([np.roll(lo,-j) for j in range(2,22)])
    thresh=2*np.sqrt(20)*u
    good=np.isfinite(e.range_u.to_numpy())
    for draw in [0,1,38,600,1429,2000]:
        offsets=schedule[schedule.draw_id==draw].set_index('period')
        n=int(offsets.shift_weeks.iloc[0]) if draw else 0
        src=key.get_indexer(md+(day-7*n)%(NW*7))
        opp=(src>=0)&risk[src]&e.p10_at_risk.to_numpy()&(signed[src]*weekly<0)&e.p10_match.notna().to_numpy()
        y=(e.follow-e.p10_match).to_numpy()
        z=np.where(direction[src]>0,above,below)>=thresh
        p=(src>=0)&good
        for period,mask in zip(PERIODS,[np.ones(len(g),bool),g,~g]):
            def wt(v,flag):
                a=flag&mask
                return pd.Series(v[a]).groupby(e.week.to_numpy()[a]).mean().mean()
            def delta(v):
                return wt(v,p&(group[src]<0))-wt(v,p&(group[src]>0))
            v=[wt(y,opp),delta(e.range_u.to_numpy()),delta(z)]
            for field,val in zip(['P10','P11','P12'],v):
                ref=offsets.loc[period,field] if draw else t.loc[(field,period),'gap']
                err.append(abs(ref-val))
    check('calendar joins, six offsets including zero',len(err),max(err))
    family=pd.read_csv(OUT/'family.csv')
    from scipy.stats import false_discovery_control
    check('BH twelve',12,abs(false_discovery_control(family.p.to_numpy())-family.q12).max())
    err=[]
    for (field,period),row in t.iterrows():
        v=schedule[schedule.period==period][field]
        assert len(v)==2000
        err.append(abs((1+(abs(v)>=abs(row.gap)).sum())/2001-row.shift_p))
    check('two-sided shift p',9,max(err))
    save('validation_B.csv',checks)
if __name__=='__main__':run()
