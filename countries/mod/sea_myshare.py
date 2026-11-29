"""Monthly exports to China as a share of total Malaysian merchandise exports."""
import calendar
import json
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from fiscal_xlsx import rows
from pub35_aux import request
from sea35 import eom

def catalogue(body):
    match=re.search(rb'<script\b[^>]*\bid="__NEXT_DATA__"[^>]*>(.*?)</script>',body,re.I|re.S)
    if not match:raise ValueError('DOSM publication catalogue is unavailable')
    content=json.loads(match[1])['props']['pageProps']
    return int(content['total_pubs']),[item['publication_id'] for item in content['publications']]

def observations(body):
    table=rows(body,'Appendix ii-iii')
    if 'exports by country' not in table[0].get('A','').lower() or table[1].get('C')!='Value RM million (FOB)':raise ValueError('DOSM table II units or coverage changed')
    headers=table[2]
    dest=next(row for row in table if row.get('B','').strip()=='China')
    all_destinations=next(row for row in table if row.get('B','').strip()=='Total Exports')
    result={}
    for col in ('C','D','E'):
        match=re.fullmatch(r'([A-Za-z]+)\s+(20\d\d)',headers[col].strip())
        if not match:raise ValueError('DOSM export panel date labels changed')
        dt=eom(int(match[2]),list(calendar.month_abbr).index(match[1][:3].title()))
        result[dt]=100*float(dest[col])/float(all_destinations[col])
    return result

def parse(body,row):
    n,first=catalogue(body)
    if not first or n<len(first):raise ValueError('Empty or truncated Malaysian publication catalogue')
    names=list(first)
    for page in range(2,(n+len(first)-1)//len(first)+1):
        count,names_on_page=catalogue(request('GET',row['url']+'&page='+str(page)))
        if count!=n:raise ValueError('Publication index changed while loading')
        names.extend(names_on_page)
    if len(set(names))!=n:raise ValueError('Incomplete DOSM publication pagination')
    editions=sorted({name.split('_')[-1] for name in names if re.fullmatch(r'trade_headline_20\d\d-\d\d',name)})
    if not editions:raise ValueError('No external trade releases in DOSM catalogue')
    def one(month):
        url=row['params']['xlsx_template'].replace('{month}',month)
        if urlsplit(url).hostname!='storage.dosm.gov.my':raise ValueError('Unexpected publisher URL')
        return observations(request('GET',url))
    points={}
    # More recent release tables supersede previous estimates, including revisions to the previous or year-earlier month.
    with ThreadPoolExecutor(max_workers=3) as pool:
        for series in pool.map(one,editions):points.update(series)
    return sorted(points.items())
