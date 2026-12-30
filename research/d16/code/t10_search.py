"""Inventory public wire and CCTV files and look for named state buyers and mandates."""
from collections import Counter
from zipfile import ZipFile
import html
import json
import re
import pandas as pd

from t10_inputs import C,OUT

BUYER=r'汇金|诚通|中国国新|国新投资|国资委|中央企业|央企|证金公司|中国证券金融|国新控股'
ACTION=r'增持|买入|购入|稳市|入市|购买股票|买进|股票回购|回购增持|增资|配置A股|增配'
def inventory():
    hits=[]; coverage=[]
    for key in ['news','cctv']:
        with ZipFile(C/(key+'.zip')) as z:
            for name in sorted(z.namelist()):
                m=re.search(r'/(history|archive|assets/\d{4})/(\d{4}-?\d\d-?\d\d)\.json$',name)
                if not m or m[2]<'2015':
                    continue
                day=str(pd.Timestamp(m[2]).date())
                d=json.loads(z.read(name))
                pool=d.get('items',[]) if key=='news' else d.get('videoList',[])
                coverage.append((key,day,len(pool)))
                for i,q in enumerate(pool):
                    if key=='news':
                        text=q.get('t') or q.get('title','')
                        source=q.get('o') or q.get('source')
                        stamp=q.get('time') or q.get('p') or ''
                        url=q.get('u') or q.get('url')
                    else:
                        text=html.unescape(re.sub('<[^>]+>','',(q.get('video_detail') or {}).get('content') or q.get('brief') or ''))
                        source='CCTV'
                        stamp=q.get('pub_date')
                        url=q.get('video_url','')
                    if re.search(BUYER,text) and re.search(ACTION,text):
                        hits.append([day,key,name.split('/',1)[1],i,source,stamp,url,text])
    scan=pd.DataFrame(hits,columns=['day','source','member','item','agency','time','url','headline'])
    scan.to_csv(C/'find.csv',index=False)
    rows=[]
    f=pd.DataFrame(coverage,columns=['key','day','n'])
    for key,x in f.groupby('key'):
        dt=pd.to_datetime(x.day)
        for year in range(2015,2027):
            if year<dt.dt.year.min():
                continue
            z=x[dt.dt.year==year]
            expected=pd.date_range(f'{year}-01-01',min(pd.Timestamp(f'{year}-12-31'),pd.Timestamp('2026-12-29')))
            absent=expected.difference(pd.to_datetime(z.day))
            rows.append(dict(source=key,year=year,files=len(z),records=z.n.sum(),
                             candidates=((scan.source==key)&scan.day.str.startswith(str(year))).sum(),
                             missing_files=' '.join(absent.strftime('%m-%d'))))
    pd.DataFrame(rows).to_csv(OUT/'t10_coverage.csv',index=False)
    print(pd.DataFrame(rows).iloc[:,:5])
if __name__=='__main__':
    inventory()
