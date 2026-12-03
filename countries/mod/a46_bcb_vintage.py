"""BCB nationally published 12-month rates. Keep first-release vintages separate from revised stock histories."""
import calendar
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
from functools import lru_cache
from pathlib import Path
import pub35_aux

MONTHS='jan fev mar abr mai jun jul ago set out nov dez'.split()
def release_url(n):
    y,m=divmod(n,12)
    return f'https://www.bcb.gov.br/content/estatisticas/hist_estatisticasmonetariascredito/{y}{m+1:02d}_Tabelas_de_estatisticas_monetarias_e_de_credito.xlsx'
def period(n):
    y,m=divmod(n,12)
    return date(y,m+1,calendar.monthrange(y,m+1)[1]).isoformat()
def discover(body,row):
    dated=[r['data'].split('/') for r in json.loads(body) if r.get('valor')]
    last=max(int(y)*12+int(m)-1 for _,m,y in dated)
    return release_url(last+1)
@lru_cache(maxsize=2)
def vintage(body):
    z=zipfile.ZipFile(io.BytesIO(body))
    relationships={n.get('Id'):'xl/'+n.get('Target').removeprefix('/xl/') for n in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    shared=[''.join(e.itertext()) for e in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    allvals={};dated=set()
    for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'):
        if sheet.get('name') not in {'Tab 3','Tab 30','Tabela 3','Tabela 30'}:continue
        rid=next(v for k,v in sheet.attrib.items() if k.endswith('}id'))
        values={};columns={};months=[]
        for row in ET.fromstring(z.read(relationships[rid])).findall('.//{*}row'):
            cells={}
            for c in row.findall('{*}c'):
                v=c.findtext('{*}v')
                if v:cells[re.match('[A-Z]+',c.get('r'))[0]]=shared[int(v)] if c.get('t')=='s' else v
            first=cells.get('A','').strip()
            if first=='SGS':
                columns={k:v for k,v in cells.items() if v.isdigit()}
            elif re.fullmatch(r'[a-zç]{3}-\d{4}\*?',first,re.I) and first[:3].lower() in MONTHS:
                months.append(int(first[4:8])*12+MONTHS.index(first[:3].lower()))
            elif first.casefold()=='em 12 meses':
                values={code:float(cells[k]) for k,code in columns.items() if k in cells}
                break
        if not values or not months:raise ValueError('National 12-month growth row missing')
        dated.add(max(months));allvals.update(values)
    if len(dated)!=1:raise ValueError('Inconsistent BCB table periods')
    return next(iter(dated)),allvals
@lru_cache(maxsize=1)
def base_rates(body):
    z=zipfile.ZipFile(io.BytesIO(body));shared=[''.join(e.itertext()) for e in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    rs={el.get('Id'):'xl/'+el.get('Target').removeprefix('/xl/') for el in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    w=ET.fromstring(z.read('xl/workbook.xml'));sheet=next(x for x in w.findall('.//{*}sheet') if x.get('name') in ('Tab 28','Tabela 28'))
    rid=next(v for k,v in sheet.attrib.items() if k.endswith('}id'));result={};verified=False
    for row in ET.fromstring(z.read(rs[rid])).findall('.//{*}row'):
        vals={}
        for cell in row.findall('{*}c'):
            raw=cell.findtext('{*}v')
            if raw:vals[re.match('[A-Z]+',cell.get('r'))[0]]=shared[int(raw)] if cell.get('t')=='s' else raw
        if 'Base monetária' in vals.get('D','') and '12 meses' in vals['D']:verified=True
        day=vals.get('A','').strip().rstrip('*')
        if verified and re.fullmatch(r'[a-z]{3}-[0-9]{4}',day) and vals.get('D') not in ('',None):
            idx=int(day[4:])*12+MONTHS.index(day[:3]);result[period(idx)]=float(vals['D'])
    if not result:raise ValueError('Missing published annual change in the monetary base')
    return result
def parse(body,row):
    p=row['params'];code=p['code']
    if code=='1788':return sorted(base_rates(body).items())
    latest,inc=vintage(body)
    archive=json.loads(Path(__file__).with_name('a46_bcb_vintages.json').read_text())
    pts=dict(archive['series'][code]);prior=archive['last_release_month']
    if latest<prior:raise ValueError('BCB returned a superseded release')
    for n in range(prior+1,latest):
        d,entry=vintage(pub35_aux.request('GET',release_url(n+1)))
        if d!=n:raise ValueError('BCB archive month mismatch')
        pts[period(n)]=entry[code]
    pts[period(latest)]=inc[code]
    return sorted(pts.items())
