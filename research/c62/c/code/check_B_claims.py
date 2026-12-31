"""Separate check on the secondary random-date null and path interpretation."""
from contrasts import *
def random_dates(p):
    r=np.random.default_rng(6210)
    x=p.x
    hit=p.info['last_hit'];donor=p.info['last_donor']
    risks=p.info['last_event']
    # Four disjoint cells per segment. The direction cannot be zero at risk.
    group=x.segment.values*10+4*x.late.values+p.L
    out=[]
    for target,val in [('follow',hit),('paired_lift',hit-donor)]:
        ok=np.isfinite(val);obs=np.flatnonzero(risks&ok)
        w=p.w[obs];weight=1/np.bincount(w)[w]
        sim=np.zeros((2,2000));exact=np.zeros(2);ns=np.zeros(2)
        for k in np.unique(group[obs]):
            q=group[obs]==k
            donors=val[ok&(group==k)]
            a=weight[q];period=int(p.late[obs[q][0]])
            sim[period]+=r.choice(donors,(2000,len(a)))@a
            exact[period]+=donors.mean()*a.sum()
            ns[period]+=1
        for j,era in enumerate(periods):
            mask=p.period[j][obs];ii=obs[mask]
            sample=sim.sum(axis=0) if not j else sim[j-1]
            m=avg(val[ii],p.w[ii])[0]
            draws=sample/weight[mask].sum()
            out.append(dict(period=era,target=target,n=len(ii),strata=ns.sum() if not j else ns[j-1],observed=m,
                exact_mean=(exact.sum() if not j else exact[j-1])/weight[mask].sum(),draw_mean=draws.mean(),
                lo=np.quantile(draws,.025),hi=np.quantile(draws,.975),upper=(1+(draws>=m).sum())/2001))
    write(out,'random_C.csv')
def path(p):
    x=p.x;w=p.w
    links=p.link['match']
    rows=[]
    for h in [5,20,60]:
        ix=np.flatnonzero(np.isfinite(x['move'+str(h)])&(x.D_mom_sign*p.L!=0))
        judge=p.L[ix];m=x.D_mom_sign.values[ix]
        start=x.close.values[ix+1]
        scale=x.u.values[ix]
        up=np.full(len(ix),100);down=up.copy()
        hi=np.full(len(ix),-np.inf);lo=-hi
        squares=np.zeros(len(ix))
        for day in range(1,h+1):
            j=ix+1+day
            squares+=(x.close.values[j]-x.close.values[j-1])**2
            hi=np.maximum(hi,x.high.values[j]);lo=np.minimum(lo,x.low.values[j])
            up[(up==100)&(hi>=start+2*np.sqrt(h)*scale)]=day
            down[(down==100)&(lo<=start-2*np.sqrt(h)*scale)]=day
        weekly=np.where(judge>0,up,down);other=np.where(judge>0,down,up)
        hits=(weekly<=h);opposite=other<=h
        metrics={'weekly':hits,'other':opposite,'both':hits&opposite,'first_weekly':weekly<other,
                'first_other':weekly>other,'tie':(weekly==other)&hits,'neither':~hits&~opposite,
                'end_1u':np.abs(x['move'+str(h)].values[ix])<=1,'range_u':(hi-lo)/scale,
                'rv_ratio':np.sqrt(squares/h)*np.where(p.cls[ix]=='yields',100,1)/x.rms.values[ix]}
        for j,era in enumerate(periods):
            for group in ['all']+p.classes:
                for name,st in [('conflict',-1),('agreement',1)]:
                    sel=p.period[j][ix]&(m*judge==st)
                    if group!='all':sel&=p.cls[ix]==group
                    z=w[ix[sel]]
                    rows.append(dict(period=era,group=group,h=h,state=name,n=len(z),weeks=len(np.unique(z)),
                                     **{k:avg(v[sel],z)[0] for k,v in metrics.items()}))
    d=pd.DataFrame(rows)
    b=pd.read_csv(L/'touch.csv')
    b=b[(b.frame=='W_last')&(b.judge=='trend')&(b.k==2)&(b['sample']=='observed')]
    paired=d.merge(b,on=['period','group','h','state'],suffixes=['','_B'],validate='one_to_one')
    assert len(paired)==len(d)
    d['max_abs_difference']=np.max([abs(paired[k]-paired[k+'_B']) for k in metrics],axis=0)
    write(d,'paths_C.csv')
    # Requiring like-for-like monitoring on the event and all donors
    comp=[]
    for n in [11,12]:
        base=p.design(n);ctrl=p.design(n,'match')
        for fresh in [True,False]:
            for j,era in enumerate(periods):
                valid=p.period[j]&p.eligible(base)&p.eligible(ctrl)
                if fresh:valid&=p.t!=0
                full=x.full.values&x.full.values[links].all(axis=1)
                recent=(x.day.values[:,None]-x.day.values[links]).max(axis=1)<=365*5
                same=p.late[links].min(axis=1)==p.late
                for name,cut in [('all',True),('full_HL',full),('donors_5y',recent),('same_era',same)]:
                    ok=valid&cut
                    if ok.sum()<10:continue
                    d=p.controls(n,base,ctrl,ok)
                    comp.append(dict(test=n,period=era,fresh=fresh,sample=name,**d))
    write(comp,'monitoring.csv')
if __name__=='__main__':
    p=Panel();random_dates(p);path(p)
