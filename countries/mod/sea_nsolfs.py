"""Thailand National Statistical Office quarterly survey series. Read the official national export."""
import csv
import io
import re
from sea35 import eom

def parse(body,row):
    fields=row['params']['fields']
    points={}
    for record in csv.DictReader(io.StringIO(body.decode('utf-8').lstrip('\ufeff'))):
        r={key.lower():value.strip() for key,value in record.items()}
        if not all(r[k] in allowed for k,allowed in fields.items()):continue
        if r['unit']!=row['params']['unit'] or r['source']!='สำนักงานสถิติแห่งชาติ':raise ValueError('Thai LFS unit or primary source changed')
        q=re.fullmatch(r'ไตรมาส\s*([1-4])',r['quarter'])
        if not q:raise ValueError('Unexpected Thai quarter label')
        date=eom(int(r['year'])-543,int(q[1])*3)
        v=float(r['value'])
        if date in points and points[date]!=v:raise ValueError('Conflicting NSO survey rows')
        points[date]=v
    if not points:raise ValueError('No national Thai survey observations')
    return sorted(points.items())
