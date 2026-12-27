from study import *
import pickle
H=load('60m'); YY=yields(); ev=pd.read_pickle('/tmp/w/events.pkl')
A=pd.Timestamp('2024-09-10',tz='UTC'); B=pd.Timestamp('2026-12-24 20:00',tz='UTC'); S0=pd.Timestamp('2024-12-20',tz='UTC')
major={k for k in T if T[k]['major']}
MJ=ev[ev.type.isin(major)]
cache={}
def grid(m,hh,mode):
    k=(m,hh,mode)
    if k in cache: return cache[k]
    s=YY[m] if isy(m) else H[m]
    ds=pd.date_range(A.normalize(),B.normalize(),freq='D'); ds=ds[ds.weekday<(5)] if hh<22 else ds[(ds.weekday<4)|(ds.weekday==6)]
    f=(lambda t:abs(ymv(s,t))) if isy(m) else (lambda t:abs(mv(s,t,mode)))
    x=pd.Series([f(d+pd.Timedelta(hours=hh)) for d in ds],index=ds)
    v=x.dropna(); v=v.clip(upper=v.quantile(.995))
    base=v.shift(1).rolling(42,min_periods=20).mean(); n=(v/base).clip(upper=5)
    cache[k]=(n,v); return cache[k]
rows=[]; det={}
for ty,g in ev.groupby('type'):
    ts=g.t[(g.t>=S0)&(g.t<=B)]
    if not len(ts): continue
    co=T[ty]['c']
    for m in CAND[T[ty]['grp']]:
        if not isy(m) and m not in H: print('no',m); continue
        r=dict(type=ty,m=m)
        for mode in ([24] if isy(m) else [4,24]):
            nn=[];rawv=[];base=[];ov=[];dts=[]
            for hh in sorted({t.hour for t in ts}):
                n,v=grid(m,hh,mode); dd=[t.normalize() for t in ts if t.hour==hh]
                x=n.reindex(dd); nn+=list(x); rawv+=list(v.reindex(dd)); dts+=[t for t in ts if t.hour==hh]
                b=n[(n.index>=S0.normalize())&(~n.index.isin([t.normalize() for t in ts]))]; base+=[b]
            b=pd.concat(base); x=pd.Series(nn,index=dts).dropna()
            if len(x)<4 or len(b)<80: continue
            big=np.array([((MJ.t>t-pd.Timedelta(hours=1))&(MJ.t<endt(t,mode))&(MJ.type!=ty)).any() for t in x.index])
            q_=(x.values>b.median())
            r.update({f'r{mode}':x.mean()/b.mean(),f'med{mode}':x.median()/b.median(),f'se{mode}':x.std()/b.mean()/len(x)**.5,f'n{mode}':len(x),f'ab{mode}':int(q_.sum()),f'raw{mode}':np.nanmedian(rawv),f'ord{mode}':None})
            r[f'clean{mode}']=x[~big].mean()/b.mean() if (~big).sum()>=4 else np.nan; r[f'nc{mode}']=int((~big).sum())
            det[(ty,m,mode)]=x
        rows.append(r)
R=pd.DataFrame(rows); R.to_pickle('/tmp/w/r2y.pkl'); pickle.dump(det,open('/tmp/w/det.pkl','wb'))
pd.set_option('display.width',220)
print(R.drop(columns=[c for c in R if c.startswith('ord')]).round(2).to_string())
