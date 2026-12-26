"""ALFRED queries. Signed-off day-end vintages, no API key. See data/alfred.csv."""
from pathlib import Path
from urllib.parse import urlencode, parse_qs, urlsplit
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'.cache'
BASE = 'https://alfred.stlouisfed.org/graph/alfredgraph.csv?'
SERIES = ['UNEMPLOY','CLF16OV','CES0500000003','AWHAETP','CIVPART','USGOVT','PAYEMS']


def queries():
    f = pd.read_csv(CACHE/'ff.csv', names=['t','ccy','impact','e','a','c','prev'])
    f = f[f.ccy.eq('USD')]
    jobs = f.loc[f.e.eq('Non-Farm Employment Change'),'t'].str[:10].tolist()
    claims = f.loc[f.e.eq('Unemployment Claims'),'t'].str[:10].tolist()
    out = {}
    def add(name, records):
        url = BASE + urlencode(dict(zip(['id','vintage_date','cosd','coed'],
                                          [','.join(x) for x in zip(*records)])), safe=',')
        out[name] = url
    for i in range(0,len(jobs),12):
        for code in SERIES:
            cols = []
            for day in jobs[i:i+12]:
                month = pd.Period(day[:7],'M') - (2 if day=='2025-11-20' else 1)
                cols.append([code,day,str(month-2)+'-01',str(month)+'-01'])
            add(code+'_'+str(i//12+2007),cols)
    # Weekly insured unemployment is normally a week behind initial claims.
    cc = []
    for d in claims + ['2026-12-10','2026-12-17','2026-12-23']:
        if d=='2025-11-18':
            continue
        when = pd.Timestamp(d)
        end = (when-pd.Timedelta(days=7+(when.weekday()-5)%7)).date()
        if 12<=end.day<=18:
            cc.append(['CCSA',d,str(end-pd.Timedelta(days=7)),str(end)])
    for j in range(0,len(cc),12):
        add('CCSA_'+str(j//12),cc[j:j+12])
    return out


def read_table(url, body):
    q = parse_qs(urlsplit(url).query)
    keys = [q[k][0].split(',') for k in ('id','vintage_date','cosd','coed')]
    assert len({len(k) for k in keys}) == 1
    if '| observation_date' in body:
        lines = [[v.strip() for v in l[1:-1].split('|')] for l in body.splitlines()
                 if l.startswith('| ') and not l.startswith('| ---')]
    else:
        lines = list(csv.reader(io.StringIO(body)))
    names = ['observation_date'] + [a+'_'+b.replace('-','') for a,b in zip(*keys[:2])]
    if not lines or lines[0] != names or len(lines)<2 or '[Showing' in body:
        raise ValueError('Header or truncation')
    result = []
    for line in lines[1:]:
        assert len(line)==len(names) and len(line[0])==10
        for j,(code,vintage,start,end) in enumerate(zip(*keys)):
            value = line[j+1]
            if start<=line[0]<=end and value not in ('','.'):
                assert math.isfinite(float(value))
                result.append([code,vintage,line[0],float(value)])
    return result


def snapshot():
    rows, meta, bad = [], [], []
    for key,url in queries().items():
        path = CACHE/'alfred'/f'{key}.txt'
        try:
            text = path.read_text()
            cells = read_table(url, text)
        except Exception as exc:
            bad.append(key)
            continue
        meta.append([key,url,len(cells),digest(cells)])
        rows.extend([[key,*row] for row in cells])
    print('valid',len(meta),'missing',bad[:15],len(bad))
    if bad:
        return
    pd.DataFrame(rows,columns=['query','series','vintage','period','value']).to_csv(
        ROOT/'data/alfred.csv',index=False)
    pd.DataFrame(meta,columns=['query','url','observations','selection_sha256']).to_csv(
        ROOT/'data/alfred_queries.csv',index=False)


def digest(rows):
    return hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()


def verify():
    a = pd.read_csv(ROOT/'data/alfred.csv')
    meta = pd.read_csv(ROOT/'data/alfred_queries.csv')
    for r in meta.itertuples():
        cells = a[a['query']==r.query].iloc[:,1:].values.tolist()
        assert len(cells)==r.observations and digest(cells)==r.selection_sha256, r.query
    assert a.vintage.max() <= '2026-12-26'
    return a


if __name__=='__main__':
    import sys
    if '--queries' in sys.argv:
        (CACHE/'alfred').mkdir(exist_ok=True)
        print(json.dumps(queries()))
    elif '--snapshot' in sys.argv:
        snapshot()
    else:
        print(verify().groupby('series').size())
