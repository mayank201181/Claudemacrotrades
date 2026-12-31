from contrasts import *
from scipy.special import expit
terms=['log_age','stretch','fading','signed_vote','vol_high','peers','dollar_turn']
def features(panel):
    x=panel.x
    z=pd.DataFrame(index=x.index)
    z['log_age']=np.log1p(x.W_last_mom_age)
    z['stretch']=x.stretch
    z['fading']=x.W_last_mom.abs().eq(1).astype(float)
    z['signed_vote']=x.D_vote.where(x.groupby('segment').cumcount()>=252)
    z['vol_high']=x.vol_high
    days=x.day.to_numpy()
    def earlier(d):
        # True if any member of d in same Sat-Fri week on a strictly earlier date
        a=np.zeros((1409,7),bool); a[d//7,d%7]=1
        return np.column_stack([np.zeros(1409),np.maximum.accumulate(a,axis=1)[:,:6]]).ravel()
    for g,f in x.groupby('class'):
        t=f.loc[panel.timely[f.index]]
        any_by_mkt={m:earlier(q.day.values[q.turn_mom.values!=0]) for m,q in t.groupby('market')}
        tot=sum(any_by_mkt.values(),np.zeros(1409*7))
        for m,q in f.groupby('market'):
            v=tot-any_by_mkt.get(m,0)
            z.loc[q.index,'peers']=v[q.day.values]/max(1,len(any_by_mkt)-int(m in any_by_mkt))
    majors='EURUSD USDJPY GBPUSD USDCHF USDCAD AUDUSD NZDUSD USDSEK USDNOK'.split()
    f=x[x.market.isin(majors)&x.NY].pivot(index='day',columns='market',values='close')
    r=np.log(f).diff()
    usd=r.mul([1 if m.startswith('USD') else -1 for m in f.columns]).mean(axis=1).where(r.count(axis=1)>=6).dropna().cumsum()
    dollar=pd.DataFrame({'day':usd.index,'close':usd.values,'high':usd.values,'low':usd.values})
    sig=turns(calc(dollar,.5)[:,1])
    z['dollar_turn']=earlier(dollar.day.values[sig!=0])[days]
    return z
def wt(w):
    return 1/np.bincount(w)[w]
def fit(X,y,w,train):
    a=wt(w[train])
    av=lambda x:np.average(x,weights=a,axis=0)
    mu=av(X[train]);sd=np.sqrt(av((X[train]-mu)**2))
    V=np.column_stack([np.ones(len(y)),(X-mu)/np.where(sd>0,sd,1)])
    Z=V[train];b=np.zeros(Z.shape[1])
    penalty=np.diag([0]+[1]*(len(b)-1))
    for _ in range(40):
        p=expit(Z@b)
        gradient=Z.T@(a*(p-y[train]))+penalty@b
        H=Z.T@((a*p*(1-p))[:,None]*Z)+penalty
        step=np.linalg.solve(H,gradient);b-=step
        if np.max(abs(step))<1e-11:break
    return expit(V@b),b,mu,sd
def tails(score,w):
    a=wt(w); _,idx=np.unique(score,return_inverse=True)
    mass=np.bincount(idx,weights=a)
    cutoff=a.sum()/5
    cum=mass.cumsum()
    return [a*np.clip((cutoff-past)/mass,0,1)[idx] for past in (cum-mass,a.sum()-cum)]
def rankstats(score,w,targets):
    low,high=tails(score,w);d={}
    for name,y in targets.items():
        ok=np.isfinite(y)
        lo=low*ok;hi=high*ok
        if not lo.sum()*hi.sum():continue
        v=np.where(ok,y,0)
        a=np.average(v,weights=lo);b=np.average(v,weights=hi)
        s=np.bincount(w,weights=hi*(v-b)/hi.sum()-lo*(v-a)/lo.sum(),minlength=1409)
        d.update({name+'_bottom':a,name+'_top':b,name+'_gap':b-a,name+'_se':hac(s)})
    return d
def main():
    panel=Panel();x=panel.x
    z=features(panel)
    rows=[];coeff=[];checks=[]
    for variant in ['last','slow','now','q2','q5']:
        t=panel.t if variant in ('last','slow','now') else x[variant+'mom'].values
        event=panel.info[variant+'_event']
        f=z.copy()
        f['stretch']*=t;f['signed_vote']*=t
        ids=np.flatnonzero(event&f.notna().all(axis=1).values)
        y=panel.info[variant+'_hit'][ids]
        w=panel.w[ids];train=~panel.late[ids]
        true='W_now' if variant=='now' else 'W_last'
        still=(x[true+'_mom_sign'].values[ids+20]==t[ids]).astype(float)
        trend=(x[true+'_trend_sign'].values[ids+20]==t[ids]).astype(float)
        # Next close to t+21, distinct from the signal-to-follow interval
        gross=x.move20.values[ids]*t[ids]
        targets={'hit':y,'stay':still,'trend':trend,'gross':gross,'cost':np.where(np.isfinite(gross),panel.cost[ids],np.nan),
                 'net':gross-panel.cost[ids],'double':gross-2*panel.cost[ids],'open_net':x.open20.values[ids]*t[ids]-panel.cost[ids]}
        base=avg(y[train],w[train])[0]
        pred={'base':np.full(len(ids),base)}
        X=f.loc[ids,terms].values
        if variant=='last':
            ref=pd.read_csv(B/'feature_events.csv.gz').set_index(['market','date'])
            key=pd.MultiIndex.from_arrays([x.market.values[ids],x.date.iloc[ids].dt.strftime('%Y-%m-%d')])
            old=ref.reindex(key)
            for k in terms+['hit']:
                diff=(f[k].values[ids] if k!='hit' else y)-old[k].values
                checks.append(dict(field=k,n=len(ids),missing=np.isnan(diff).sum(),differences=(abs(diff)>1e-8).sum(),max_abs=np.nanmax(abs(diff))))
        models={'full':terms,**{k:[k] for k in terms}} if variant=='last' else {'signed_vote':['signed_vote']}
        f['extension']=x.dist*t
        f['near_ma']=t*(x.close-x.groupby('segment').close.transform(lambda s:s.rolling(25).mean()))/x.u
        f['slow_slope']=t*(x.groupby('segment').close.transform(lambda s:s.rolling(25).mean())-x.groupby('segment').close.transform(lambda s:s.rolling(175).mean()))/x.u
        if variant=='last':
            models.update(no_cross_market=terms[:5],daily_only=['near_ma','slow_slope','extension'],daily_vote=['near_ma','slow_slope','extension','signed_vote'])
        for name,ks in models.items():
            p,b,mu,sd=fit(f.loc[ids,ks].values,y,w,train)
            pred[name]=p
            for key,val,mean,std in zip(['intercept']+ks,b,[0]+list(mu),[1]+list(sd)):
                coeff.append(dict(variant=variant,model=name,term=key,mean=mean,sd=std,b=val))
        if variant=='last':
            print('model checks',checks,flush=True)
            for name in ['full','signed_vote']:
                diff=pred[name]-old['p_'+name].values
                checks.append(dict(field=name,n=len(ids),missing=np.isnan(diff).sum(),differences=(abs(diff)>1e-7).sum(),max_abs=np.nanmax(abs(diff))))
        def report(label,keep,models,period='2019_2026'):
            v=np.flatnonzero(keep)
            if not len(v):return
            for k in models:
                p=pred[k]
                def loss(name):return (pred[name][v]-y[v])**2
                g,s,_,u=avg(loss('base')-loss(k),w[v])
                vs,sc,*_=avg(loss('signed_vote')-loss(k),w[v])
                d=dict(variant=variant,period=period,attack=label,model=k,n=len(v),weeks=u.sum(),base=base,
                   rate=avg(y[v],w[v])[0],brier=avg(loss(k),w[v])[0],gain=g,se=hac(s),vs_vote=vs,vs_se=hac(sc))
                d.update(rankstats(p[v],w[v],{key:value[v] for key,value in targets.items()}))
                rows.append(d)
        report('base',train,pred,'through_2018')
        report('base',~train,pred)
        if variant!='last':continue
        core=['full','signed_vote']
        for year in range(2019,2027):report('omit_'+str(year),~train&(panel.yr[ids]!=year),core)
        for group in panel.classes:
            member=panel.cls[ids]==group
            report('omit_'+group,~train&~member,core)
            report('only_'+group,~train&member,core)
        for k,mask in [('ex_2021_23',~np.isin(panel.yr[ids],[2021,2022,2023])),('up',t[ids]>0),('down',t[ids]<0),
            ('monthly',np.isin(ids,panel.monthly(ids))),('verified',panel.safe[ids]),('timely',panel.timely[ids]),
            ('exclude_Friday',~x.fri.values[ids]),('open_sample',x.open_available.values[ids])]:
            report(k,~train&mask,core)
        print('train best',min((r['brier'],r['model']) for r in rows if r['period']==periods[1] and r['model'] in terms))
    write(checks,'feature_audit.csv');write(rows,'prediction.csv');write(coeff,'refit.csv')
if __name__=='__main__':main()
