"""Combine Japan Customs' original trade totals with the BoJ monthly-average 17:00 yen per dollar."""
import calendar,csv,html,io,re
from datetime import date
fx_by_release={}
def discover(body,row):
 text=body.decode();monthly={}
 if "FXERM07" not in text:raise ValueError('BoJ USD/JPY average metadata missing')
 for record in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.I|re.S):
  cells=[html.unescape(re.sub('<[^>]+>',' ',s)).strip() for s in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',record,re.I|re.S)]
  if len(cells)>2 and re.fullmatch(r'\d{4}/\d{2}',cells[0]):
   try:monthly[cells[0]]=float(cells[2])
   except ValueError:continue
 if not monthly:raise ValueError('BoJ time series contains no monthly average rates')
 flux=row['params']['trade_csv'];fx_by_release[flux]=monthly;return flux
def parse(body,row):
 p=row['params'];rates=fx_by_release[p['trade_csv']];records=list(csv.reader(io.StringIO(body.decode('cp932'))))
 if not any('thousand yen' in ' '.join(v).lower() for v in records[:4]):raise ValueError('Expected thousands of yen')
 out={}
 for r in records:
  if len(r)<3 or r[0] not in rates:continue
  d,x,m=r[:3]
  try:x,m=float(x),float(m)
  except ValueError:continue
  if min(x,m)<=0:continue
  y,month=map(int,d.split('/'));period=date(y,month,calendar.monthrange(y,month)[1]).isoformat();out[period]=(x if p['series']=='exports' else x-m)/1e6/rates[d]
 return sorted(out.items())
