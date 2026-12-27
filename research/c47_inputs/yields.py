import io,csv,json,re,zipfile,sys,datetime as D,pandas as pd,subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/home/user/Claudemacrotrades')
def get(u,t=90):
    r=subprocess.run(["curl","-sL","--max-time",str(t),"-A","Mozilla/5.0",u],capture_output=True); return r.stdout
def ust():
    out={}
    def y(n):
        return list(csv.DictReader(io.StringIO(get(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{n}/all?type=daily_treasury_yield_curve&field_tdr_date_value={n}&page&_format=csv").decode())))
    with ThreadPoolExecutor(6) as p:
        for rows in p.map(y,range(2010,2027)):
            for r in rows:
                d=D.datetime.strptime(r['Date'],'%m/%d/%Y').date().isoformat()
                out[d]=(float(r['2 Yr'] or 'nan'),float(r['10 Yr'] or 'nan'))
    return {'US2Y':{d:v[0] for d,v in out.items()},'US10Y':{d:v[1] for d,v in out.items()}}
def ecb():
    o={}
    for t in ('2Y','10Y'):
        r=csv.DictReader(io.StringIO(get(f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{t}?startPeriod=2010-01-01&format=csvdata").decode()))
        o['EU'+t]={x['TIME_PERIOD']:float(x['OBS_VALUE']) for x in r}
    return o
def boe():
    import openpyxl
    o={'UK2Y':{},'UK10Y':{}}
    for f in ('glcnominalddata','latest-yield-curve-data'):
        z=zipfile.ZipFile(io.BytesIO(get(f"https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/{f}.zip")))
        for n in z.namelist():
            if not n.lower().endswith('.xlsx') or 'nominal' not in n.lower(): continue
            yrs=re.findall(r'(\d{4})',n)
            if yrs and max(map(int,yrs))<2015 and 'present' not in n.lower(): continue
            wb=openpyxl.load_workbook(io.BytesIO(z.read(n)),read_only=True,data_only=True)
            s=[x for x in wb.sheetnames if x.strip().startswith('4')][0]; hd=None
            for r in wb[s].values:
                if str(r[0]).strip()=='years:': hd=list(r); a,b=hd.index(2),hd.index(10)
                elif isinstance(r[0],D.datetime) and hd:
                    if isinstance(r[a],float): o['UK2Y'][r[0].date().isoformat()]=r[a]
                    if isinstance(r[b],float): o['UK10Y'][r[0].date().isoformat()]=r[b]
    return o
def mof():
    o={'JP2Y':{},'JP10Y':{}}
    for p in ('historical/jgbcme_all.csv','jgbcme.csv'):
        L=get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"+p).decode('cp932','replace').splitlines()[1:]
        for r in csv.DictReader(L):
            try: d=D.datetime.strptime(r['Date'],'%Y/%m/%d').date().isoformat()
            except Exception: continue
            for t in ('2Y','10Y'):
                if r[t] not in ('','-') and d>'2010': o['JP'+t][d]=float(r[t])
    return o
def rba():
    L=list(csv.reader(io.StringIO(get("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv").decode('utf-8-sig','replace'))))
    h=[r for r in L if r and r[0]=='Series ID'][0]; o={'AU2Y':{},'AU10Y':{}}
    a,b=h.index('FCMYGBAG2D'),h.index('FCMYGBAG10D')
    for r in L:
        for f in ('%d-%b-%Y','%d/%m/%Y'):
            try: d=D.datetime.strptime(r[0],f).date().isoformat()
            except Exception: continue
            for k,i in (('AU2Y',a),('AU10Y',b)):
                try:o[k][d]=float(r[i])
                except Exception: pass
    return o
def boc():
    j=json.loads(get("https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD,BD.CDN.10YR.DQ.YLD/json?start_date=2010-01-01"))
    o={'CA2Y':{},'CA10Y':{}}
    for r in j['observations']:
        for k,c in (('CA2Y','BD.CDN.2YR.DQ.YLD'),('CA10Y','BD.CDN.10YR.DQ.YLD')):
            if r.get(c,{}).get('v'): o[k][r['d']]=float(r[c]['v'])
    return o
def rik():
    o={}
    for k,c in (('SE2Y','SEGVB2YC'),('SE10Y','SEGVB10YC')):
        o[k]={r['date']:r['value'] for r in json.loads(get(f"https://api.riksbank.se/swea/v1/Observations/{c}/2010-01-01/2026-12-26"))}
    return o
def bok():
    o={'KR3Y':{},'KR10Y':{}}; jobs=[]
    d=D.date(2024,9,1)
    while d<D.date(2026,12,26):
        e=d+D.timedelta(days=13)
        for k,c in (('KR3Y','010200000'),('KR10Y','010210000')): jobs.append((k,c,d,e))
        d=e+D.timedelta(days=1)
    def one(j):
        k,c,a,b=j
        try: return k,[(r['TIME'],float(r['DATA_VALUE'])) for r in json.loads(get(f"https://ecos.bok.or.kr/api/StatisticSearch/sample/json/en/1/10/817Y002/D/{a:%Y%m%d}/{b:%Y%m%d}/{c}",30))['StatisticSearch']['row']]
        except Exception as x: return k,[]
    with ThreadPoolExecutor(4) as p:
        for k,rows in p.map(one,jobs):
            for t,v in rows:o[k][f"{t[:4]}-{t[4:6]}-{t[6:]}"]=v
    return o
def mas():
    from seasonality.moves_feeds import singapore
    o={}
    for sid,_,_,_,days,vals,_ in singapore(D.date(2025,1,1)):
        if sid in('SG2Y','SG10Y'): o[sid]={d.isoformat():v/100 for d,v in zip(days,vals)}
    return o
with ThreadPoolExecutor(9) as p:
    fs={f.__name__:p.submit(f) for f in (ust,ecb,boe,mof,rba,boc,rik,bok,mas)}
allv={}
for n,f in fs.items():
    try: allv.update(f.result())
    except Exception as e: print(n,'FAILED',repr(e)[:300])
s=pd.DataFrame({k:pd.Series(v) for k,v in allv.items()}).sort_index(); s.to_csv('/tmp/w/yields.csv')
for k in s: x=s[k].dropna(); print(k,len(x),x.index[0],x.index[-1],x.iloc[-1],(x.index>='2024-12-26').sum())
