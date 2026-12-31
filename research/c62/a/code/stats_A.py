"""Equal calendar-week estimators, long-run uncertainty, common calendar placebos."""
from data_A import *
from calendar_shifts import SHIFTS

def hac(inf):
    # Scores include a zero for weeks with no observation. Twelve lags cover overlapping payoffs.
    v=np.dot(inf,inf)
    for j in range(1,13):
        v+=2*(1-j/13)*np.dot(inf[j:],inf[:-j])
    return np.sqrt(max(0.,v))

def bucket(w,y,c):
    n=np.bincount(w,minlength=NW)
    q=n>0;weeks=int(q.sum())
    if not weeks:return [0,0,np.nan,np.nan,np.nan,np.nan,np.nan],np.zeros(NW)
    total=np.bincount(w,weights=y,minlength=NW)
    wm=total[q]/n[q]
    avg=wm.mean()
    cost=(np.bincount(w,weights=c,minlength=NW)[q]/n[q]).mean()
    win=(np.bincount(w,weights=(y>c)*1.,minlength=NW)[q]/n[q]).mean()
    score=np.zeros(NW)
    score[q]=(wm-avg)/weeks
    return [len(y),weeks,avg,cost,avg-cost,win,hac(score)],score

def one(w,y,c):
    labels=['events','weeks','gross','cost','net','win_net','se']
    a,j=bucket(w,y,c)
    return dict(zip(labels,a)),j
def spread(w,y,c,g):
    o={}
    for flag,label in [(1,'with'),(-1,'against')]:
        s=g==flag
        stats,inf=one(w[s],y[s],c[s])
        o.update({f'{label}_{k}':v for k,v in stats.items()})
        if flag==1:score=inf
        else:score=score-inf
    o['weeks']=len(np.unique(w[g!=0]))
    o['gross_gap']=o['with_gross']-o['against_gross']
    o['net_gap']=o['with_net']-o['against_net']
    o['se']=hac(score)
    o['lo95']=o['gross_gap']-1.96*o['se']
    o['hi95']=o['gross_gap']+1.96*o['se']
    return o,score

def common_delta(a,b):
    est=a[0]['gross_gap']-b[0]['gross_gap']
    se=hac(a[1]-b[1])
    return dict(primary_common=a[0]['gross_gap'],increment=est,increment_se=se,increment_lo90=est-1.645*se,increment_hi90=est+1.645*se)
def save(name,rows):
    pd.DataFrame(rows).to_csv(OUT/(name+'.csv'),index=False,float_format='%.10g')

def arrays(a):
    return {k:v.to_numpy() for k,v in a.items()}
def periods(x):
    return dict(zip(PERIODS,(np.ones(len(x['year']),bool),x['year']<=2018,x['year']>=2019)))
def arm(x,key,judge):
    sign=x['turn_'+key]
    return np.nan_to_num(sign*np.sign(x[judge])).astype(np.int8)
def basepair(x,key,judge,h,returns=None):
    sign=x['turn_'+key]
    v=x[returns or 'y'+str(h)]
    g=arm(x,key,judge)
    valid=(g!=0)&np.isfinite(v)&np.isfinite(x['cost'])
    return sign*v,g,valid

def placebo(a,primary):
    # Move complete state vectors to the same weekday in a shifted W-FRI calendar week.
    # The price tape, unit, availability, evaluation period and forward window stay put.
    n=NW*7
    market=pd.factorize(a.market)[0]
    day=(pd.DatetimeIndex(a.date)-pd.Timestamp(BASE)).days.to_numpy()
    dest=market*n+day
    matrix=np.full(((max(market)+1)*n,3),np.nan)
    matrix[dest]=a[['y5','y20','y60']].to_numpy()
    period=np.zeros(len(matrix),int)
    period[dest]=np.where(a.year<=2018,1,2)
    output=np.empty((len(SHIFTS),3,9))
    unique,idx=np.unique(SHIFTS,return_inverse=True)
    jsonlog=[]
    # One bincount per period and horizon, both sides packed into a common index.
    for j,(key,field) in enumerate(SPEC):
        x=arrays(a[['turn_'+key,'W_last_'+field]])
        g=arm(x,key,'W_last_'+field)
        m=g!=0
        row=market[m]*n
        dt=day[m]
        sg=x['turn_'+key][m].astype(float)
        side=(g[m]<0).astype(int)*NW
        vals=np.empty((len(unique),3,3))
        for i,off in enumerate(np.r_[unique,0]):
            d=(dt+off*7)%n
            loc=row+d
            group=side+d//7
            era=period[loc]
            for hi in range(3):
                v=sg*matrix[loc,hi]
                good=np.isfinite(v)
                code=group[good]+2*NW*(era[good]-1)
                cnt=np.bincount(code,minlength=4*NW).reshape(2,2,NW)
                total=np.bincount(code,weights=v[good],minlength=4*NW).reshape(2,2,NW)
                cnt=np.concatenate((cnt.sum(0,keepdims=True),cnt))
                total=np.concatenate((total.sum(0,keepdims=True),total))
                mu=(total/np.maximum(cnt,1)).sum(axis=2)/(cnt>0).sum(axis=2)
                z=mu[:,0]-mu[:,1]
                if off==0:
                    for pi,p in enumerate(PERIODS):
                        assert np.isclose(z[pi],primary[3*j+hi,p]['gross_gap'],atol=1e-10)
                else:vals[i,:,hi]=z
        output[:,:,3*j:3*j+3]=vals[idx]
        print('completed synchronized shifts',key,field,flush=True)
    for pi,p in enumerate(PERIODS):
        for j in range(9):
            z=output[:,pi,j]
            v=primary[j,p]
            v['placebo_p']=(1+np.sum(abs(z)>=abs(v['gross_gap'])))/(len(z)+1)
            v['placebo_025'],v['placebo_975']=np.quantile(z,[.025,.975])
    save('placebos_A',[dict(draw_id=i+1,shift_weeks=o,period=p,**{f'P{j+1}':output[i,pi,j] for j in range(9)}) for i,o in enumerate(SHIFTS) for pi,p in enumerate(PERIODS)])

def bh(p):
    order=np.argsort(p)
    ranked=np.array(p)[order]*len(p)/np.arange(1,len(p)+1)
    z=np.empty(len(p))
    z[order]=np.minimum.accumulate(ranked[::-1])[::-1]
    return np.minimum(z,1)
