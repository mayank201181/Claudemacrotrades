"""Current UK House Price Index data collection and ONS all-work construction output."""
import calendar,csv,datetime,io,re
from html.parser import HTMLParser
from urllib.parse import urljoin
class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]
    def handle_starttag(self, t, attrs):
        if t=='a' and (s:=dict(attrs).get('href')):self.links.append(s)
def discover(body,row):
    parser=Links();parser.feed(body.decode('utf-8'))
    if row['params']['kind']=='construction':
        return urljoin(row['url'],next(s for s in parser.links if 'file?uri=' in s and 'allworksummary/current/' in s and '.csv' in s))
    pages=[s for s in parser.links if 'uk-house-price-index-data-downloads-' in s and '/statistical-data-sets/' in s]
    if not pages:raise ValueError('Latest UK HPI downloads page not listed')
    def month(s):
        suffix=s.split('uk-house-price-index-data-downloads-')[-1].split('?')[0].strip('/')
        try:return datetime.datetime.strptime(suffix,'%B-%Y')
        except ValueError:return datetime.datetime.min
    return urljoin(row['url'],max(pages,key=month))
def discover_second(body,row):
    parser=Links();parser.feed(body.decode('utf-8'))
    return next(s for s in parser.links if re.search(r'/Indices-\d{4}-\d{2}\.csv',s))
def levels(body,kind):
    out={}
    if kind=='housing':
        for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if x['Region_Name']=='United Kingdom':
                day=datetime.date.fromisoformat(x['Date']);out[day.replace(day=calendar.monthrange(day.year,day.month)[1]).isoformat()]=float(x['Index'])
    else:
        data=list(csv.reader(io.StringIO(body.decode('cp1252'))))
        start=next(i for i,s in enumerate(data[4]) if 'seasonally adjusted index' in s.lower() and 'non-seasonally' not in s.lower())
        if data[5][start+1]!='All Work':raise ValueError('ONS table metadata changed')
        for x in data[6:]:
            try:day=datetime.datetime.strptime(x[start],'%b-%y').date();val=float(x[start+1])
            except ValueError:continue
            out[day.replace(day=calendar.monthrange(day.year,day.month)[1]).isoformat()]=val
    return out
def parse(body,row):
    ys=levels(body,row['params']['kind']);base=[v for d,v in ys.items() if d.startswith('2015-')]
    if len(base)!=12:raise ValueError('Incomplete 2015 index base')
    return sorted((d,v/(sum(base)/len(base))*100) for d,v in ys.items())
