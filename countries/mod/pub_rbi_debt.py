"""RBI national summary page and its latest quarterly External Debt release, Tables 1 and 5."""
import calendar,re
from html.parser import HTMLParser
from datetime import date
from urllib.parse import urljoin
from rbi_live import classic
class Table(HTMLParser):
 def __init__(self):super().__init__();self.rows=[];self.row=[];self.cell=None;self.link=None;self.links=[]
 def handle_starttag(self,t,a):
  if t=='tr':self.row=[]
  if t in ('th','td'):self.cell=[]
  if t=='a':self.link=[dict(a).get('href',''),[]]
 def handle_endtag(self,t):
  if t in ('th','td') and isinstance(self.cell,list):self.row.append(' '.join(' '.join(self.cell).split()));self.cell=None
  if t=='tr' and self.row:self.rows.append(self.row);self.row=[]
  if t=='a' and self.link:self.links.append((self.link[0],' '.join(' '.join(self.link[1]).split())));self.link=None
 def handle_data(self,s):
  if self.cell is not None:self.cell.append(s)
  if self.link:self.link[1].append(s)
def read(b):
 p=Table();p.feed(b.decode('utf-8',errors='replace'));return p
def summary(b):
 """The debt block of RBI's summary page: {row label: (quarter end, latest, previous)}, in US dollars."""
 out={};on=False
 for r in read(b).rows:
  if r and r[0]=='External Debt':on=True;continue
  if not on or len(r)!=6:continue
  m=re.fullmatch(r'([A-Z][a-z]{2})-(\d{2})',r[2])
  if not m:
   if out and r[0]:break
   continue
  if r[1]!='US $ million':raise ValueError('RBI debt summary unit changed')
  out[re.sub(r'^\d+\.\s*','',r[0])]=(end(m[1],2000+int(m[2])),number(r[3])*1e6,number(r[4])*1e6)
 return out
def discover(b,row):
 picked=[urljoin(row['url'],a) for a,n in read(b).links if n.strip().lower()=='external debt' and re.search(r'PressReleaseDisplay\.aspx\?prid=',a,re.I)]
 # India's finance ministry, not the RBI, releases the September and December quarters; RBI's summary page carries them.
 if not picked and summary(b):return row['url']
 if len(set(picked))!=1:raise ValueError('Could not uniquely identify the RBI debt release')
 return classic(picked[0])
def end(m,y):
 mon=next(i for i in range(1,13) if calendar.month_name[i].lower().startswith(m.lower()[:3]));return date(y,mon,calendar.monthrange(y,mon)[1]).isoformat()
def number(x):return float(x.rstrip('#* ').replace(',',''))
def parse(b,row):
 rr=read(b).rows;kind=row['params']['kind']
 if not any('Table 1:' in x for r in rr for x in r):
  d,latest,before=summary(b)['Grand Total (8+9)' if kind=='gross' else 'Short Term Debt']
  # "Previous data" is the same quarter a year earlier; the splice checks it against the World Bank's figure.
  return [(end(calendar.month_name[int(d[5:7])],int(d[:4])-1),before),(d,latest)]
 t1=next(i for i,r in enumerate(rr) if any('Table 1:' in x for x in r))
 t5=next(i for i,r in enumerate(rr) if any('Key External Debt Indicators' in x for x in r))
 if not any('US$ billion' in str(r) for r in rr[t1:t1+4]):raise ValueError('Missing US-dollar unit')
 out={}
 for r in rr[t5:]:
  if len(r)!=8:continue
  y=re.fullmatch(r'(\d{4})(?:\s+(?:PR|P|R))?',r[0])
  if not y:continue
  try:stock=number(r[1]);v=stock if kind=='gross' else stock*number(r[-1])/100
  except ValueError:continue
  out[end('Mar',int(y[1]))]=v*1e9
 dates=[]
 for r in rr[t1:t1+10]:
  z=[re.fullmatch(r'([A-Za-z]+)\s+(\d{4})(?:\s+(?:PR|P|R))?',c) for c in r]
  ds=[end(m[1],int(m[2])) for m in z if m]
  if len(ds)>=2:dates=ds;break
 if not dates:raise ValueError('Latest quarter header missing')
 label='Total Debt (I to V)' if kind=='gross' else 'B. Short-term Debt (original maturity)'
 vals=next(r for r in rr[t1:t5] if r and r[0].startswith(label))
 for d,v in zip(dates,vals[1:]):out[d]=number(v)*1e9
 return sorted(out.items()) if row["params"].get("full_history") else sorted(out.items())[-24:]
