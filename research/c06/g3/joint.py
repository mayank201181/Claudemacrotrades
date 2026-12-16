"""Independent packed-history replay of real joint matches and mathematical portfolio examples.
Series are relative. All intermediate exposures and moves remain in memory.
"""
import json
from collections import Counter
import itertools
import re
import subprocess
import numpy as np
from numba import njit
from books import HERE,META,changes,common,native,shape,values,warp

DAY=86_400_000
SEED=20261216

@njit
def scores(q,bp,days,w,minimum,method,penalty):
    # Brute force, calendar labels intersected before this stage.
    n,k=q.shape
    t=n-1
    costs=np.full(n,np.inf)
    v=np.empty((n-1,k))
    for i in range(t):
        for j in range(k):
            v[i,j]=(q[i+1,j]-q[i,j])*(1 if bp[j] else 100/abs(q[i,j]))
    segments=np.zeros(n,dtype=np.int32)
    for i in range(1,n):
        segments[i]=segments[i-1]+(days[i]-days[i-1]>14)
    paths=np.zeros((2,w+1,k))
    corrs=np.zeros((2,k,k))
    means=np.empty(k)
    std=np.empty(k)
    for i in range(t,-1,-1):
        r=int(i==t)
        if not r:
            if i<max(60,w) or i+minimum>=t-max(60,w):continue
            if segments[i-max(60,w)]!=segments[i+minimum]:continue
        for j in range(k):
            x=v[i-60:i,j]
            means[j]=x.mean()
            std[j]=np.sqrt(np.sum((x-means[j])**2)/59)
        if np.min(std)<=1e-12:continue
        for j in range(k):
            paths[r,:,j]=(q[i-w:i+1,j]-q[i,j])*(1 if bp[j] else 100/abs(q[i,j]))/std[j]
        if method==3:
            for a in range(k):
                for b in range(a):
                    corrs[r,a,b]=np.sum((v[i-60:i,a]-means[a])*(v[i-60:i,b]-means[b]))/(59*std[a]*std[b])
        if r:continue
        if method==1:
            rho=0.
            for j in range(k):
                x=paths[0,:,j]-paths[0,:,j].mean()
                y=paths[1,:,j]-paths[1,:,j].mean()
                rho+=np.sum(x*y)/np.sqrt(np.sum(x*x)*np.sum(y*y))
            costs[i]=1.-rho/k
        elif method==2:costs[i]=warp(paths[0],paths[1])
        else:
            costs[i]=np.sqrt(np.mean((paths[0]-paths[1])**2))
            if method==3:costs[i]+=penalty*np.sqrt(np.sum((corrs[0]-corrs[1])**2)*2/(k*(k-1)))
    return costs

def turns(days,q,bp):
    t=len(q)-1
    for i in range(t-10,max(t-505,59),-1):
        if max(np.diff(days[i-60:]))>14:return None
        sd=np.std(changes(q[i-60:i+1],bp),ddof=1,axis=0)[0]
        z=native(q[i-10:i+11],10,bp)[:,0]/sd
        if z.min()==0 and min(z[:10].max(),z[11:].max())>=3:return t-i,'low'
        if z.max()==0 and max(z[:10].min(),z[11:].min())<=-3:return t-i,'high'
    return None

def verify(names,counts,err,rng):
    data=[]
    d,q,bp=common(names)
    days=d.astype(int)
    turn=turns(days,q,bp)
    k=len(names)
    sides=np.array([1,-1,1][:k])
    settings=[]
    for name,side in zip(names,sides):
        t,a,unit=values(name)
        data.append(dict(symbol=name,unit=unit,dates=(t.astype(int)*DAY).tolist(),values=a.tolist()))
        tenor=re.match(r'^[A-Z]{2}(2|5|10|30)Y$',name)
        duration={2:1.9,5:4.5,10:8.5,30:17}[int(tenor[1])] if tenor else None
        settings.append(dict(symbol=name,direction=int(side),unit=unit,type='bond' if tenor else 'price',
             weight=float(side*rng.uniform(10,90)),duration=duration))
    methods=['vol','shape','dtw','comove']
    runs=[dict(win=w,minimum=m,method=method,penalty=factor) for w,m,method,factor in
          [(20,60,'vol',.5),(60,120,'shape',.5),(120,250,'dtw',.5),(250,60,'comove',.5),
           (60,60,'comove',.25),(120,120,'comove',1),(20,250,'comove',2)]]
    if turn:runs.append(dict(win='turn',minimum=60,method='vol',penalty=.5))
    sizes=[dict(mode=mode,target=target,rescale=rescale,horizon=h) for mode,target,rescale,h in
           [('eqvol',10,False,20),('eqvol',7.5,True,60),('custom',10,False,120),('custom',10,True,250)]]
    raw=subprocess.check_output(['node',str(HERE/'joint.cjs')],input=json.dumps(dict(legs=data,runs=runs,
                                 descriptions=settings,sizes=sizes)).encode())
    def check(field,a,b):
        diff=np.max(abs(np.asarray(a)-np.asarray(b)))
        assert diff<1e-8,(field,names,diff)
        err[field]=max(err[field],diff)
        counts[field]+=np.size(a)
    for spec,item in zip(runs,json.loads(raw)):
        result=item['result']
        w=spec['win']
        if w=='turn':
            w,kind=turn
            assert result['kind']==kind
            counts['turns']+=1
        assert w==result['width']
        costs=scores(q,np.array(bp),days,w,spec['minimum'],methods.index(spec['method']),spec['penalty'])
        assert result['n']==np.isfinite(costs).sum()
        counts['eligible_distances']+=result['n']
        chosen=[]
        for idx in np.argsort(costs,kind='stable'):
            if not np.isfinite(costs[idx]):break
            if all(abs(j-idx)>=60 for j in chosen):chosen.append(idx)
            if len(chosen)==5:break
        assert len(result['lines'])==len(chosen)+1
        allmoves=[]
        scales=[]
        for pos,(line,i) in enumerate(zip(result['lines'],[len(days)-1]+chosen)):
            if pos:check('winning_distances',costs[i],line['distance'])
            end=min(i+250,len(days)-max(w,60)-2) if pos else i
            gaps=np.flatnonzero(np.diff(days[i:end+1])>14)
            if len(gaps):end=i+gaps[0]
            assert np.array_equal(days[i-w:end+1]*DAY,line['dates'])
            counts['aligned_paths']+=1
            moves=native(q[i-w:end+1],w,bp)
            check('native_moves',moves,np.array(line['moves']).T)
            allmoves.append(moves)
            dx=changes(q[i-60:i+1],bp)
            scales.append(dx.std(axis=0,ddof=1))
            check('vols',scales[-1],line['sigma'])
            sign=np.where(bp,-sides,sides)
            ii=np.triu_indices(k,1)
            check('signed_correlations',np.corrcoef((dx*sign).T)[ii],item['converted'][pos])
        factors=np.array([-s['duration']/100 if s['type']=='bond' else 1 for s in settings])
        ref=changes(q[-61:],bp)*factors
        cov=np.cov(ref.T,ddof=1)*252
        for cfg,book in zip(sizes,item['portfolios']):
            if cfg['mode']=='eqvol':
                base=sides/np.sqrt(np.diag(cov))
                weight=cfg['target']*base/np.sqrt(base@cov@base)
            else:
                weight=np.array([s['weight'] for s in settings])/100
            check('notionals',weight*100,book['weights'])
            check('annual_target_or_custom_vol',np.std(ref@weight,ddof=1)*np.sqrt(252),book['vol'])
            check('risk_shares',100*weight*(cov@weight)/(weight@cov@weight),book['shares'])
            h=cfg['horizon']
            band=np.full((len(chosen),h+1),np.nan)
            for pos,(path,series) in enumerate(zip(book['paths'],allmoves)):
                scale=factors*weight
                if cfg['rescale']:scale=scale*scales[0]/scales[pos]
                contribution=series*scale
                pnl=contribution.sum(axis=1)[:w+h+1]
                check('portfolio_points',pnl,path['y'])
                if not pos:continue
                nav=100+pnl[w:]
                check('drawdown',100*np.min(nav/np.maximum.accumulate(nav)-1),path['drawdown'])
                band[pos-1,:len(nav)]=pnl[w:]
                for horizon in (20,60,120,250):
                    if w+horizon<len(series):check('contributions',contribution[w+horizon],path['contributions'][str(horizon)])
                    else:assert str(horizon) not in path['contributions']
            assert np.array_equal(np.isfinite(band).sum(axis=0),book['band']['count'])
            for key,fn in [('mid',np.nanmedian),('low',np.nanmin),('high',np.nanmax)]:
                check('envelope',fn(band,axis=0),book['band'][key])
            counts['portfolio_runs']+=1
        counts['searches']+=1

def main():
    counts=Counter()
    err=Counter()
    rng=np.random.default_rng(SEED)
    sets=[['SPX','US10Y','DXY'],['SPX','US10Y'],['SPX','US10Y','BRENT'],['SPX','DXY','GOLD'],
          ['NKY','USDJPY','JP10Y'],['KOSPI','USDKRW','US10Y'],['SOX','US10Y','DXY'],
          ['US2Y','US5Y','US30Y'],['WTI','AUDJPY','EURUSD'],['AU2Y','JP5Y','US30Y']]
    skipped=[]
    for names in sets:
        unavailable=[s for s in names if not META[s].get('packed')]
        if unavailable:skipped.append(dict(symbols=names,missing=unavailable))
        else:verify(names,counts,err,rng)
    print(json.dumps(dict(seed=SEED,selections=sets,skipped=skipped,checks=counts,max_abs=err),indent=2))

if __name__=='__main__':main()
