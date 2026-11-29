"""Banco de España financial soundness indicators, quarterly CSV in Spanish."""
import csv,io,re
from calendar import monthrange
from datetime import date
def parse(body,row):
 data=list(csv.reader(io.StringIO(body.decode('cp1252'))));j=data[0].index(row['params']['code'])
 if 'Porcentaje' not in data[4][j] or data[5][j]!='TRIMESTRAL':raise ValueError('Unexpected units or frequency')
 months={'MAR':3,'JUN':6,'SEP':9,'DIC':12};out=[]
 for line in data[6:]:
  m=re.fullmatch(r'(MAR|JUN|SEP|DIC) (\d{4})',line[0].strip())
  if not m:continue
  try:value=float(line[j].replace(',','.'))
  except ValueError:continue
  y,month=int(m[2]),months[m[1]];d=date(y,month,monthrange(y,month)[1]).isoformat()
  if row['params']['inverse']:
   if value==0:continue
   value=10000/value
  out.append((d,value))
 return out if row["params"].get("full_history") else out[-24:]
