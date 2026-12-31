"""C62 public spot commodity bars. Run from a scratch directory with indices.py on the path.
All dates are market dates. Later publication or revision of assessments is possible.
The working caches cm/ and indexcache/ are not deliverables.
"""
from datetime import date, datetime
from pathlib import Path
from statistics import median
import csv, io, json, re, subprocess

CACHE = Path('cm')
END = '2026-12-30'
FRED = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id='
REPO = 'https://raw.githubusercontent.com/datasets/'
OIL = REPO + 'oil-prices/6f8a4b80449ae92e0614ec4838349bd956b93110/data/'
GAS = REPO + 'natural-gas/21ae5e845da9767660b654ce20a7030790613281/data/'
BCRP = 'https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PD04701XD-PD04702XD-PD04704XD/json/2000-01-01/2026-12-30'
LME = 'https://www.westmetall.com/en/markdaten.php?action=table&field=LME_Cu_cash&year='

def get(url, name):
    path = CACHE / name
    if not path.exists():
        data = subprocess.check_output(['curl','--fail','-sSL','--retry','3','-m','60',url])
        path.write_bytes(data)
    return path.read_text(encoding='utf-8-sig')

def prices(url, name):
    r = csv.reader(io.StringIO(get(url, name)))
    next(r)
    return {d:float(x) for d,x in r if '2000-01-01'<=d<=END and x not in ('','.','NA')}

def write_close(out, asset, group, history, clock):
    assert len(history)>6400
    for d, x in sorted(history.items()):
        assert date.fromisoformat(d).weekday()<5 and (x>0 or asset=='WTI' and d=='2020-04-20')
        out.writerow([asset, group, d]+[round(x,6)]*4+['close', clock])

def energy(out, meta):
    for name, label, code, old in [
        ('BRENT','Europe Brent USD/bbl','DCOILBRENTEU',OIL+'brent-daily.csv'),
        ('WTI','Cushing WTI USD/bbl','DCOILWTICO',OIL+'wti-daily.csv'),
        ('NATGAS','Henry Hub USD/MMBtu','DHHNGSP',GAS+'daily.csv')]:
        current = prices(FRED+code, name)
        archive = prices(old, old.rsplit('/',1)[-1])
        both = current.keys() & archive.keys()
        assert len(both)>5000 and all(current[d]==archive[d] for d in both)
        n = len(archive.keys()-current.keys())
        write_close(out, name, 'energy', archive | current, 'EIA assessment date')
        meta.writerow([name,FRED+code+' | '+old,
            f'{label}, cash benchmark, no rolls. Date of assessment, EIA release lags. '
            f'{n} missing observations from July 2026 EIA archive, exact match on all {len(both)} common dates.'
            + (' Negative spot 2020-04-20 retained.' if name=='WTI' else '')])

def copper(out,meta):
    raw=json.loads(get(BCRP,'metals.json'))
    col=next(i for i,q in enumerate(raw['config']['series']) if 'Cobre' in q['name'])
    peru={}
    for r in raw['periods']:
        day,mon,yr=r['name'].split('.')
        mo='Ene Feb Mar Abr May Jun Jul Ago Set Oct Nov Dic'.split().index(mon)+1
        d=date(2000+int(yr),mo,int(day)).isoformat()
        p=r['values'][col]
        if p!='n.d.':
            peru[d]=float(p)/100  # US cents per lb
    west={}
    pattern=r'<td[^>]*>\s*(\d{1,2}\. [A-Za-z]+ \d{4})\s*</td>\s*<td[^>]*>\s*([0-9,.]+)\s*</td>'
    for yr in range(2008,2027):
        q=re.findall(pattern,get(LME+str(yr),str(yr)))
        assert len(q)>240
        for ds, price in q:
            d=datetime.strptime(ds,'%d. %B %Y').date()
            if d.weekday()<5 and d.isoformat()<=END:
                west[d.isoformat()]=float(price.replace(',',''))*.45359237/1000  # USD/t to USD/lb
    # Keep Westmetall alone after the cut. BCRP has some holiday repeats and discrepancies.
    common=west.keys() & peru.keys()
    assert len(common)>4500 and median(abs(west[k]/peru[k]-1) for k in common)<1e-5
    data={d:v for d,v in peru.items() if d<'2008-01-01' and d!='2006-05-29'} | west
    write_close(out,'COPPER','metals',data,'London cash date')
    meta.writerow(['COPPER',BCRP+' | '+LME+'2026',
        'London copper USD/lb. BCRP to 2007 excluding a repeated UK bank holiday quote 2006-05-29. '
        f'LME cash settlement via Westmetall from 2008, weekdays. Median absolute relative difference <1 bp on {len(common)} overlaps. '
        'Benchmarks can differ and publication lags. No rolls.'])

def bullion(out,meta):
    # Same four-year spot windows and raw OHLC mapping as technicals/feeds.spot_metals.
    import indices
    indices.cache.mkdir(exist_ok=True)
    for name,iid,ndp in [('gold',68,3),('silver',69,4)]:
        indices.ids[name]=iid
        try:
            rs=[r for y in range(2000,2027,4) for r in indices.fetch(name,y)]
        finally:
            del indices.ids[name]
        rows={}
        excluded=0
        for r in rs:
            d=r['rowDateTimestamp'][:10]
            if d>END or d<'2000-01-01' or date.fromisoformat(d).weekday()>=5:
                continue
            o,h,l,c=[round(float(r['last_'+v+'Raw']),ndp) for v in ['open','max','min','close']]
            if h==l:
                excluded+=1
                continue
            assert 0<l<=min(o,c)<=max(o,c)<=h
            rows[d]=[name.upper(),'metals',d,o,h,l,c,'high_low','OTC vendor day']
        assert len(rows)>6800
        out.writerows(rows[d] for d in sorted(rows))
        meta.writerow([name.upper(), indices.URL+str(iid),
            f'OTC spot USD/troy oz, provider daily boundary unverified. No rolls. Flat holiday bars omitted ({excluded}).'])

def main():
    CACHE.mkdir(exist_ok=True)
    with open('commodities.csv','w',newline='') as f, open('commoditiesmeta.csv','w',newline='') as g:
        out,meta=csv.writer(f),csv.writer(g)
        out.writerow('market class date open high low close basis clock'.split())
        meta.writerow(['market','source','warnings'])
        energy(out,meta)
        copper(out,meta)
        bullion(out,meta)
if __name__=='__main__':
    main()
