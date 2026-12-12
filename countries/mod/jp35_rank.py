"""Current and historical Japanese customs partner ranks from every geographic release file.

Codes from https://www.customs.go.jp/toukei/sankou/code/country_e.htm (12 Dec 2026).
The file maps individual ISO economies only. Unmapped top-five codes fail closed.
"""
import calendar,csv,io,json
from datetime import date
from pathlib import Path
from urllib.parse import urljoin
from functools import lru_cache
import pub35_aux
import jpcustoms35
from html.parser import HTMLParser

class SourceLinks(HTMLParser):
    def __init__(self):
        super().__init__();self.all=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a' and (h:=dict(attrs).get('href')):self.all.append(h)

def all_series(page,row):
    p=row['params'];links=SourceLinks();links.feed(page.decode('utf-8','replace'))
    import re
    regions=sorted({urljoin(row['url'],h) for h in links.all if re.search(r'd42ma\d+\.csv$',h)})
    if len(regions)<p['minimum_regions']:raise ValueError('Missing a Japan Customs geographic table')
    worldurl=next(urljoin(row['url'],h) for h in links.all if h.endswith('/d41ma.csv') or h.endswith('d41ma.csv'))
    def table(u):return list(csv.reader(io.StringIO(pub35_aux.request('GET',u).decode('cp932'))))
    world={r[0]:r[1:] for r in table(worldurl)[4:]}
    rates={};gb=pub35_aux.request('GET',p['fx_url'])
    jpcustoms35.discover(gb,dict(params={'trade_csv':worldurl}));rates=jpcustoms35.fx_by_release[worldurl]
    countrymap=json.loads((Path(__file__).parent/'jp35_country_codes.json').read_text())
    names=json.loads((Path(__file__).parent/'imts_economies.json').read_text())
    result={};flow='Exp-' if p['flow']=='exports' else 'Imp-';col=0 if flow=='Exp-' else 1
    for u in regions:
        rs=table(u);which=[(j,code[len(flow):]) for j,code in enumerate(rs[2]) if code.startswith(flow) and code[len(flow):].isdigit()]
        for r in rs[4:]:
            if r[0] not in rates or r[0] not in world or not world[r[0]][col].strip():continue
            bucket=result.setdefault(r[0],{})
            for j,code in which:
                if j<len(r) and r[j].strip():
                    value=float(r[j]);bucket[code]=value
    out={}
    for ym,values in result.items():
        total=float(world[ym][col])
        if total<=0:continue
        top=sorted(values.items(),key=lambda z:(-z[1],z[0]))[:5]
        if len(top)!=5:continue
        missing=[k for k,v in top if k not in countrymap]
        if missing:raise ValueError('Map Japan Customs partner codes to ISO: '+','.join(missing))
        data=[dict(iso=countrymap[k],partner=names.get(countrymap[k],countrymap[k]),usd=v*1000/rates[ym],share_pct=round(100*v/total,4)) for k,v in top]
        y,m=map(int,ym.split('/'));d=date(y,m,calendar.monthrange(y,m)[1]).isoformat();out[d]=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    return sorted(out.items())
def parse(body,row):
    return all_series(body,row)
