import json,urllib.request,urllib.parse,datetime as dt,math
import numpy as np
UA={'User-Agent':'Mozilla/5.0'}
def yahoo(sym):
    j=json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=20y&interval=1d",headers=UA),timeout=60))['chart']['result'][0]
    return {dt.datetime.utcfromtimestamp(t).date():c for t,c in zip(j['timestamp'],j['indicators']['quote'][0]['close']) if c}
vix=yahoo('^VIX'); v3=yahoo('^VIX3M')
print('last VIX date',max(vix),'VIX3M',max(v3))
for sym in ['EURUSD=X','JPY=X','AUDUSD=X','GBPUSD=X','CHF=X','CAD=X']:
    px=yahoo(sym); ds=[d for d in sorted(px) if d in vix and d in v3 and d>=dt.date(2008,1,1)]
    p=np.array([px[d] for d in ds]); r=np.diff(np.log(p)); r=np.concatenate([[0],r])
    X=[];Y=[];inv=[]
    for i in range(21,len(ds)-5):
        trail=np.sum(r[i-19:i+1]**2)/20; fwd=np.sum(r[i+1:i+6]**2)/5
        if trail<=0 or fwd<=0: continue
        ratio=vix[ds[i]]/v3[ds[i]]
        X.append([1,math.log(trail),math.log(vix[ds[i]]),1.0 if ratio>1 else 0.0]); Y.append(math.log(fwd)); inv.append(ratio>1)
    X=np.array(X);Y=np.array(Y)
    n=len(Y); split=int(n*0.6)
    b=np.linalg.lstsq(X[:split],Y[:split],rcond=None)[0]
    b0=np.linalg.lstsq(X[:split,:3],Y[:split],rcond=None)[0]
    e1=Y[split:]-X[split:]@b; e0=Y[split:]-X[split:,:3]@b0
    oos=1-np.sum(e1**2)/np.sum(e0**2)
    bf=np.linalg.lstsq(X,Y,rcond=None)[0]
    # HAC-ish: block bootstrap of the dummy coef, blocks of 20
    rng=np.random.default_rng(0); bs=[]
    idx=np.arange(n)
    for _ in range(300):
        st=rng.integers(0,n-20,size=n//20); s=np.concatenate([np.arange(k,k+20) for k in st])
        bs.append(np.linalg.lstsq(X[s],Y[s],rcond=None)[0][3])
    lo,hi=np.percentile(bs,[2.5,97.5])
    print(sym,'n',n,'inverted days',int(np.sum(inv)),'dummy coef (log var, full)',round(bf[3],3),'95%',round(lo,3),round(hi,3),'=> fwd vol x',round(math.exp(bf[3]/2),3),'| OOS R2 gain vs trail+VIX',round(100*oos,2),'%')
