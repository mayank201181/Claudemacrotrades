"""MAS money supply on SingStat, with its discontinued DBU history and the 2021 classification break."""
from pathlib import Path
from functools import lru_cache
import json
from asialiq import parse as native_parse
from cc_sea import growth

@lru_cache(maxsize=1)
def archive():
    return json.loads(Path(__file__).with_name('a46_sg_discontinued.json').read_text())

def parse(body,row):
    p=row['params']
    table=json.loads(body)['Data']
    if table['id']!='M701111' or table['datasource']!='MONETARY AUTHORITY OF SINGAPORE':
        raise ValueError('MAS national release identity changed')
    field=p['code']
    series=next(x for x in table['row'] if x['rowText']==field)
    if 'million' not in series['uoM'].lower():
        raise ValueError('Unexpected SingStat currency unit')
    current=dict(native_parse(body,{'params':{'feed':'singstat','code':field}}))
    fixed=archive()
    if max(fixed[field])>=min(current):raise ValueError('Discontinued and current MAS classifications overlap')
    if not p.get('growth'):
        return sorted({**fixed[field],**current}.items())
    # Comparisons spanning the July 2021 removal of the DBU/ACU divide are undefined.
    prior=growth(fixed[field],12)
    recent=growth(current,12)
    return [(date,round(value,p['digits']) if 'digits' in p else value) for date,value in prior+recent]
