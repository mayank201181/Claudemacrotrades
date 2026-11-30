"""Thailand NSO Labour Force Survey employee average monthly wage, whole kingdom."""
import calendar
import datetime
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlencode,urljoin
from fiscal_xlsx import rows

class QuarterlyFiles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = ''
        self.read_heading = False
        self.link = ''
        self.item = None
        self.results = []
        self.years = {}
        self.year_ref = None
        self.year_text = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            link_attrs = dict(attrs)
            if link_attrs.get('data-subcode'):
                self.year_ref = (link_attrs['data-subcode'], link_attrs.get('data-type_menu','2'))
                self.year_text = []
        if tag == 'h6':
            self.heading = ''
            self.read_heading = True
        elif tag == 'li':
            self.item = []
            self.link = ''
        elif tag == 'a' and self.item is not None:
            self.link = dict(attrs).get('href', '')

    def handle_data(self, text):
        if self.year_ref:
            self.year_text.append(text)
        if self.read_heading:
            self.heading += text
        if self.item is not None:
            self.item.append(text)

    def handle_endtag(self, tag):
        if tag == 'a' and self.year_ref:
            value = ''.join(self.year_text).strip()
            if re.fullmatch(r'20\d{2}', value):
                self.years[int(value)] = self.year_ref
            self.year_ref = None
        if tag == 'h6':
            self.read_heading = False
        if tag == 'li' and self.item is not None:
            heading = re.fullmatch(r'(?:Quarter|ไตรมาสที่)\s*([1-4])', self.heading.strip(), re.I)
            if heading and self.link.lower().endswith('.xlsx'):
                self.results.append((int(heading[1]), self.link))
            self.item = None

def discover(body, row):
    release = QuarterlyFiles()
    release.feed(body.decode('utf-8', 'replace'))
    if not release.results:
        raise ValueError('Thai NSO quarterly XLSX absent')
    candidates = [link for quarter, link in release.results if quarter == max(q for q, _ in release.results)]
    if len(set(candidates)) != 1:
        raise ValueError('Thai NSO quarterly XLSX ambiguous')
    row['_current_files'] = dict(release.results)
    row['_prior_years'] = release.years
    return urljoin(row['url'], candidates[0])

def point(body):
    book = zipfile.ZipFile(io.BytesIO(body))
    sheets = [s.get('name') for s in ET.fromstring(book.read('xl/workbook.xml')).findall('.//{*}sheet')]
    sheets = [n for n in sheets if re.search(r'(?:T|^)18\b|T18\s*_', n, re.I)]
    for sheet in sheets:
        table = rows(body, sheet)
        header = '\n'.join(v for line in table[:8] for v in line.values())
        if 'Employee average monthly wage' not in header or 'Whole kingdom' not in header:
            continue
        stamp = re.search(r'Quarter\s*([1-4])\s*/\s*(20\d\d)',header,re.I)
        if not stamp:
            raise ValueError('Thai NSO wage reference quarter not identified')
        row = next(line for line in table if line.get('A', '').strip() == 'ยอดรวม')
        month = int(stamp[1])*3
        year = int(stamp[2])
        date = datetime.date(year, month, calendar.monthrange(year,month)[1]).isoformat()
        return date,float(row['B'])
    raise ValueError('Thai NSO Table 18 wage definition not found')

def parse(body,row):
    history = dict(row['params']['archive'])
    d,v = point(body)
    # Immutable historical archive plus all releases published after it, including
    # when the statistics office moves the previous year's files off the landing page.
    previous=max(history)
    y,m=int(previous[:4]),int(previous[5:7])
    files={int(d[:4]):row.get('_current_files',{})}
    while True:
        m=m%12+3
        y+=int(m==3)
        target=datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()
        if target>=d:
            break
        from pub35_aux import request
        if y not in files:
            from json import loads
            ref,menu=row['_prior_years'][y]
            base=row['url'].split('/survey_detail/')[0]
            code=row['url'].split('/survey_detail/')[1].split('?')[0]
            index=base+'/getSurveyFile?'+urlencode({'code':code,'subcode':ref,'type_menu':menu})
            page=QuarterlyFiles()
            page.feed(loads(request('GET',index))['html'])
            files[y]=dict(page.results)
        u=files[y].get(m//3)
        if not u:raise ValueError('Missing Thai NSO quarterly earnings release '+target)
        dt,old=point(request('GET',urljoin(row['url'],u)))
        if dt!=target:raise ValueError('Thai NSO historical reference quarter changed')
        history[dt]=old
    history[d] = v
    return sorted(history.items())
