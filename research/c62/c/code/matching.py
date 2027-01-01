from rebuild import *
kern=ct.CDLL(str(P/'ring.so'))
def ptr(a):return ct.c_void_p(a.ctypes.data)
def five(x,key,eligible,dual=False):
    n=len(x)
    d=np.ascontiguousarray(x.dist,float)
    z=np.ascontiguousarray(x['rank'],float) if dual else np.zeros(n)
    k=np.ascontiguousarray(np.where(np.isfinite(d+z),key,-1),np.int32)
    e=np.ascontiguousarray(eligible,np.int32)
    seg=np.ascontiguousarray(x.segment,np.int32)
    out=np.full((n,5),-1,dtype=np.int32)
    kern.findfive(n,*map(ptr,[d,z,seg,k,e,out]))
    out[out[:,-1]<0]=-1
    return out
def matched(v,ix):
    return np.where(ix[:,4]<0,np.nan,np.asarray(v)[ix].mean(axis=1))
def prepare(x):
    info={}
    dt=x.D_trend.to_numpy()
    t=x.turn_mom.values
    # Prices are observed through t. All donors end by the query session.
    for tag,tr,mom,q in [('last','W_last','W_last',3),('slow','D','W_last',3),
                          ('now','W_now','W_now',3),('q2','W_last','W_last',2),('q5','W_last','W_last',5)]:
        judge=x.D_proxy.values if tr=='D' else x[tr+'_trend'].values
        m=x[mom+'_mom_sign'].values
        at=(m*judge>0)&x.complete.values
        ev=t if q==3 else x['q'+str(q)+'mom'].values
        atdir=np.where(at,-judge,0)
        hit=np.where(at,np.where(judge>0,x[mom+'_mom_dn'],x[mom+'_mom_up'])<=20,np.nan)
        key=np.where(at,3*(judge+1)+dt+1,-1)
        links=five(x,key,ev==0)
        info[tag+'_risk']=atdir
        info[tag+'_event']=at&(ev*judge<0)
        info[tag+'_hit']=hit
        info[tag+'_donor']=matched(hit,links)
        if q==3:np.save(P/(tag+'.npy'),links)
    for tag in ('match','daily','nonturn'):
        ok=np.isfinite(x.move60) if tag!='nonturn' else x.complete&(x.turn_mom==0)
        ix=five(x,0 if tag=='match' else np.where(dt!=0,dt+1,-1),ok,tag=='match')
        np.save(P/(tag+'.npy'),ix)
    np.savez(P/'p10',**info)
    return info
def circular(x,info,mode='any'):
    shifts=pd.read_csv(A/'shifts.csv').shift_weeks.values
    assert np.array_equal(shifts,np.random.default_rng(62000).integers(1,1409,2000))
    offs,which=np.unique(np.r_[0,shifts].astype('int32'),return_inverse=True)
    s=x.turn_vote
    risk=info['last_event']
    if mode=='matched':risk=risk&np.isfinite(info['last_donor'])
    if mode=='any':risk=(x.turn_mom*x.W_last_trend<0)&(x.turn_mom*x.W_last_mom<0)
    a=np.ascontiguousarray(np.column_stack([x.day,pd.factorize(x.market)[0],s,s*x.W_last_vote_sign,
          x.turn_mom*risk,-x.D_mom_sign*x.W_last_trend,x.W_last_trend]),np.int32)
    b=np.ascontiguousarray(np.column_stack([x.move5,x.move20,x.move60,x.path_range,x.path_up,x.path_dn,
         info['last_hit']-info['last_donor'],info['last_risk'],x.late]),float)
    r=np.empty((len(offs),3,6))
    kern.circular(len(a),ptr(a),ptr(b),len(offs),ptr(offs),ptr(r))
    R=r[which]
    np.save(P/'draw',R)
    df=pd.read_csv(B/'placebos_B.csv')
    for i,p in enumerate(['all','through_2018','2019_2026']):
        obs=R[0,i];sim=R[1:,i]
        print(p,obs,'p',((abs(sim)>=abs(obs)).sum(0)+1)/2001)
        print('B shift differences',np.abs(sim[:,3:]-df.loc[df.period==p,['P10','P11','P12']].values).max(0))
    return R
if __name__=='__main__':
    import sys
    x=pd.read_pickle(P/'data')
    info=prepare(x) if len(sys.argv)==1 else np.load(P/'p10.npz')
    circular(x,info,*sys.argv[1:])
