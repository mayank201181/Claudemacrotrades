from rebuild import *
periods=['all','through_2018','2019_2026']
def hac(v):
    return np.sqrt(max(0,v@v+sum(2*(1-i/13)*(v[:-i]@v[i:]) for i in range(1,13))))
def avg(y,w):
    cnt=np.bincount(w,minlength=1409)
    has=cnt>0
    m=np.bincount(w,weights=y,minlength=1409)/np.maximum(1,cnt)
    a=m[has].mean() if has.any() else np.nan
    return a,(m-a*has)/max(1,has.sum()),m,has
def arms(w,l,r,yl,yr,cost=None):
    wl=w[l];wr=w[r]
    a,i,m,u=avg(yl[l],wl);b,j,n,v=avg(yr[r],wr)
    se=hac(i-j)
    shared=u&v
    d=dict(left_n=len(l),left_weeks=u.sum(),left=a,right_n=len(r),right_weeks=v.sum(),right=b,
           weeks=(u|v).sum(),gap=a-b,se=se,lo95=a-b-1.96*se,hi95=a-b+1.96*se,
           both=shared.sum(),share_positive=(m[shared]>n[shared]).mean() if shared.any() else np.nan,
           paired_gap=(m[shared]-n[shared]).mean() if shared.any() else np.nan)
    if cost is not None:
        for p,x,y,z in [('left',l,yl,wl),('right',r,yr,wr)]:
            net=y[x]-cost[x];mu,score,*_=avg(net,z)
            d.update({p+'_cost':avg(cost[x],z)[0],p+'_net':mu,p+'_net_se':hac(score),
                      p+'_win_net':avg((net>0).astype(float),z)[0]})
        d['net_gap']=d['left_net']-d['right_net']
    return d,i-j
def bh(p):
    order=np.argsort(p);q=np.zeros(len(p))
    q[order]=np.minimum(1,np.minimum.accumulate((p[order]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1])
    return q
def write(rows,path):
    pd.DataFrame(rows).to_csv(O/path,index=False,float_format='%.11g')
