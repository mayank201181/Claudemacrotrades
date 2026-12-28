"""National accounts and survey readers for India and Indonesia."""
import calendar
import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin
from xml.etree import ElementTree as ET
from fiscal_xlsx import rows
from national_series import refs, flat

class ReleaseLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = ''
        self.label = []
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href', '')
            self.label = []

    def handle_data(self, data):
        if self.href:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.href:
            self.items.append((self.href, ' '.join(' '.join(self.label).split())))
            self.href = ''
            self.label = []

def release_links(body):
    parser = ReleaseLinks()
    parser.feed(body.decode('utf-8', 'replace'))
    return parser.items

def monthend(y,m):
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()

def change_yoy(levels):
    out={}
    for d,x in levels.items():
        prior=monthend(int(d[:4])-1,int(d[5:7]))
        if levels.get(prior):out[d]=100*(x/levels[prior]-1)
    return out

def india_accounts(body,params,base):
    out={}
    for obj in json.loads(body)['data']:
        if obj['base_year']!=base or obj['indicator']!=params['name'] or obj['frequency']!='Quarterly':
            raise ValueError('Unexpected national accounts selector')
        y=int(obj['year'][:4]);q=int(obj['quarter'][-1]);d=monthend(y+int(q==4),(q%4+1)*3)
        value=obj[params['field']]
        if value not in (None,'','NA'):
            if d in out and float(value)!=out[d]:raise ValueError('Conflicting release values')
            out[d]=float(value)
    return change_yoy(out) if params['field']=='constant_price' else out

def survey_quarter(today):
    """Year and number of the last quarter that ended at least 45 days before today."""
    ref=today-timedelta(days=44)  # a quarter that ended 45 days ago is over on this day
    q=(ref.month-1)//3
    return (ref.year,q) if q else (ref.year-1,4)

def discover(body,row):
    p=row['params'];kind=p['kind']
    if kind=='mospi':
        row['_archived_base']=india_accounts(body,p,p['oldbase'])
        return p['current_url']
    if kind in ('rbi_ob','rbi_ios','rbi_cc'):
        matches=[urljoin(row['url'],u) for u,t in release_links(body) if re.search('PublicationsView.aspx',u,re.I) and re.search(p['title_re'],t,re.I)]
        if not matches:raise ValueError('RBI survey index lacks a current report')
        return matches[0]
    if kind.startswith('bi_survey_'):
        dated=[]
        for href,title in refs(body):
            found=re.search(r'/(SKDU|PMI)-Triwulan-(I{1,3}|IV)-(20\d{2})\.aspx',href,re.I)
            if found:
                y=int(found[3]);q=('I','II','III','IV').index(found[2].upper())+1
                dated.append((y,q,urljoin(row['url'],href)))
        if not dated:
            # The list shows about ten reports, so the quarter's survey drops off it weeks before the next one. Its page
            # keeps the same address. By 45 days after a quarter's end that quarter's survey (mid-month after) is out.
            y,q=survey_quarter(datetime.now(timezone.utc).date())
            name=('I','II','III','IV')[q-1]
            dated.append((y,q,urljoin(row['url'],f'/en/publikasi/laporan/Pages/SKDU-Triwulan-{name}-{y}.aspx')))
        _,_,current=max(dated)
        prefix='PMI' if kind=='bi_survey_pmi' else 'SKDU'
        return re.sub(r'/(?:PMI|SKDU)-Triwulan-', '/'+prefix+'-Triwulan-',current,flags=re.I)
    raise ValueError('Unknown national release')

def discover_second(body,row):
    anchors=[urljoin(row['url'],u) for u,t in refs(body) if re.search(r'\.(?:zip|xlsx)(?:$|\?)',u,re.I) and re.search(row['params']['zip_regex'],u,re.I)]
    if len(set(anchors))!=1:raise ValueError('Missing or ambiguous survey workbook release')
    return anchors[0]

def indonesia_accounts(body,p):
    r=rows(body,'4. GDP - By Exp Constant Prices')
    if 'Constant 2010 Price' not in r[1].get('A',''):raise ValueError('Unexpected GDP price basis')
    line=next(v for v in r if v.get('B')==p['name'])
    years,quarters=r[2],r[4];out={}
    for col,q in quarters.items():
        if col in years and re.fullmatch(r'(?:19|20)\d{2}\**',years[col]):year=int(years[col][:4])
        q=q.rstrip(' *')
        if q in ('I','II','III','IV') and line.get(col):
            out[monthend(year,3*(('I','II','III','IV').index(q)+1))]=float(line[col])
    return change_yoy(out)

def indonesian_survey(body,p):
    z=zipfile.ZipFile(io.BytesIO(body))
    if 'xl/workbook.xml' not in z.namelist():
        files=[f for f in z.namelist() if f.lower().endswith('.xlsx') and not f.startswith('__MACOSX')]
        if len(files)!=1:raise ValueError('Expected one national survey workbook')
        body=z.read(files[0]);z=zipfile.ZipFile(io.BytesIO(body))
    first=ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')[0].get('name')
    table=rows(body,first)
    idx=next(i for i,v in enumerate(table) if sum(bool(re.fullmatch(r'20\d\d',w)) for w in v.values())>=2)
    years,qtrs=table[idx:idx+2]
    selected=[v for v in table if any(w.strip().upper()==p['label'] for w in v.values())]
    if len(selected)!=1:raise ValueError('Ambiguous headline')
    source=selected[0];out={}
    for col,q in qtrs.items():
        if col in years and re.fullmatch(r'(?:19|20)\d{2}\**',years[col]):year=int(years[col][:4])
        if q not in ('I','II','III','IV'):continue
        if source.get(col):out[monthend(year,3*(('I','II','III','IV').index(q)+1))]=float(source[col])
    return out

def parse(body,row):
    p=row['params'];k=p['kind']
    if k=='bi_gdp':out=indonesia_accounts(body,p)
    elif k=='mospi':
        out=dict(p.get('history_2004',{})); out.update(row['_archived_base']); newer=india_accounts(body,p,p['newbase'])
        if not newer:raise ValueError('Empty current base')
        out={d:v for d,v in out.items() if d<min(newer)}
        out.update(newer)
    elif k.startswith('bi_survey_'):
        out=indonesian_survey(body,p)
        if 'archive' in p:
            old=p['archive'].copy();old.update(out);out=old
    elif k in ('rbi_cc','rbi_ios','rbi_ob'):
        import asia36survey
        out=dict(p.get('archive',{}));out.update(asia36survey.extract(body,k,p.get('measure','')))
    else:raise ValueError(k)
    if not out:raise ValueError('No national observations')
    return sorted(out.items())
