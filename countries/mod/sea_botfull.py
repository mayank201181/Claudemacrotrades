"""Read the full dated history behind the central bank's public statistics form."""
import calendar
import re
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from sea35 import bsp_table,eom,growth

class ReportForm(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active=False
        self.action=None
        self.fields={}
        self.select=None
        self.options={}

    def handle_starttag(self,tag,attrs):
        attr=dict(attrs)
        if tag=='form' and attr.get('id')=='form1':
            self.active=True
            self.action=attr.get('action','')
        if not self.active:return
        name=attr.get('name','')
        if tag=='input' and name:
            if attr.get('type')=='hidden' or name=='btnSubmit':self.fields[name]=attr.get('value','')
        elif tag=='select' and name:
            self.select=name
            self.options[name]=[]
        elif tag=='option' and self.select and attr.get('value'):
            self.options[self.select].append((attr['value'],'selected' in attr))

    def handle_endtag(self,tag):
        if tag=='select':self.select=None
        if tag=='form':self.active=False

    def submission(self,url):
        if self.action is None or '__VIEWSTATE' not in self.fields or 'btnSubmit' not in self.fields:raise ValueError('The Bank of Thailand report form changed')
        dest=urljoin(url,self.action)
        if urlsplit(dest).netloc!=urlsplit(url).netloc:raise ValueError('Unexpected Thailand report form destination')
        for name,options in self.options.items():
            if name.startswith('drpFrom'):
                self.fields[name]=options[0][0]
            else:
                self.fields[name]=next((v for v,selected in options if selected),options[0][0])
        return dest,self.fields

def submission(body,url):
    form=ReportForm()
    form.feed(body.decode('utf-8','replace'))
    return form.submission(url)

def observations(body,kind):
    table=bsp_table(body)
    if kind=='portfolio':
        head=next(r for r in table if sum(bool(re.match(r'Q[1-4]/20\d\d',v)) for v in r)>6)
        line=next(r for r in table if len(r)>2 and r[1]=='2. Portfolio investment')
        series={}
        for period,value in zip(head,line):
            match=re.match(r'Q([1-4])/(20\d\d)',period)
            if match and re.fullmatch(r'-?[\d,]+(?:\.\d+)?',value):series[eom(int(match[2]),int(match[1])*3)]=float(value.replace(',',''))/1000
        return sorted(series.items())
    if kind=='broad_money':
        head=next(r for r in table if sum(bool(re.match(r'[A-Za-z]{3}[ /](?:19|20)\d\d',v)) for v in r)>12)
        line=next(r for r in table if len(r)>2 and r[1]=='Broad Money (1+2)')
        levels={}
        for period,value in zip(head,line):
            match=re.match(r'([A-Za-z]{3})[ /]((?:19|20)\d\d)',period)
            if match and re.fullmatch(r'[\d,]+(?:\.\d+)?',value):levels[eom(int(match[2]),list(calendar.month_abbr).index(match[1].title()))]=float(value.replace(',',''))
        return sorted(growth(levels,12).items())
    raise ValueError('Unknown Bank of Thailand series')

def parse(body,row):
    from pub35_aux import request
    url,fields=submission(body,row['url'])
    report=request('POST',url,data=fields,form=lambda page:submission(page,row['url']))
    return observations(report,row['params']['kind'])
