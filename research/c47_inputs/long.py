from study import *
from concurrent.futures import ProcessPoolExecutor
CL={'^GSPC':21,'^NDX':21,'^STOXX50E':16.6,'^GDAXI':16.6,'^FTSE':16.6,'^N225':6.6,'^HSI':8.2,'^HSCE':8.2,'000001.SS':7.1,'^AXJO':6.2,'^NZ50':5,'^GSPTSE':21,'^SSMI':16.6,'^OMX':16.6,'^KS11':6.6,'^KQ11':6.6,'^NSEI':10.1,'^JKSE':9.3,'PSEI.PS':7.3,'^SET.BK':10,'^TWII':5.6,'^KLSE':9,'^STI':9.3}
H1=load('60m')
def dload():
    o={}
    for k,v in S.items():
        if v in('PSEI.PS','^SET.BK','CNH=X'): continue
        r=json.load(open(PX+v.replace('^','_')+'_1d.json'))['chart']['result'][0]
        off=r['meta']['gmtoffset']; idx=pd.to_datetime(np.array(r['timestamp']),unit='s')
        tz=r['meta']['exchangeTimezoneName']; d=idx.tz_localize('UTC').tz_convert(tz).tz_localize(None).normalize()
        s=pd.Series(r['indicators']['quote'][0]['close'],index=d,dtype=float).dropna(); s=s[~s.index.duplicated()]; s=s[s.index.weekday<5]
        s=clean(s,v.endswith('=X')) if v.endswith('=X') else s
        s=np.log(s); s.index=(s.index+pd.Timedelta(hours=CL.get(v,-1 if v.endswith('=X') else 21 if v=='DX-Y.NYB' else 18.4))).tz_localize('UTC'); o[k]=s
    for k,f in dict(USDJPY='JPUS',EURUSD='USEU',GBPUSD='USUK',AUDUSD='USAL',NZDUSD='USNZ',USDCAD='CAUS',USDCHF='SZUS',USDSEK='SDUS',USDNOK='NOUS',USDKRW='KOUS',USDCNH='CHUS',USDSGD='SIUS',USDINR='INUS',USDTWD='TAUS',USDTHB='THUS',USDMYR='MAUS').items():
        x=np.log(pd.read_csv(f'h10/{f}.csv',index_col=0,parse_dates=True).iloc[:,0].dropna()); y=H1[k]; h=y[y.index.hour==17]; h.index=h.index.normalize().tz_localize(None); h=h[(h.index>x.index[-1])&(h.index.weekday<5)&(h.index.day!=25)]
        x=pd.concat([x,h[~h.index.duplicated()]]); x.index=(x.index+pd.Timedelta(hours=16.5)).tz_localize('UTC'); o[k]=x
    e=pd.read_csv('ecb.zip',index_col=0,parse_dates=True).apply(pd.to_numeric,errors='coerce').sort_index()['2009':]
    for k in('IDR','PHP'):
        x=np.log(e[k]/e.USD).dropna(); x.index=(x.index+pd.Timedelta(hours=12.7)).tz_localize('UTC'); o['USD'+k]=x
    u={k[3:]:o[k] for k in o if k.startswith('USD')and len(k)==6}; u.update({k[:3]:-o[k] for k in o if k.endswith('USD')and len(k)==6})
    for cs in CAND.values():
        for c in cs:
            if c not in o and len(c)==6 and c[:3] in u and c[3:] in u: o[c]=(u[c[3:]]-u[c[:3]]).dropna()
    return o
def norm(s,yld=False):
    d=s.diff().abs(); d=d.clip(upper=d.quantile(.998)); b=d.shift(1).rolling(42,min_periods=30).mean(); return (d/b).replace(np.inf,np.nan).clip(upper=5)
if __name__=='__main__':
    D=dload()
    ev0=pd.read_pickle('events.pkl')
    for k in('USDJPY','EURUSD','GOLD'):
        n=norm(D[k]); t=ev0[ev0.type=='US_NFP'].t; p=n.index.searchsorted(t); print(k,{y:[round(np.nanmean([n.iloc[a+j] for a,b in zip(p,t) if b.year in(y,y+1) and a+j<len(n)]),2) for j in(-1,0,1)] for y in range(2010,2026,2)})
    H=H1
    for k in('USDJPY','EURUSD','AUDUSD','USDKRW','USDINR','GOLD','WTI','DXY','SPX','KOSPI'):
        s=D[k][D[k].index>'2025-01-01']; out={}
        for h in(-3,-2,-1,-.4,.6,1.6,2.6):
            x=H[k].reindex(s.index+pd.Timedelta(hours=h),method='ffill'); x.index=s.index; out[h]=round(s.diff().corr(x.diff()),3)
        print(k,out)
    YY=yields(); ev=pd.read_pickle('events.pkl'); D.update(YY); rows=[]
    N={k:norm(s) for k,s in D.items()}
    for ty,g in ev.groupby('type'):
        for m in CAND[T[ty]['grp']]:
            if m not in N: continue
            n=N[m].dropna(); pos=n.index.searchsorted(g.t+pd.Timedelta(minutes=20)); ok=pos<len(n); e=n.iloc[np.unique(pos[ok])]
            lag=[(n.index[p]-t)<pd.Timedelta(days=4) for p,t in zip(pos[ok],g.t[ok])]; e=n.iloc[np.unique(pos[ok][np.array(lag,bool)])] if ok.any() else e
            b=n.drop(e.index)
            for lab,a,z in(('L','2010','2024-12-20'),('A','2010','2027')):
                x=e[(e.index>=a)&(e.index<z)]; y=b[(b.index>=a)&(b.index<z)]
                if len(x)>=8: rows.append((ty,m,lab,x.mean()/y.mean(),x.std()/y.mean()/len(x)**.5,len(x)))
    L=pd.DataFrame(rows,columns='type m w r se n'.split()); L.to_pickle('long.pkl')
