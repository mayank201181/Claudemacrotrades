"""NBS national data release plus its current monthly manufacturing PMI bulletin."""
import calendar
import datetime
import html
import json
import re
from urllib.parse import urljoin
from pub35_aux import request

def _clean(markup):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',markup)).split())
def _date(y,m):
    return datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def parse(body,row):
    p=row['params'];cfg=p['request'].copy();today=datetime.date.today()
    cfg['dts']=[p['start']+'-'+str(today.year)+('04SS' if p['freq']=='Q' else '12MM')]
    data=json.loads(request('POST',p['endpoint'],json_body=cfg))
    if data.get('success') is not True:raise ValueError('NBS did not confirm successful response')
    series={}
    for rec in data['data']:
        stamp=re.fullmatch(r'(\d{4})(\d{2})(MM|SS)',rec['code'])
        if not stamp:continue
        for obs in rec.get('values',[]):
            if obs['_id']!=p['id'] or not obs.get('value') or obs.get('da_name')!='全国':continue
            mo=int(stamp[2])*(3 if stamp[3]=='SS' else 1)
            val=float(obs['value'])
            series[_date(int(stamp[1]),mo)]=round(val-100,8) if p.get('subtract_prior_year_index') else val
    if not series:raise ValueError('Empty national data history')
    if p.get('bulletin'):
        links=[]
        # The release leaves the first page of the list before the next month's is out: then read pages 2 and 3.
        for n in range(3):
            page=(body if not n else request('GET',urljoin(row['url'],'index_%d.html'%n))).decode('utf8')
            for u,inner in re.findall(r'''<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',page,re.S|re.I):
                title=_clean(inner);m=re.search(r'(\d{4})年(\d{1,2})月中国采购经理指数运行情况',title)
                if m:links.append((int(m[1]),int(m[2]),urljoin(row['url'],u)))
            if links:break
        found=False
        for yyyy,mm,u in sorted(set(links),reverse=True)[:1]:
            release=request('GET',u).decode('utf8'); tables=re.findall(r'(?is)<table\b.*?</table>',release)
            table=next(t for t in tables if re.search(r'\bPMI\b',_clean(t)) and '原材料' in _clean(t))
            for tr in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',table):
                cells=[_clean(t) for t in re.findall(r'(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>',tr)]
                if not cells:continue
                d=re.fullmatch(r'(\d{4})\s*年\s*(\d+)\s*月',cells[0])
                if d and len(cells)>1:series[_date(int(d[1]),int(d[2]))]=float(cells[1])
            found=_date(yyyy,mm) in series
        if not found:raise ValueError('Latest NBS PMI release table not verified')
    return sorted(series.items())
