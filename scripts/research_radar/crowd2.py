import json,urllib.request,urllib.parse,datetime as dt,statistics as st,math,bisect
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90))
def yahoo(sym):
    j=get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=20y&interval=1d")['chart']['result'][0]
    return {dt.datetime.utcfromtimestamp(t).date():c for t,c in zip(j['timestamp'],j['indicators']['quote'][0]['close']) if c}
M={'ES':('13874A','ES=F','tff'),'NQ':('209742','NQ=F','tff'),'UST10':('043602','ZN=F','tff'),'WTI':('067651','CL=F','dis'),'GOLD':('088691','GC=F','dis'),'COPPER':('085692','HG=F','dis')}
allc={20:[],40:[]};allu={20:[],40:[]}
for k,(code,sym,kind) in M.items():
    px=yahoo(sym); ds=sorted(px)
    dsid='yw9f-hn96' if kind=='tff' else 'kh3c-gbw2'  # futures and options combined
    rows=get(f"https://publicreporting.cftc.gov/resource/{dsid}.json?$limit=5000&$where=cftc_contract_market_code='{code}'&$order=report_date_as_yyyy_mm_dd".replace(' ','%20'))
    ser=[]
    for r in rows:
        oi=float(r['open_interest_all'])
        if kind=='tff': net=float(r['lev_money_positions_long'])-float(r['lev_money_positions_short'])
        else: net=float(r['m_money_positions_long_all'])-float(r['m_money_positions_short_all'])
        ser.append((dt.date.fromisoformat(r['report_date_as_yyyy_mm_dd'][:10]),net/oi))
    for H in (20,40):
        c=[];u=[]
        for i,(d,net) in enumerate(ser):
            if i<156: continue
            hist=[x for _,x in ser[i-156:i]]; pct=sum(h<net for h in hist)/156
            e=bisect.bisect_left(ds,d+dt.timedelta(days=3))
            if e+H>=len(ds): continue
            a,b=px[ds[e]],px[ds[e+H]]
            if a<=0 or b<=0: continue
            r=math.log(b/a); u+= [r,-r]
            if pct>=0.9: c.append(r)
            if pct<=0.1: c.append(-r)
        w=[x for x in c if x>0]; l=[-x for x in c if x<0]
        print(k,H,ser[156][0],'n',len(c),'crowd win%',round(100*len(w)/len(c)),'mean%',round(100*st.mean(c),2),'win/loss',round(st.mean(w)/st.mean(l),2),flush=True)
        allc[H]+=c; allu[H]+=u
for H in (20,40):
    c=allc[H];u=allu[H]
    f=lambda v:(len(v),round(100*sum(x>0 for x in v)/len(v)),round(100*st.mean(v),2),round(st.mean([x for x in v if x>0])/st.mean([-x for x in v if x<0]),2),round(100*sorted(v)[len(v)//20],2))
    print('POOLED',H,'crowd n,win%,mean%,win/loss,p5%',f(c),'uncond',f(u))
