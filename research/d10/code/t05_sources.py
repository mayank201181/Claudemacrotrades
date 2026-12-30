"""D10 India. Public release-calendar ledgers and local market panels."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha1, sha256
import json
import re
import time
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests

from rbi_sources import BILLS, RBI, WORKING as PRIOR, auction_files
from sources import CODE, END, WORK

HERE = WORK/'t05'
HERE.mkdir(exist_ok=True, parents=True)
LIMIT = 200_000


def calendar():
    rows = []
    for y in range(2010,2027):
        obj = json.loads((PRIOR/f't06_{y}.json').read_bytes())
        assert not obj['truncated']
        for row in obj['tree']:
            name = row['path']
            if '_Press-Release_' not in name:
                continue
            date, _, code, title = name.split('_',3)
            if not code.isdigit():
                assert not re.search("money market oper|treasury bills?|t-bill",name,re.I), name
                continue
            if pd.Timestamp(date)>END:
                continue
            rows.append((int(code), pd.Timestamp(date), title[:-3], row['sha'], RBI+str(y)+'/'+quote(name)))
    all_rows = pd.DataFrame(rows,columns=["id","event","title","sha","url"])
    dup = all_rows.id.duplicated(keep=False)
    assert not all_rows.loc[dup,"title"].str.contains("money market oper|treasury bills?|t-bill",case=False).any()
    return all_rows.loc[~dup].set_index("id",verify_integrity=True)


def blob(i, row):
    prior = PRIOR/f't06_rbi{i}.md'
    file = prior if prior.exists() else (BILLS/f'{i}.md' if (BILLS/f'{i}.md').exists() else HERE/f'rbi{i}.md')
    if not file.exists():
        assert row.url.startswith(RBI)
        r = requests.get(row.url,timeout=60,allow_redirects=False,headers={'User-Agent':'D10-public-research/1.0'})
        if r.status_code != 200:
            raise RuntimeError(f'RBI {i}: HTTP {r.status_code}')
        file.write_bytes(r.content)
        time.sleep(.4)
    body = file.read_bytes()
    assert sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()==row.sha
    return body.decode().split('PAGE 1 -->',1)[-1]


def money_titles(cal):
    p = cal[cal.title.str.contains('money market oper',case=False)].copy()
    x = p.title.str.replace(r'^.*?as (?:on|at) ', '',regex=True,flags=re.I).str.split(' (',regex=False).str[0]
    p["balance"] = pd.to_datetime(x.str.replace(r"\s+,",",",regex=True).str.replace("^Sep ","September ",regex=True),format='%B %d, %Y',errors='coerce')
    return p


def pull(df):
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda pair: blob(*pair),df.iterrows()))


def week_ends(cal):
    m = money_titles(cal)
    assert m.balance.notna().all(), m[m.balance.isna()].title.tolist()
    w = m.loc[m.balance.between('2010-01-01','2026-12-18') & (m.balance.dt.weekday<5)].sort_values(['balance','event'])
    return w.groupby(w.balance.dt.to_period('W-FRI')).tail(1)

# Manual layout index for table cells separated from their headers by PDF extraction.
# Each permutation returns notified, received and accepted, in that order, for
# the three tenors. -1 marks a printed dash, verified against the absent cut-off.
LAYOUT = {}
def shapes(keys, slots):
    for i in keys:
        assert i not in LAYOUT
        LAYOUT[i] = slots


shapes([48462,48678,48730,48905,48955,49021,49095,49217,49334,49494,49566,
        49644,49669,49740,49806,61734,61788,62773,62953,63291,63402,63501,63696,63995,64156],
       [0,5,6,1,7,8,2,9,10])
shapes([48620],[0,6,7,1,8,9,2,10,11])
shapes([49267,49471,49778,50922,61338],[0,3,4,1,5,6,2,7,8])
shapes([49386,56964,57271,59235,59857,60277,60639,63150],[0,5,10,1,6,11,2,7,12])
shapes([49419,49535,50648,52723,54491,54863,55221,55403,55504],[0,5,8,1,6,9,2,7,10])
shapes([48507,55341],[0,1,2,3,7,8,4,9,10])
shapes([49928],[0,1,2,4,8,10,5,9,11])
shapes([50236],[0,5,13,1,6,14,2,7,8])
shapes([50577],[0,1,2,3,4,5,7,8,9])
shapes([55431],[0,1,2,3,5,6,-1,7,8])
shapes([55761,55942,56817],[0,2,3,1,4,5,6,7,8])
shapes([56623],[0,3,6,1,4,7,2,5,8])
shapes([59472],[0,1,2,3,6,7,4,8,9])
shapes([59801],[0,1,2,3,4,5,-1,-1,6])
shapes([59899],[0,1,10,2,3,11,4,5,12])
shapes([62440,63838],[0,1,2,3,4,5,-1,-1,-1])
shapes([62856],[0,5,6,1,7,8,2,-1,-1])
shapes([63918],[0,5,8,1,6,9,2,-1,10])


def amounts(text):
    s=re.sub(r'(?<=\d),(?=\d)','',text)
    return [v for v in map(float,re.findall(r'\d+(?:\.\d+)?',s))
            if 500<=v<300000 and not 2008<=v<=2027]


def issue(i, row, b):
    s = re.split(r'Notified\s+Amount',b,maxsplit=1,flags=re.I)[-1]
    numbers=amounts(s)
    single=re.match(r'^(\d+)',row.title)
    if single:
        t=int(single[1])
        notes=[t]
        if i in {29106,29107,33923,36078,36319,36320}:
            assert re.search(r'YTM\s*[-:]\s*[-0]',b), i
            numbers=numbers[:2]+[0.]
        a=np.array(numbers[:3]).reshape(3,1)
    else:
        notes=[91,182,364]
        if i in [48569,49708,53054,54821,54946,55691,50614]:
            numbers=amounts(b)
            if i==54821: numbers=numbers[2:]
        if i in [49960,50331]:
            numbers=numbers[:3]+amounts(b)[:6]
        slots=LAYOUT.get(i,range(9))
        a=np.array([numbers[j] if j>=0 else 0. for j in slots]).reshape(3,3)
    notified,received,accepted=a
    assert (notified%500==0).all() and (notified>=1000).all(),(i,numbers,a)
    assert (received>=accepted).all() and (received>0).all(),(i,numbers,a)
    assert (accepted<=notified+.001).all(),(i,numbers,a)
    assert len(re.findall(r'YTM\s*(?:is)?[-:–| ]*\d+[.]\s*\d+',b,re.I)) == (accepted>0).sum() or i in {23265,38821}, i
    return [(row.event,i,n,t,v,w,row.sha) for n,t,v,w in zip(notes,notified,received,accepted)]


def auctions(cal):
    rows=[]
    for f,url,digest in auction_files():
        i=int(f.stem)
        row=cal.loc[i]
        assert url==row.url and digest==row.sha
        rows.extend(issue(i,row,blob(i,row)))
    result=pd.DataFrame(rows,columns=['event','release_id','days','notified','bids','award','blob'])
    result=result.sort_values(['event','days','release_id'])
    result['share_bids_rejected']=1-result.award/result.bids
    result['share_notified_filled']=result.award/result.notified
    return result


RAW = 'https://raw.githubusercontent.com/'
IMF = 'indiamacrofinance/indiamacrofinance/942b5c54131b978cbe1218731216b422ac34ad47/data/series/'
EXTRA = {
    HERE/'indiamacrofinance-usdinr_ref.csv': IMF+'usdinr_ref.csv',
    HERE/'tbill_91d.csv': IMF+'tbill_91d.csv',
    HERE/'net_liquidity.csv': 'adityashukla2615/sovereigndesk/d958b0f2ea3e449ff4da48b89589974a8a779a5e/data/seed/rbi/hist/net_liquidity.csv',
    HERE/'WhiteChair-yields.json': 'WhiteChair/tzofeh/fc0de41fa5ba45bc0e28cc255dbe3ffc46e114c7/data/yields.json',
    HERE/'DTRcodes-data.json': 'DTRcodes/Overview/6c354a465af84750df11d6f3c753da46c3748445/docs/data.json',
    PRIOR/'aswinv90_data_MACRO_in10y_bond_yield.csv':
        'aswinv90/indian-market-historical-data/c9df03b57263497ff7125e2aa8f61a7a27e457fb/data/MACRO/in10y_bond_yield.csv',
    PRIOR/'santoshguntuku_data_manual_India 10-Year Bond Yield Historical Data.csv':
        'santoshguntuku/Santosh_23B2158/01662e4ada89c2d99597735b7d332852f2d97695/data/manual/India%2010-Year%20Bond%20Yield%20Historical%20Data.csv',
    PRIOR/'ratecurve-web_public_data_notices.json': 'ratecurve-web/site/7cb772edf5d8bcce35de87b87de6244c59bae29b/public/data/notices.json'
}


CIRCULARS='rhnvrm/exchange-circulars/756d353296a9a67affbe5480d65dbb6d89252f28/hugo-site/content/circulars/rbi/2026/'
CUTOFF='rbi-2026-12-23-ddef2754f4de9690-91-day-182-day-and-364-day-t-bill-auction-result-cut-off.md'
RESULT='rbi-2026-12-23-e5c11eecadcd983d-treasury-bills-full-auction-result.md'
for filename in (CUTOFF,RESULT):
    EXTRA[PRIOR/filename]=CIRCULARS+filename


def extra():
    rows=[]
    for f,path in EXTRA.items():
        if not f.exists():
            r=requests.get(RAW+path,allow_redirects=False,timeout=60)
            if r.status_code!=200: raise RuntimeError(f'{f.name}: {r.status_code}')
            f.write_bytes(r.content)
        rows.append((f.name,RAW+path,sha256(f.read_bytes()).hexdigest()))
    # Shared inputs are verified by rbi_sources.py against the pinned D08/D09 manifests.
    primary=pd.read_csv(PRIOR/'d08t11_sources.csv')
    liq=pd.read_csv(PRIOR/'d09t06_sources.csv')
    for source in [primary.loc[primary.file.isin(['laf.xlsx','data_seed_manifest.json','extension.parquet',
                    'fbil_usdinr.csv','data_seed_fbil_gsec_par_2Y.csv','data_seed_fbil_gsec_par_10Y.csv'])],
                   liq.loc[liq.file.eq('t06_liq.csv')]]:
        rows.extend((r.file,r.url,r.sha256) for r in source.itertuples())
    url=primary.loc[primary.file.eq('data_seed_manifest.json'),'url'].item()
    rows.append(('bill3m.csv',url.replace('manifest.json','fbil/tbill/3M.csv'),sha256((PRIOR/'bill3m.csv').read_bytes()).hexdigest()))
    assert 'T13:55:00+05:30' in (PRIOR/CUTOFF).read_text()
    assert 'T15:40:00+05:30' in (PRIOR/RESULT).read_text()
    pd.DataFrame(rows,columns=['file','url','sha256']).to_csv(CODE/'t05_sources.csv',index=False)


def markets():
    """D08 T11 source checks and FBIL bond-basis conversion, extended through 23 Dec."""
    from markets import h10
    def load(f):
        return json.loads((PRIOR/f).read_bytes())
    def seed(name,file):
        meta,=[r for r in load('data_seed_manifest.json')['series'] if r['file']==name]
        assert sha256((PRIOR/file).read_bytes()).hexdigest()==meta['sha256']
        return pd.read_csv(PRIOR/file,index_col='date',parse_dates=['date']).value
    spot=seed('fbil/usdinr.csv','fbil_usdinr.csv')
    recent=pd.read_csv(HERE/'indiamacrofinance-usdinr_ref.csv',index_col='period',parse_dates=['period']).value.loc[:END]
    same=spot.index.intersection(recent.index)
    np.testing.assert_allclose(spot.loc[same],recent.loc[same],atol=1e-9)
    spot=pd.concat([spot,recent.loc[recent.index>spot.index[-1]]])
    bills=seed('fbil/tbill/3M.csv','bill3m.csv')
    src=pd.read_csv(PRIOR/'d08t11_sources.csv',parse_dates=['date']).set_index('file')
    tail={}
    def add(f,d,white):
        doc=json.loads(f.read_bytes())
        if white:
            m,=[r for r in doc['countries'] if r['code']=='IN']
            assert pd.Timestamp(m['asOf'])==d and m['source']=='Financial Benchmarks India G-Sec par yield curve'
        else:
            m=doc['sections']['india_yields']
            assert pd.Timestamp(m['as_of'])==d and not m['stale'] and m['via']=='FBIL par yield (semi-annual)'
        values={k:m['yields'][k] for k in ['2Y','10Y']}
        assert tail.setdefault(d,values)==values
    for name,r in src[src.role.isin(['FBIL 2y and 10y par','FBIL DTR par'])].iterrows():
        add(PRIOR/name,r.date,r.role=='FBIL 2y and 10y par')
    add(HERE/'WhiteChair-yields.json',END-pd.Timedelta(days=1),True)
    add(HERE/'DTRcodes-data.json',END,False)
    raw=pd.read_parquet(PRIOR/'extension.parquet')
    raw.date=pd.to_datetime(raw.date)
    def par(tenor):
        x=seed(f'fbil/gsec/par/{tenor}.csv',f'data_seed_fbil_gsec_par_{tenor}.csv')
        ann=raw[raw.tenor_years==int(tenor[:-1])].set_index('date').par_yield
        early=200*(np.sqrt(1+ann.loc[:'2023-02-10'])-1)
        same=early.index.intersection(x.index)
        np.testing.assert_allclose(early.loc[same],x.loc[same],rtol=0,atol=1e-10)
        y=pd.Series({d:v[tenor] for d,v in tail.items()}).sort_index()
        assert x.index[-1]==y.index[0] and x.iloc[-1]==y.iloc[0]
        return pd.concat([early,x.loc['2023-02-13':],y.iloc[1:]],verify_integrity=True)
    y2,y10=par('2Y'),par('10Y')
    assert y2.index.equals(y10.index) and spot.index.equals(y10.loc[spot.index[0]:].index)
    assert y2.index[-1]==spot.index[-1]==END
    old=pd.read_csv(PRIOR/'aswinv90_data_MACRO_in10y_bond_yield.csv',parse_dates=['Date'],index_col='Date').Close.sort_index()
    check=pd.read_csv(PRIOR/'santoshguntuku_data_manual_India 10-Year Bond Yield Historical Data.csv',parse_dates=['Date'],date_format='%d-%m-%Y',index_col='Date').Price.sort_index()
    overlap=old.index.intersection(check.index)
    assert len(overlap)==4120
    np.testing.assert_allclose(old.loc[overlap],check.loc[overlap])
    def before(x,new):
        return x.loc[(x.index>=pd.Timestamp('2008-01-01'))&(x.index<new.index[0])]
    return {'USDINR':[before(h10('IN'),spot),spot], '3m T-bill':[bills], 'India 10y':[before(old,y10),y10]},y2


def laf():
    """Daily RBI LAF awards. For 2016–18 track each tranche until, excluding, maturity."""
    import openpyxl
    wb=openpyxl.load_workbook(PRIOR/'laf.xlsx',read_only=True,data_only=True)
    rows=[]
    for r in wb.worksheets[0].values:
        if len(r)<24 or not isinstance(r[1],datetime) or r[1].year<2009:
            continue
        for k,z,t in ((2,6,1),(2,11,-1),(13,17,1),(19,23,-1)):
            if r[z] not in (None,'-','–',0) and r[k]:
                rows.append((r[1],r[k],r[z]*t,z==17))
    wb.close()
    x=pd.DataFrame(rows,columns=['start','days','signed','vrr'])
    x['end']=x.start+pd.to_timedelta(x.days,unit='D')
    return x


# Before 2016, screen the weekly RBI operations panel for a possible breach.
# Large totals include gross reverse repos, subsets of SLF and unrelated cash entries.
# These are the checked crossings in crore: repo (including term), less reverse, plus MSF and SLF.
LEGACY={
    26174:(188840,95,9195,8943.99),
    26235:(197520,10,5275,6552.39),
    28412:(180765,6020,6100,40168.81),
    30816:(36471+39004+50006+30004,814,20825,30094.41),
    30909:(36104+20004+10004+40009+50006,11880,28300,44338.71),
    33612:(21371+15000+15500+15501+15502+30006+30009+6350+15002+20003,32007,41638,6897.28),
}
# 28287 includes reserve cash. 29551 and 30857 include SLF subsets.
# 33842–34009, 35772 and 35822 include government cash balances.
REVIEWED={28287,29551,30857,33842,33891,33953,34009,35772,35822}


def weekly(cal,loans):
    w=week_ends(cal)
    daily=pd.read_csv(PRIOR/'t06_liq.csv',parse_dates=['date'],index_col='date').value
    w['deficit_cr']=daily.reindex(w.balance).values
    w['method']='RBI outstanding via D09'
    check=w[w.deficit_cr.isna()]
    pull(check)
    reviewed=set()
    for i,r in check.iterrows():
        t=blob(i,r)
        multiplier=100 if 'billion' in t.lower() else 1
        if r.balance.year<2016:
            z=re.split(r'(?:liquidity\s*adjustment|RBI\s*operations)',t,maxsplit=1,flags=re.I)[-1]
            z=re.sub(r'(?<=\d),(?=\d)','',z)
            values=[float(a)*multiplier for a in re.findall(r'\d+[.]\d{1,2}',z)]
            # Leave out bank reserve balances. Positive gross screen only, not an estimate.
            possible=sum(v for v in values if v<250000)
            if possible>199000:
                reviewed.add(i)
            if i not in LEGACY:
                w.loc[i,'method']='MMO legacy screen only'
                continue
            repo,reverse,msf,slf=LEGACY[i]
            assert reverse in values and msf in values and slf in values
            y=repo-reverse+msf+slf
            method='MMO C+D+E'
        elif i<45998:
            assert multiplier==100
            if i in (40506,41891,42585):
                msf,slf={40506:(5.75,15.67),41891:(0.,19.28),42585:(96.61,17.68)}[i]
            else:
                # Holiday balances can carry more than one MSF auction.
                section,=re.findall(r'^\|D\.?\|(.*?)^\|E\.?\|',t,re.M|re.S)
                draws=re.findall(r'\|([0-9,.]+)\|[0-9.]+\|$',section,re.M)
                assert draws,i
                msf=sum(map(float,draws))
                slf,=re.findall(r'^\|E\.?[^\n]*?\|([0-9,.]+)\|\|',t,re.M)
            net=loans.loc[(loans.start<=r.balance)&(loans.end>r.balance),'signed'].sum()
            y=net+100*(float(msf)+float(slf))
            method='RBI LAF outstanding + MMO D + E'
        else:
            section=re.split('Net liquidity injected',t,flags=re.I)[-1].split('RESERVE POSITION')[0]
            pat=r'[-+]?\d[\d,]+(?:[.]\d{1,2})?' if i<49429 else r'[-+]?\d[\d,]+[.]\d{1,2}'
            v=re.findall(pat,section)
            y=multiplier*float(v[-1].replace(',',''))
            method='MMO net outstanding'
        w.loc[i,['deficit_cr','method']]=[round(y,2),method]
    assert reviewed==set(LEGACY)|REVIEWED, reviewed
    w['over_2_lakh']=w.deficit_cr.gt(LIMIT)
    # Secondary policy-date extraction cross-checks membership, not the exact amount.
    check=pd.read_csv(HERE/'net_liquidity.csv',parse_dates=['date'],index_col='date').value
    paired=w.set_index('balance').join(check,how='inner')
    assert len(paired)==102 and paired.over_2_lakh.eq(paired.value.gt(LIMIT)).all()
    assert w.loc[36577,'deficit_cr']==227691.0
    assert w.event.is_unique and len(w)==886
    return w


def steps(cal,loans):
    """The first later recorded operation/notice. The lag is in calendar days."""
    rows=[]
    early=loans[(loans.start<'2022-04-08') & loans.vrr & (loans.signed>0)]
    for d,data in early.groupby('start'):
        tenors='/'.join(str(int(v)) for v in sorted(data.days.unique()))
        rows.append((d,f'{tenors}d repo','LAF'))
    later=pd.read_csv(PRIOR/'d08t11_auctions.csv',parse_dates=['event'])
    assert later.gross_crore.gt(0).all()
    for r in later.itertuples():
        rows.append((r.event,f'{r.max_tenor}d VRR',r.results))
    # Notice archive publication labels can be a day late. Use the explicit auction date.
    notices=json.loads((PRIOR/'ratecurve-web_public_data_notices.json').read_bytes())['items']
    ns={int(n['url'].split('prid=')[-1]):n['title'] for n in notices if 'prid=' in n['url']}
    assert 'Full Auction Result' in ns[64246] and 'Cut-off' in ns[64245]
    for i,day,term in ((64235,22,'28-day'),(64241,23,'14-day'),(64244,23,'Overnight')):
        assert ns[i].startswith('Result') and term in ns[i] and f'held on December {day}, 2026' in ns[i]
        rows.append((pd.Timestamp(2026,12,day),term+' VRR (result only)',str(i)))
    for i,r in cal.iterrows():
        if re.search('result|cut.off|sale and purchase|purchase and sale|sale of government|cancel',r.title,re.I):
            continue
        for rule,name in [(r'OMO .*purchase|open market.*purchase','OMO purchase notice'),
                          (r'additional LAF','extra LAF notice'),
                          (r'buy.sell.*swap','USDINR buy/sell notice')]:
            if re.search(rule,r.title,re.I):
                rows.append((r.event,name,str(i)))
                break
    assert 'Nil' in blob(29114,cal.loc[29114])
    rows.append((cal.loc[29114,'event'],'special repo (nil bids)','29114'))
    x=pd.DataFrame(rows,columns=['date','step','id']).sort_values(['date','step'])
    return x.groupby('date').agg({'step':' + '.join,'id':' + '.join})


def annotate(sample,ops):
    s=sample.copy()
    later=ops.index.searchsorted(s.event,side='right')
    assert (later<len(ops)).all()
    s['same_day']=ops.step.reindex(s.event).values
    s['same_id']=ops.id.reindex(s.event).values
    s['next_date']=ops.index[later]
    s['step']=ops.step.iloc[later].values
    s['step_id']=ops.id.iloc[later].values
    s['calendar_days']=(s.next_date-s.event).dt.days
    return s


def panels():
    extra()
    cal=calendar()
    a=auctions(cal)
    a['shortfall']=(a.share_notified_filled<.5)&(a.share_bids_rejected>.5)
    a.drop(columns='blob').to_csv(CODE/'t05_issues.csv',index=False,float_format='%.8g')
    dates=a.groupby('event',as_index=False).agg(
        tenders_cr=('bids','sum'),competitive_cr=('award','sum'),shortfall=('shortfall','any'),
        zero_tenor=('award',lambda v:v.min()==0),release_id=('release_id',lambda v:' '.join(map(str,v.unique()))))
    dates['most']=dates.competitive_cr<dates.tenders_cr/2
    dates['shortfall_tenors']=dates.event.map(a[a.shortfall].groupby('event').days.apply(lambda v:'/'.join(map(str,v))))
    loans=laf()
    ops=steps(cal,loans)
    w=weekly(cal,loans).reset_index().rename(columns={'id':'release_id'})
    w=annotate(w.drop(columns=['sha','url','title']),ops)
    dates=annotate(dates,ops)
    for name,df in [('weeks',w),('auctions',dates)]:
        df.to_csv(CODE/f't05_{name}.csv',index=False,float_format='%.10g')
    return w,dates
