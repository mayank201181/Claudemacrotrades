# Worked example (11 Dec 2026): AMFX year-end extrapolation replication. Usage: python3 -I example_yearend_extrapolation.py <data_dir>; writes to /tmp/amfx_out.
# Kill tests a desk study must include: years-as-observations t, placebo months, dose-response buckets, split halves, by class, follow-through.
import pandas as pd, numpy as np, glob, os, sys
D=sys.argv[1]; meta=pd.read_csv(f"{D}/_meta.csv").set_index("name")
YLD={"UST5Y","UST10Y","UST30Y"}
S={}
for n in meta.index:
    if n=="CSI300": continue
    s=pd.read_csv(f"{D}/{n}.csv",parse_dates=["date"]).drop_duplicates("date",keep="last").set_index("date")["close"].astype(float)
    s=s[s>0] if n not in YLD else s
    s=s[s.index<=pd.Timestamp("2026-12-10")]
    S[n]=s
def at(s,d):
    x=s[s.index<=d]; return (x.index[-1],x.iloc[-1]) if len(x) else (None,None)
def ret(n,a,b): return (b-a)*100 if n in YLD else np.log(b/a)  # yields in bp, else log
def evt(n,s,y,m,dsig,dend,dstart):
    s0=s[(s.index>dstart)&(s.index<=dsig)]
    if len(s0)<0.6*((dsig-dstart).days*5/7): return None
    t0,p0=at(s,dstart); t1,p1=at(s,dsig); t2,p2=at(s,dend)
    if t0 is None or t0<dstart-pd.Timedelta(days=7) or t2<=t1: return None
    full=s[(s.index>=t0)&(s.index<=t1)]
    dr=(full.diff()*100 if n in YLD else np.log(full).diff()).dropna()
    # winsorise to limit bad-tick influence
    sd=dr.clip(dr.quantile(.005),dr.quantile(.995)).std()
    if not sd>0: return None
    ytd=ret(n,p0,p1); fwd=ret(n,p1,p2); nf=len(s[(s.index>t1)&(s.index<=t2)])
    if nf==0: return None
    return dict(asset=n,cls=meta.loc[n,"cls"],year=y,month=m,ytd_z=ytd/(sd*np.sqrt(len(dr))),fwd_z=fwd/(sd*np.sqrt(nf)),
                pnl10=np.sign(ytd)*fwd/(sd*np.sqrt(252))*0.10,ytd=ytd,nf=nf)
rows=[]
for y in range(2000,2027):
    for m in range(2,13):
        dstart=pd.Timestamp(y-1,12,31); dsig=pd.Timestamp(y,m,10)
        dend=pd.Timestamp(y,12,31) if m==12 else pd.Timestamp(y,m+1,1)-pd.Timedelta(days=1)
        if y==2026 and m==12: continue
        for n,s in S.items():
            r=evt(n,s,y,m,dsig,dend,dstart)
            if r: rows.append(r)
E=pd.DataFrame(rows); E["dir_z"]=np.sign(E.ytd_z)*E.fwd_z; E["hit"]=(E.dir_z>0).astype(int)
os.makedirs("/tmp/amfx_out",exist_ok=True); E.to_csv("/tmp/amfx_out/events.csv",index=False)
sel=E[E.ytd_z.abs()>=0.5]
dec=sel[sel.month==12]
print("== DEC 10->31, |YTD|>=0.5sd, 2000-2025 ==")
print("trades",len(dec),"mean dir_z %.3f hit %.1f%%"%(dec.dir_z.mean(),100*dec.hit.mean()))
py=dec.groupby("year").agg(pnl=("pnl10","mean"),z=("dir_z","mean"),n=("asset","count"))
print(py.round(4).to_string())
yz=py.z; print("years positive %d/%d ; per-year t (years as obs) %.2f ; pooled naive t %.2f"%((yz>0).sum(),len(yz),yz.mean()/yz.std()*np.sqrt(len(yz)),dec.dir_z.mean()/dec.dir_z.std()*np.sqrt(len(dec))))
for lab,sub in [("2000-2012",py.loc[:2012]),("2013-2025",py.loc[2013:])]:
    print(lab,"mean z %.3f, yrs+ %d/%d"%(sub.z.mean(),(sub.z>0).sum(),len(sub)))
print("\n== placebo: same rule from 10th to month-end, by month (per-year t) ==")
for m,g in sel.groupby("month"):
    pyz=g.groupby("year").dir_z.mean()
    print(m,"mean %.3f hit %.0f%% yrs+ %d/%d t_yr %.2f"%(g.dir_z.mean(),100*g.hit.mean(),(pyz>0).sum(),len(pyz),pyz.mean()/pyz.std()*np.sqrt(len(pyz))))
print("\n== Dec by |YTD| bucket ==")
dall=E[E.month==12].copy(); dall["b"]=pd.cut(dall.ytd_z.abs(),[0,.25,.5,1,1.5,99])
print(dall.groupby("b",observed=True).agg(mean=("dir_z","mean"),hit=("hit","mean"),n=("asset","count")).round(3).to_string())
print("\n== Dec by asset class ==")
g=dec.groupby("cls"); 
print(pd.DataFrame({"mean_z":g.dir_z.mean(),"hit":g.hit.mean(),"n":g.size(),"yrs+":g.apply(lambda x:(x.groupby('year').dir_z.mean()>0).mean())}).round(3).to_string())
print("\n== USD-bloc check: FX only, dedupe to one USD factor (DXY) vs non-USD crosses ==")
fx=dec[dec.cls.isin(["FX","AsiaFX","EMFX"])]
print("FX trades",len(fx),"mean %.3f"%fx.dir_z.mean())
# Jan follow-through: signal at 10 Dec, hold 31 Dec -> 31 Jan
jr=[]
for y in range(2000,2026):
    for n,s in S.items():
        t0,p0=at(s,pd.Timestamp(y-1,12,31)); t1,p1=at(s,pd.Timestamp(y,12,10)); t2,p2=at(s,pd.Timestamp(y,12,31)); t3,p3=at(s,pd.Timestamp(y+1,1,31))
        if None in (t0,t1,t2,t3) or t0<pd.Timestamp(y-1,12,20) or t3<=t2: continue
        row=E[(E.asset==n)&(E.year==y)&(E.month==12)]
        if row.empty or abs(row.ytd_z.iloc[0])<0.5: continue
        full=s[(s.index>=t2-pd.Timedelta(days=365))&(s.index<=t2)]
        dr=(full.diff()*100 if n in YLD else np.log(full).diff()).dropna(); nf=len(s[(s.index>t2)&(s.index<=t3)])
        jr.append(dict(asset=n,cls=meta.loc[n,"cls"],year=y,z=np.sign(row.ytd_z.iloc[0])*ret(n,p2,p3)/(dr.std()*np.sqrt(nf))))
J=pd.DataFrame(jr)
print("\n== January follow-through (31Dec->31Jan, in YTD dir) ==")
print(J.groupby("cls").z.agg(["mean","count"]).round(3).to_string()); jy=J.groupby("year").z.mean(); print("all mean %.3f yrs+ %d/%d"%(J.z.mean(),(jy>0).sum(),len(jy)))
# current list
cur=[]
for n,s in S.items():
    r=evt(n,s,2026,12,pd.Timestamp(2026,12,10),pd.Timestamp(2026,12,10)+pd.Timedelta(days=1),pd.Timestamp(2025,12,31)) if False else None
    t0,p0=at(s,pd.Timestamp(2025,12,31)); t1,p1=at(s,pd.Timestamp(2026,12,10))
    if t0 is None or t0<pd.Timestamp(2025,12,20): continue
    full=s[(s.index>=t0)&(s.index<=t1)]; dr=(full.diff()*100 if n in YLD else np.log(full).diff()).dropna()
    sd=dr.clip(dr.quantile(.005),dr.quantile(.995)).std(); ytd=ret(n,p0,p1)
    hist=dec[dec.asset==n]
    cur.append(dict(asset=n,cls=meta.loc[n,"cls"],last_date=t1.date(),ytd=round(ytd*(1 if n in YLD else 100),2),unit="bp" if n in YLD else "%",ytd_z=round(ytd/(sd*np.sqrt(len(dr))),2),
        side="LONG" if ytd>0 else "SHORT",hist_n=len(hist),hist_hit=round(hist.hit.mean(),2) if len(hist) else None,hist_mean_z=round(hist.dir_z.mean(),2) if len(hist) else None))
C=pd.DataFrame(cur).sort_values("ytd_z",key=abs,ascending=False); C.to_csv("/tmp/amfx_out/current_2026.csv",index=False)
print("\n== 2026 list (YTD to 10 Dec close) ==")
print(C.to_string(index=False))
