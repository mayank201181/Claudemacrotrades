"""One cell per issue. Recheck ALFRED's actual headers and reference months."""
import csv
import hashlib
import io
from collections import defaultdict
import requests
from acquire import BASE, T, rows

SERIES={
    'MNY':'PPCDISA066MSFRBNY','MPHL':'PPCDFSA066MSFRBPHI','MDAL':'PRMSAMFRBDAL',
    'SNY':'PPCDINA066MNFRBNY','SPHL':'PPBNDIF066MSFRBPHI','SDAL':'TSSOSINPSAMFRBDAL',
}
TMOS=dict(zip('activity production orders shipments employment hours prices selling wages deliveries inventories'.split(),
              'BACT PROD VNWO VSHP NEMP AVGWK PRM PFG WGS DTM FGI'.split()))


def url(ids,days,months):
    dates=','.join(x+'-01' for x in months)
    return ('https://alfred.stlouisfed.org/graph/alfredgraph.csv?id='+','.join(ids)
            +'&vintage_date='+','.join(days)+'&cosd='+dates+'&coed='+dates)


def queries():
    grouped=defaultdict(list)
    for r in rows('c19/tables/regional_alfred.csv'):
        group=r['target']+r['region']
        if r['timing_only']=='False':
            grouped[group+'_'+r['month'][:4]].append((SERIES[group],r['vintage_day'],r['month']))
    for mon,day in [('2026-11','2026-11-30'),('2026-12','2026-12-28')]:
        grouped['Dallas_'+mon]=[(code+'SAMFRBDAL',day,mon) for code in TMOS.values()]
    grouped['MDAL_2026'].append(('PRMSAMFRBDAL','2026-12-28','2026-12'))
    return {k:url(*zip(*v)) for k,v in sorted(grouped.items())}


def series_data(name, body):
    head,*rest=csv.reader(io.StringIO(body))
    assert head[0]=='observation_date'
    out={row[0]:row for row in rest}
    assert len(out)==len(rest)
    src=queries()[name]
    ids,days,months,_=[s.split('=')[1].split(',') for s in src.split('?')[1].split('&')]
    assert head[1:]==[i+'_'+d.replace('-','') for i,d in zip(ids,days)]
    for idx,(code,date,month) in enumerate(zip(ids,days,months),1):
        val=out.get(month,['']*len(head))[idx]
        yield [name,code,month[:7],date,'' if val in ('','.','NA') else float(val)]


def run():
    found=[]
    manifest=[]
    cache=BASE/'vintage'
    cache.mkdir(exist_ok=True)
    for key,src in queries().items():
        p=cache/(key+'.csv')
        if not p.exists():
            resp=requests.get(src,timeout=60)
            resp.raise_for_status()
            p.write_bytes(resp.content)
        vals=list(series_data(key,p.read_text(encoding='utf-8-sig')))
        digest=hashlib.sha256(repr(vals).encode()).hexdigest()
        manifest.append([key,len(vals),sum(x[-1]!='' for x in vals),digest,src])
        found.extend(vals)
    for filename,cols,data in [('district_prices','query code period vintage value',found),
                               ('district_queries','query n found selection_sha256 url',manifest)]:
        with (T/(filename+'.csv')).open('w') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(cols.split())
            w.writerows(data)


if __name__=='__main__':
    run()
