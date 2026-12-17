"""Independent digest-checked public inputs for G4. Usage as in edge.py."""
import csv, hashlib, io, json, os, re, zipfile
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from lxml import etree
import openpyxl
from edge import CACHE, HERE, NY, PIN, POST, REV, UTC, git, src, versions

G4 = HERE.parents[1]/'g4'
RAW = json.loads((CACHE/'snapshot.json').read_bytes())['series']
STORE = Path(os.environ['C06_G4_CACHE'])
INDEX = {}
for p in STORE.glob('*.json'):
    if p.stem!='trace':
        info=json.loads(p.read_bytes())
        if info.get('http')==200:
            INDEX[info['sha256'][:16]]=p,info

def records(file):
    return list(csv.DictReader((G4/file).read_text().splitlines()))

def body(record, host):
    path,meta=INDEX[record['digest']]
    assert meta['url'].startswith('https://'+host+'/')
    content=path.with_suffix('.body').read_bytes()
    assert hashlib.sha256(content).hexdigest()==meta['sha256']
    return io.BytesIO(content)

daily={r['publisher']:r for r in records('daily.csv')}
g17=next(r for r in records('alternatives.csv') if r['key'].endswith('/industrial_production'))

def fed(group,record):
    with zipfile.ZipFile(body(record,'www.federalreserve.gov')) as z,z.open(group+'_data.xml') as f:
        for _,node in etree.iterparse(f,tag='{*}Series'):
            yield node
            node.clear()

def values(node):
    return {x.get('TIME_PERIOD'):Decimal(x.get('OBS_VALUE')) for x in node if x.get('OBS_STATUS')=='A'}

rates={}
for node in fed('H15',daily['Fed H.15']):
    if node.getparent().get('id')!='H15' or node.get('FREQ')!='9':continue
    typ,m=node.get('INSTRUMENT'),node.get('MATURITY')
    if (typ=='TCMNOM' and m in {'Y2','Y5','Y10','Y30'}) or (typ=='TCMII' and m=='Y10'):
        assert node.get('UNIT')=='Percent:_Per_Year'
        rates[typ,m]=values(node)
assert len(rates)==5

def curve(record):
    with io.TextIOWrapper(body(record,'home.treasury.gov'),encoding='utf-8-sig') as f:
        rows=csv.reader(f)
        head=[x.upper() for x in next(rows)]
        return {datetime.strptime(r[0],'%m/%d/%Y').date().isoformat():dict(zip(head,r)) for r in rows}

curves={k:curve(daily['U.S. Treasury '+v]) for k,v in [('TCMNOM','par'),('TCMII','real')]}
proof={}
for (typ,m),items in rates.items():
    matched=curves[typ]
    common=items.keys() & matched.keys()
    col=m[1:]+' YR'
    assert all(items[t]==Decimal(matched[t][col]) for t in common)
    label=('real_' if typ=='TCMII' else '')+'yield_'+m[1:]+'y'
    last=RAW['United States/'+label]
    assert max(items)==last['observation_date'] and Decimal(str(last['value']))==items[max(items)]
    proof[label]=dict(shared=len(common),published=max(items),official=max(matched))
long=rates['TCMNOM','Y10']
y10=RAW['United States/yield_10y']
eligible=[]
monthly=[]
for k,r in RAW.items():
    if not k.endswith('/spread_10y_ust') or r['state']!='ok':continue
    local=RAW[r['country']+'/yield_10y']
    d=r['observation_date']
    if local['frequency'].startswith('monthly'):
        inputs=[v for t,v in long.items() if t[:7]==d[:7]]
        assert len(inputs)>15
        base=sum(inputs)/len(inputs)
        monthly.append(k)
    elif d>max(long):
        base=long[max(long)]
        assert (datetime.fromisoformat(d)-datetime.fromisoformat(max(long))).days <= 7
        eligible.append(k)
    else:continue
    expected=(Decimal(str(local['value']))-base)*100
    assert abs(expected-Decimal(str(r['value'])))<=Decimal('0.005001')
lag=next(r for r in POST['rows'] if r['c']=='United States' and r['i']=='yield_10y')
assert UTC.astimezone(NY).hour<17 and UTC.astimezone(NY).date().isoformat()==PIN['as_of']

for node in fed('G17',g17):
    if node.getparent().get('id')=='IP_MAJOR_INDUSTRY_GROUPS' and node.get('SERIES_CODE')=='B50001' and node.get('SA')=='SA':
        months={d[:7]:v for d,v in values(node).items()}
        old=RAW[g17['key']]
        last=max(months)
        prev=str(int(last[:4])-1)+last[4:]
        yoy=(months[last]/months[prev]-1)*100
        assert old['observation_date'][:7]==last and abs(Decimal(str(old['value']))-yoy)<Decimal('0.000051')
        unit=dict(published=old['unit'],fed=node.get('UNIT'),growth_agrees=True)
        break

with io.TextIOWrapper(body(daily['Bank of England Bank Rate'],'www.bankofengland.co.uk'),encoding='utf-8-sig') as f:
    data=csv.reader(f)
    assert next(data)[:2]==['DATE','IUDBEDR']
    official={datetime.strptime(r[0],'%d %b %Y').date().isoformat():Decimal(r[1]) for r in data if len(r)>1 and r[1]}
hist=json.loads((CACHE/'hist/united_kingdom.json').read_bytes())['policy_rate']['p']
common=[d for d,v in hist if d in official and Decimal(str(v))==official[d]]
assert len(common)==sum(d in official for d,v in hist)

f=versions(REV)
catalog={(r['country'],r['indicator']):r for r in f.read_map()}
annex=records('annex.csv')
wb=openpyxl.load_workbook(body(annex[0],'www.bankofengland.co.uk'),read_only=True,data_only=True)
for rec in annex:
    name=rec['key']
    tag=catalog[tuple(name.split('/'))]['params']
    rows=list(wb[tag['sheet']].values)
    actual,=[row for row in rows if row[:2]==(tag['label'],'Past three months')]
    j=max(i for i,x in enumerate(actual) if isinstance(x,(float,int)))
    h=next(i for i,x in enumerate(rows) if x[j] in ('Q1','Q2','Q3','Q4'))
    year=next(x for x in rows[h-1][:j+1][::-1] if x)
    d=RAW[name]['observation_date']
    assert d.startswith(f'{int(year)}-{3*int(rows[h][j][-1]):02d}-')
    assert abs(actual[j]-RAW[name]['value'])<.000051
wb.close()

hide=set(re.findall("'([^']+)'",next(s for s in src('site/countries.js').splitlines() if 'const HIDE = new Set' in s)))
charts={p.stem:json.loads(p.read_bytes()) for p in (CACHE/'hist').glob('*.json')}
counts=Counter()
for row in PIN['rows']:
    c,i=row['c'],row['i']
    if i in hide:continue
    counts['visible']+=1
    counts['due']+=int(bool(row.get('lag')))
    if row['st']=='retained':
        stamp=RAW[c+'/'+i].get('last_success_utc')
        if stamp and (datetime.fromisoformat(PIN['fetch_utc'])-datetime.fromisoformat(stamp)).days>=14:
            counts['retained_14d']+=1
    if type(row['v']) not in (float,int):continue
    counts['numeric']+=1
    if row['chg'] is not None or row['pcts'].get('10') is not None or row['pct'] is not None:continue
    counts['without_default']+=1
    points=charts[c.lower().replace(' ','_')].get(i,{}).get('p',[])
    if row['pcts']:counts['other_window']+=1
    elif len(points)<2:counts['no_public' if not points else 'one']+=1
    else:
        counts['prior']+=1
        args=catalog.get((c,i),dict(country=c,indicator=i,frequency=row['f']))
        alt=f.metrics(points,args).get('previous_observation')
        if alt:
            assert c!='India' and alt['date']==points[-2][0] and points[-1][0]==row['d']
            counts['dated']+=1

print(json.dumps(dict(commit=git('rev-parse','--short',REV or 'HEAD'),official_curves=proof,
       ny_time=UTC.astimezone(NY).isoformat(),published_sgt_lag=lag['lag_sessions'],
       completed_us_sessions=sum(d>lag['d'] for d in curves['TCMNOM']),monthly_ust=len(monthly),
       carried_daily_ust=len(eligible),ip=unit,bank_rate_common=len(common),boe_annex=len(annex),
       comparisons=counts),indent=2))
