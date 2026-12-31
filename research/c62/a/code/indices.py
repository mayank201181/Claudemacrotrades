"""Investing cash index fallback per technicals/feeds.investing_index.
IDs cross-checked with hybrid/market_sources.py and investpy. As of 08:44 UTC, 31 Dec.
"""
import requests, pandas as pd, time, concurrent.futures, json
from pathlib import Path
from datetime import date
URL='https://api.investing.com/api/financialdata/historical/'
headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36','domain-id':'www','Origin':'https://www.investing.com','Referer':'https://www.investing.com/'}
ids=dict(SPX=166,NDX=20,RTY=170,N225=178,HSI=179,KOSPI=37426,NIFTY=17940,TAIEX=38017,ASX200=171,SX5E=175,FTSE=27,STI=40006,DAX=172)
zones='New_York New_York New_York Tokyo Hong_Kong Seoul Kolkata Taipei Sydney Berlin London Singapore Berlin'.split()
cache=Path('indexcache')
def fetch(m,y):
    end='2026-12-31' if m in ('TAIEX','KOSPI','ASX200','N225','STI','HSI') else '2026-12-30'
    url=URL+str(ids[m])+f'?start-date={y}-01-01&end-date={min(end,str(y+3)+"-12-31")}&time-frame=Daily'
    p=cache/f'{m}_{y}.json'
    if not p.exists():
        for i in range(5):
            try:
                r=requests.get(url,headers=headers,timeout=35)
                r.raise_for_status()
                payload=r.json()['data']
                p.write_text(json.dumps(payload))
                break
            except Exception as e:
                print(e,flush=True);time.sleep(2**i)
    return json.loads(p.read_text())
def main():
    cache.mkdir(exist_ok=True)
    keys=[(m,y) for m in ids for y in range(2000,2027,4)]
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs={k:pool.submit(fetch,*k) for k in keys}
        rows=[];meta=[]
        for m,z in zip(ids,zones):
            x=pd.DataFrame([r for k,f in jobs.items() if k[0]==m for r in f.result()])
            x['date']=x.rowDateTimestamp.str[:10]
            x=x.drop_duplicates('date').sort_values('date').reset_index(drop=True)

            cols=['open','high','low','close']
            for c,s in zip(cols,['open','max','min','close']):
                x[c]=pd.to_numeric(x['last_'+s+'Raw'],errors='coerce').round(2)
            x=x[x.close>0].copy()
            stale=(x.high==x.low)&(x.close==x.close.shift())&(x.close==x.high)
            x=x.loc[~stale].copy()
            bad=(x.low<=0)|(x.low>x[['open','close']].min(axis=1))|(x.high<x[['open','close']].max(axis=1))|x[cols].isna().any(axis=1)|(x.high/x.low>1.5)|(x.low==x.high)
            x['basis']='high_low'
            x.loc[bad,'basis']='close'
            for c in cols[:3]:x.loc[bad,c]=x.close[bad]
            x['clock']=z+' cash close'
            x['market']=m;x['class']='indices'
            print(m,len(x),x.date.iloc[0],x.date.iloc[-1],sum(bad),x.close.iloc[-1],pd.to_datetime(x.date).diff().max(),x.loc[x.close.pct_change().abs()>.2,['date','close']].to_dict('records'),flush=True)
            rows.append(x[['market','class','date']+cols+['basis','clock']])
            meta.append([m,URL+str(ids[m]),f'Local cash index, {stale.sum()} unchanged flat bars removed, {bad.sum()} flat or invalid ranges set to close only.'+(' Total return index.' if m=='DAX' else (' Includes vendor back history before Apr 2000.' if m=='ASX200' else ''))])
    pd.concat(rows).to_csv('indices.csv',index=False)
    pd.DataFrame(meta,columns=['market','source','warnings']).to_csv('indicesmeta.csv',index=False)
if __name__=='__main__':main()
