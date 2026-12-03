"""Current-price national GDP in original units. Cabinet Office Japan rolls its findings page by vintage."""
import calendar,csv,io,re
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from pub35_aux import request

class Links(HTMLParser):
    def __init__(self,body):
        super().__init__()
        self.urls=[]
        self.feed(body.decode('utf8'))
    def handle_starttag(self,tag,attrs):
        if tag=='a' and 'href' in dict(attrs):self.urls.append(dict(attrs)['href'])
def match(body,base,pattern):
    choices=[urljoin(base,u) for u in Links(body).urls if re.search(pattern,u)]
    if not choices or any(urlsplit(x).hostname!='www.esri.cao.go.jp' for x in choices):
        raise ValueError('Cabinet Office national accounts link missing or unexpected host')
    return choices[0]
def discover(body,row):
    base=row['url']
    if row['params']['economy']=='TW':
        u=next(u for u in Links(body).urls if '/relfile/' in u and 'na8102a6q.xml' in u)
        if urlsplit(u).hostname!='ws.dgbas.gov.tw':raise ValueError('DGBAS dataset host changed')
        return u
    years=sorted(set(re.findall(rb'/en/sna/data/sokuhou/files/(\d{4}/toukei_\d{4}\.html)',body)),reverse=True)
    for y in years[:2]:
        year_url=urljoin(base,y.decode())
        body=request('GET',year_url)
        try:return match(body,year_url,r'/qe\d+(?:_\d+)?/gdemenuea\.html$')
        except ValueError:continue
    raise ValueError('No published Cabinet Office GDP vintage')
def discover_second(body,row):
    return match(body,row['url'],r'/gaku-mk\d+\.csv$')
def parse(body,row):
    if row['params']['economy']=='TW':
        for e in ET.fromstring(body).findall('Obs'):
            if e.findtext('Item')!='當期價格(新臺幣百萬元)、8.GDP' or e.findtext('TYPE')!='原始值':continue
            y,q=e.findtext('TIME_PERIOD').split('Q')
            month=int(q)*3
            yield date(int(y),month,calendar.monthrange(int(y),month)[1]).isoformat(),float(e.findtext('Item_VALUE'))
    else:
        text=body.decode('cp932')
        if 'GDP(Expenditure Approach)' not in text or 'Billion Yen' not in text or 'Nominal, Seasonally Adjusted Series' not in text:raise ValueError('Cabinet Office quarterly nominal GDP table changed')
        year=None
        for rec in csv.reader(io.StringIO(text)):
            if len(rec)<2:continue
            m=re.fullmatch(r'(?:(\d{4})/\s*)?\s*\d+-\s*(\d+)\.',rec[0])
            if not m:continue
            year=int(m[1]) if m[1] else year
            month=int(m[2])
            if not year or month not in (3,6,9,12):raise ValueError('Invalid GDP reference quarter')
            yield date(year,month,calendar.monthrange(year,month)[1]).isoformat(),float(rec[1].replace(',',''))
