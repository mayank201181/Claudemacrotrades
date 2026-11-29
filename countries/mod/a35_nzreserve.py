"""Convert official RBNZ SDDS monthly USD-convertible reserve holdings using the last RBNZ NZD/USD observation of that month."""
import calendar,datetime,io,re,zipfile
from xml.etree import ElementTree
import fiscal_xlsx
def discover(body,row):
 data=fiscal_xlsx.rows(body,'Data')
 titles=data[1];daily=next(k for k,v in titles.items() if v=='United States dollar')
 fx={}
 for r in data:
  t=r.get('A','');v=r.get(daily,'')
  if not t.isdigit() or not v or v=='-':continue
  day=datetime.date(1899,12,30)+datetime.timedelta(days=int(t));label=day.strftime('%Y-%m')
  if not label in fx or day.isoformat()>fx[label][0]:fx[label]=(day.isoformat(),float(v))
 row['_end_of_month_fx']=fx
 return row['params']['reserve_file']
def parse(body,row):
 fx=row['_end_of_month_fx'];out={}
 with zipfile.ZipFile(io.BytesIO(body)) as z:book=ElementTree.fromstring(z.read('xl/workbook.xml'))
 for sheet in book.findall('.//{*}sheet'):
  name=sheet.get('name','')
  if not re.fullmatch('SDDS_\d{4}',name):continue
  rr=fiscal_xlsx.rows(body,name)
  labels=next(r for r in rr if r.get('A')=='Description');res=next(r for r in rr if re.match(r'\(1\) Foreign currency reserves',r.get('A',''),re.I))
  for col,stamp in labels.items():
   if col=='A' or not re.match(r'[a-z]{3}_\d\d$',stamp,re.I) or not res.get(col):continue
   d=datetime.datetime.strptime(stamp,'%b_%y');k=d.strftime('%Y-%m');n=float(res[col])
   if n==0 or k not in fx:continue
   out[datetime.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1]).isoformat()]=n*fx[k][1]/1e6
 return sorted(out.items())
