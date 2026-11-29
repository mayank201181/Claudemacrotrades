import calendar
import datetime as dt
import html
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urljoin
from fiscal_xlsx import rows
from asialiq import eom


def anchors(body):
    s=body.decode('utf-8-sig')
    for url,text in re.findall(r'<a\b[^>]*?href\s*=\s*["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',s,re.S|re.I):
        yield html.unescape(url),' '.join(html.unescape(re.sub('<[^>]+>',' ',text)).split())


def discover(body,row):
    if row['params']['feed']=='cn':
        return urljoin(row['url'],next(u for u,v in anchors(body) if re.fullmatch(r'20\d\d年.*?金融统计数据报告',v)))
    return urljoin(row['url'],next(u for u,v in anchors(body) if re.fullmatch(r'Financial Conditions \([A-Za-z]+ 20\d\d\)',v,re.I)))


def discover_second(body,row):
    return urljoin(row['url'],next(u for u,v in anchors(body) if v.lower()=='xlsx'))


def parse(body,row):
    p=row['params']
    if p['feed']=='cn':
        s=html.unescape(re.sub('<[^>]+>',' ',body.decode('utf-8-sig'))).replace('（','(').replace('）',')')
        title=re.search(r'(20\d\d)年[^<>]{0,12}?金融统计数据报告',s)
        m=re.search(r'(\d{1,2})月末[，, ]*广义货币',s)
        if not title or not m:raise ValueError('Missing current period PBC money paragraph')
        d=eom(int(title[1]),int(m[1]))
        matched=re.search(p['needle']+r'[^，。；]{0,24}，同比(增长|下降|减少|增加)([\d.]+)%',s)
        if not matched:raise ValueError('PBC does not report signed YoY for '+p['needle'])
        n=float(matched[2])*(-1 if matched[1] in ('下降','减少') else 1)
    else:
        data=rows(body,'Table1')
        label=next(k['A'] for k in data[:5] if re.fullmatch(r'[A-Za-z]+\s+20\d\d',k.get('A','')))
        month=dt.datetime.strptime(label,'%B %Y')
        d=eom(month.year,month.month)
        section=next(i for i,r in enumerate(data) if r.get('A','').startswith(p['section']))
        n=float(next(r['G'] for r in data[section+1:] if r.get('A','').startswith(p['label'])))
    result = {d.isoformat(): n}
    if p['feed'] == 'tw' and row['indicator'] in ('m1_yoy','m2_yoy'):
        archive = Path(__file__).with_name('asialiq_tw_history.json.gz')
        if archive.is_file():
            source = json.loads(gzip.decompress(archive.read_bytes()))
            result = {**dict(source['values'][row['indicator']]), **result}
    return sorted(result.items())
