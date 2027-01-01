"""Open sensitivity on separate yield indices with common entry and exit source."""
from stats import *
import hashlib,json,subprocess
def main():
    cache=P/'open';cache.mkdir(exist_ok=True)
    x=pd.read_pickle(P/'data')
    info=[]; results=[]
    pieces=[]
    for m,code in [('US5Y','FVX'),('US10Y','TNX'),('US30Y','TYX')]:
        url=f'https://query1.finance.yahoo.com/v8/finance/chart/%5E{code}?period1=946684800&period2=1798675200&interval=1d'
        file=cache/(code+'.json')
        if not file.exists():
            subprocess.run(['curl','-A','Mozilla/5.0 (X11; Linux x86_64)','-fsSL','--max-time','45',url,'-o',str(file)],check=True)
        raw=file.read_bytes()
        obj=json.loads(raw)['chart']['result'][0];meta=obj['meta']
        assert meta['symbol']=='^'+code and meta['dataGranularity']=='1d'
        days=pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
        bars=pd.DataFrame(obj['indicators']['quote'][0],index=days)
        assert days.is_unique
        # Match the same panel dates. Never infer an open or bridge a missing mark.
        f=x[x.market==m].copy()
        z=bars.reindex(f.date);z.index=f.index
        delta=(z.close-f.close).abs()*100
        valid=(z.open>0)&(z.low<=z.open)&(z.high>=z.open)&(z.high>z.low)
        info.append(dict(market=m,series=code,start=days.min().date(),end=days.max().date(),common=delta.count(),
               valid_open=valid.sum(),median_abs_bp=delta.median(),p95_abs_bp=delta.quantile(.95),max_abs_bp=delta.max(),
               url=url,sha256=hashlib.sha256(raw).hexdigest()))
        f['alt_open']=z.open.where(valid);f['alt_close']=z.close
        pieces.append(f)
    write(info,'yield_sources.csv')
    f=pd.concat(pieces,ignore_index=True)
    for h in [5,20,60]:
        t=f.turn_mom.values
        panel=f['move'+str(h)].values*t
        opening=(f.alt_close.shift(-1-h)-f.alt_open.shift(-1)).values*t/f.u.values
        closing=(f.alt_close.shift(-1-h)-f.alt_close.shift(-1)).values*t/f.u.values
        sel=np.isfinite(panel+opening+closing)
        for period,mask in zip(periods,[sel,sel&~f.late.values,sel&f.late.values]):
            for g in ['all',*f.market.unique()]:
                ok=mask if g=='all' else mask&(f.market.values==g)
                for method,y in [('panel',panel),('index_close',closing),('index_open',opening)]:
                    for label,trend in [('week',f.W_last_trend),('slow',f.D_proxy)]:
                        k=t*trend.values
                        d,_=arms(f.week.values,np.flatnonzero(ok&(k>0)),np.flatnonzero(ok&(k<0)),y,y,f.cost.values)
                        results.append(dict(group=g,h=h,period=period,method=method,judge=label,**d))
    write(results,'yield_open.csv')
if __name__=='__main__':main()
