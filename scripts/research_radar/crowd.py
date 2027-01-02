import json,urllib.request,urllib.parse,datetime as dt,statistics as st,math
UA={'User-Agent':'Mozilla/5.0'}
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60))
def yahoo(sym):
    j=get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=20y&interval=1d")['chart']['result'][0]
    out={}
    for t,c in zip(j['timestamp'],j['indicators']['quote'][0]['close']):
        if c: out[dt.datetime.utcfromtimestamp(t).date()]=c
    return out
# futures code, yahoo symbol, sign (+1 if yahoo quote = USD per ccy)
M={'EUR':('099741','EURUSD=X',1),'JPY':('097741','JPY=X',-1),'GBP':('096742','GBPUSD=X',1),'AUD':('232741','AUDUSD=X',1),
   'CAD':('090741','CAD=X',-1),'CHF':('092741','CHF=X',-1),'NZD':('112741','NZDUSD=X',1),'MXN':('095741','MXN=X',-1)}
def cftc(code,ds):
    u=f"https://publicreporting.cftc.gov/resource/{ds}.json?$limit=5000&$where=cftc_contract_market_code='{code}'&$order=report_date_as_yyyy_mm_dd"
    return get(u.replace(' ','%20'))
res={}
import bisect
for ccy,(code,sym,sg) in M.items():
    px=yahoo(sym); ds=sorted(px); 
    rows=cftc(code,'yw9f-hn96')  # TFF, futures and options combined
    ser=[]
    for r in rows:
        d=dt.date.fromisoformat(r['report_date_as_yyyy_mm_dd'][:10])
        oi=float(r['open_interest_all']); net=(float(r['lev_money_positions_long'])-float(r['lev_money_positions_short']))/oi
        ser.append((d,net))
    for H in (20,40):
        cells={'crowd_long':[],'crowd_short':[],'all':[]}
        for i,(d,net) in enumerate(ser):
            if i<156: continue
            hist=[x for _,x in ser[i-156:i]]
            pct=sum(h<net for h in hist)/len(hist)
            # entry = first price date >= report date + 3 (Friday release)
            e=bisect.bisect_left(ds,d+dt.timedelta(days=3))
            if e+H>=len(ds): continue
            r=sg*math.log(px[ds[e+H]]/px[ds[e]])  # ccy return vs USD
            cells['all'].append(r)
            if pct>=0.9: cells['crowd_long'].append(r)
            if pct<=0.1: cells['crowd_short'].append(r)
        res[(ccy,H)]={k:(len(v), round(100*st.mean(v),2) if v else None, round(100*sum(x>0 for x in v)/len(v)) if v else None) for k,v in cells.items()}
        print(ccy,H,ser[156][0],res[(ccy,H)],flush=True)
