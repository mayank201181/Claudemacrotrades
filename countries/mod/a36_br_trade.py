"""Read the current SECEX customs balance, or exports (params flow), and its separately identified history on the
BCB reconciliation table."""
import calendar
import re
from datetime import date
from html.parser import HTMLParser
from fiscal_xlsx import rows
from pub35_aux import request
MONTHS='janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()
SHORT='jan fev mar abr mai jun jul ago set out nov dez'.split()
class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
    def handle_data(self,data):self.parts.extend(data.split())
def period(year,month):return date(year,month,calendar.monthrange(year,month)[1]).isoformat()
def decode(s):return float(s.replace(' ','').replace('.','').replace(',','.'))
def headline(body,flow='balance'):
    h=Visible();h.feed(body.decode('utf-8'));text=' '.join(h.parts)
    m=re.search(r'Comércio Exterior Brasileiro\s*[-–]\s*([a-zç]+)\s*/\s*(\d{4})\s+US\$ bilhões \(FOB\)(.{1,240}?)Saldo Comercial',text,re.I)
    if not m:raise ValueError('SECEX monthly national headline or its unit changed')
    if flow=='exports':
        sent=re.match(r'\s*([\d.,]+)\s*Exportações\s',m[3],re.I)
        if not sent:raise ValueError('SECEX exports missing')
        return period(int(m[2]),1+MONTHS.index(m[1].lower())),decode(sent[1])
    signed=re.search(r'Corrente de Comércio\s*([+−–-]?\s*[\d.,]+)\s*$',m[3],re.I)
    if not signed:raise ValueError('SECEX balance missing')
    s=signed[1].replace('−','-').replace('–','-')
    return period(int(m[2]),1+MONTHS.index(m[1].lower())),decode(s)
def history(body,flow='balance'):
    sheet=rows(body,'Conciliação Balança Comercial')
    if not any('estatística de comércio exterior de mercadorias publicada pela secretaria de comércio exterior' in r.get('A','').lower() for r in sheet):raise ValueError('Missing SECEX source note')
    flows=[next(r for r in sheet if r.get('A','').lower().startswith(prefix+' de mercadorias - estatísticas de comércio exterior')) for prefix in ('exportações','importações')]
    years=next(r for r in sheet if '1995' in r.values() and '1996' in r.values())
    months=next(r for r in sheet if 'Jan' in r.values() and 'Dez' in r.values())
    year=None;out={}
    for col,month in months.items():
        if col in years:year=int(years[col])
        if not year or month.lower() not in SHORT:continue
        if col not in flows[0] or col not in flows[1]:continue
        out[period(year,SHORT.index(month.lower())+1)]=(float(flows[0][col])-(0 if flow=='exports' else float(flows[1][col])))/1000
    if not out:raise ValueError('No SECEX monthly observations')
    return out
def parse(body,row):
    flow=row['params'].get('flow','balance')
    if flow not in ('balance','exports'):raise ValueError('Unknown SECEX flow '+flow)
    current,rounded=headline(body,flow)
    past=history(request('GET',row['params']['history_url']),flow)
    if max(past)>current:raise ValueError('The national headline page is older than the dated reconciliation table')
    if current in past:
        if abs(rounded-past[current])>0.05+1e-9:raise ValueError('SECEX current release and precise historical row differ beyond printed precision')
    else:past[current]=rounded
    return sorted(past.items())
