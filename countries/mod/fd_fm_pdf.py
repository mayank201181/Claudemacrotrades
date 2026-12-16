"""Read IMF Fiscal Monitor Structural Fiscal Indicators tables from dated publisher PDFs."""
import re,zlib,csv,io,calendar,datetime
from functools import lru_cache
def discover(body,row):
 dates={r['PUBLICATION_DATE'][:10] for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))) if r.get('PUBLICATION_DATE')}
 if not dates:raise ValueError('No IMF WEO issue date in catalogue')
 vintage=datetime.date.fromisoformat(max(dates));year,month=vintage.year,vintage.month
 # The October 2026 statistical appendix includes A23 and A24. Keep the
 # separately managed India selector on its existing edition.
 if (year,month)==(2026,10) and row.get('country')=='India':month=4
 if month not in (4,10):raise ValueError('Outside the verified IMF regular-issue calendar')
 row['params']['_year']=year;row['params']['_month']=month
 return 'https://www.imf.org/-/media/files/publications/fiscal-monitor/'+str(year)+'/'+calendar.month_name[month].lower()+'/english/msa.pdf'
@lru_cache(maxsize=2)
def tables(body):
 if not body.startswith(b'%PDF'):raise ValueError('The IMF statistical appendix response is not a PDF')
 out={}
 for m in re.finditer(rb'(\d+) (\d+) obj\b(.*?)endobj',body,re.S):
  obj=m[3]
  if b'stream' not in obj or b'/FlateDecode' not in obj:continue
  raw=obj.split(b'stream',1)[1].lstrip(b'\r\n').rsplit(b'endstream',1)[0].rstrip(b'\r\n')
  try:stream=zlib.decompress(raw)
  except zlib.error:continue
  pat=rb'(?m)^\s*(\[(?:[^\n]*?)\]|\((?:\\.|[^())])*\))\s*T[Jj]\s*$'
  tokens=[''.join(x.decode('cp1252',errors='replace') for x in re.findall(rb'\(((?:\\.|[^()])*)\)',v)).strip() for v in re.findall(pat,stream)]
  if not any('Structural Fiscal Indicators' in v and ('Advanced Economies' in v or 'Emerging Market' in v) for v in tokens[:10]):continue
  hdr=' '.join(tokens[:73])
  if 'Financing Need,' not in hdr or 'Maturity,' not in hdr or 'Nonresident' not in hdr:raise ValueError('Fiscal Monitor column headings changed')
  for idx,cell in enumerate(tokens):
   vals=[]
   for v in tokens[idx+1:idx+15]:
    if not vals and re.fullmatch(r'\d+',v):continue # superscript footnote on the country
    v=v.replace(r'\226','-')
    if not re.fullmatch(r'-?\d+\.\d+|\.\s*\.\s*\.',v):break
    vals.append(None if v.startswith('.') else float(v))
   if len(vals)==12:out[cell]=vals
 return out
def parse(body,row):
 p=row['params'];vals=tables(body).get(p['country_label'])
 if not vals or vals[p['col']] is None:return []
 year,month=p['_year'],p['_month']
 issue='2026-04-15' if (year,month)==(2026,4) else datetime.date(year,month,calendar.monthrange(year,month)[1]).isoformat()
 return [(issue,vals[p['col']])]
