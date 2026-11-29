"""RBA original US-dollar reserve components as published in the release's HTML table."""
import calendar,datetime,html,re
def clean(text):return ' '.join(html.unescape(re.sub('<[^>]+>',' ',text)).split())
def parse(body,row):
 for table in re.findall('<table.*?</table>',body.decode(),re.I|re.S):
  cap=clean(table)
  if 'Official Reserve Assets (US$ million)' not in cap[:90]:continue
  latest={};col=None;year=None
  for tr in re.findall('<tr[^>]*>(.*?)</tr>',table,re.I|re.S):
   cells=[clean(v) for v in re.findall('<t[hd][^>]*>(.*?)</t[hd]>',tr,re.I|re.S)]
   if 'Foreign exchange' in cells:col=cells.index('Foreign exchange')
   if len(cells)==1 and cells[0].isdigit():year=int(cells[0])
   if cells and cells[0] in calendar.month_abbr[1:] and year and col is not None:
    month=list(calendar.month_abbr).index(cells[0]);t=datetime.date(year,month,calendar.monthrange(year,month)[1]);latest[t.isoformat()]=float(cells[col].replace(',',''))/1000
  return sorted(latest.items())
 raise ValueError('RBA USD reserve table unavailable')
