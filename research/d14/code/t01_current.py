"""Secondary news metadata for the current case only. Does not add to the frozen event sample."""
import json
import re
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from common import get
from t01_calendar import save

BASE='https://raw.githubusercontent.com/Giles-de-Streel/it-news-digest/e870e608da01173bd69b23cd1b14a007e8ce8fc0/data/days/2026-12-'

def walk(obj):
    if isinstance(obj,list):
        for item in obj:
            yield from walk(item)
    if isinstance(obj,dict):
        if 'title' in obj and 'summary' in obj:
            yield obj
        for item in obj.values():
            yield from walk(item)

def by_day(day):
    url=BASE+str(day).zfill(2)+'.json'
    try:
        data=get(url,'01_news'+str(day)+'.json',retries=0,timeout=20)
        entries=list(walk(json.loads(data)))
    except Exception as exc:
        return [day,url,'',str(exc),0],[]
    rows=[]
    for x in entries:
        t=x['title']+' '+str(x['summary'])
        if re.search(r'\bunemployment\b|ReEmployME|\bBEACON\b',t,re.I) and re.search(
                r'government|cyber|attack|hack|offline|portal|outage|recovery|disrupt|BEACON|labor department|ReEmployME',t,re.I):
            rows.append([day,x.get('published'),x.get('id'),x.get('source'),x['title'],url])
    return [day,url,sha256(data).hexdigest(),'ok',len(entries)],rows

def run():
    with ThreadPoolExecutor(3) as ex:
        items=list(ex.map(by_day,range(7,26)))
    save(pd.DataFrame([x for x,_ in items],columns=['dec_day','url','sha256','status','records']),'news_audit')
    save(pd.DataFrame([x for _,rows in items for x in rows],columns=['dec_day','published','id','source','title','archive']),'news')

if __name__=='__main__':run()
