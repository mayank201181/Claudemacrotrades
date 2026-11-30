"""Bank of Thailand EC_XT_032_S2, total original short-term external debt."""
import calendar
from datetime import date
from html.parser import HTMLParser
import re

class ReportRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.row=[]
        self.cell=None

    def handle_starttag(self,tag,attrs):
        if tag=='tr':
            self.row=[]
        if tag in ('td','th'):
            self.cell=[]

    def handle_data(self,data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell=None
        if tag=='tr' and self.row:
            self.rows.append(self.row)
            self.row=[]

def extract(body):
    reader=ReportRows()
    reader.feed(body.decode('utf-8','replace'))
    rows=reader.rows
    header=next(r for r in rows if len(r)>5 and sum(bool(re.match(r'Q[1-4]/20\d\d',v)) for v in r)>=3)
    line=next(r for r in rows if len(r)>2 and r[:2]==['77','Short-term'])
    points={}
    for label,value in zip(header,line):
        period=re.fullmatch(r'Q([1-4])/(20\d\d)(?:\s+[pr])?',label,re.I)
        if period and re.fullmatch(r'[\d,]+\.\d+',value):
            year=int(period[2])
            month=int(period[1])*3
            points[date(year,month,calendar.monthrange(year,month)[1]).isoformat()]=float(value.replace(',',''))
    if not points:raise ValueError('Bank of Thailand external-debt table changed')
    return points

def parse(body,row):
    previous=dict(row['params']['archive'])
    previous.update(extract(body))
    return sorted(previous.items())
