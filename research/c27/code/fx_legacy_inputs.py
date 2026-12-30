"""Earlier dated metals and Shanghai data. Save only derived daily control indices."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import time
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from fx import INPUT, ROOT, load
from fx_inputs import save

CACHE = ROOT/'.cache'/'legacy'
BASE = ('https://raw.githubusercontent.com/houmingyuan/pysystemtrade/'
        '66cb745ebee6a7bf8f2aae02db2cf72af61d4413/data/futures/norgate_export/')
MONTHS = {'COPPER':[3,5,7,9,12],'GOLD':[2,4,6,8,10,12]}


def jobs():
    out = {'tdx':('https://raw.githubusercontent.com/lhw828/lday2csv/'
                  'd3ea854b376f7bd1ec7e1118ad3c3c36aab7c235/csv/sh/sh000001.csv'),
           'hq':('https://raw.githubusercontent.com/jones2000/HQChart/'
                 'e3098a0d13a0d48540c47ac729407be34ca54a39/'
                 'C%2B%2B%E6%8C%87%E6%A0%87%E8%AE%A1%E7%AE%97%E5%BC%95%E6%93%8E/'
                 'py%E7%89%88%E6%9C%AC/test_data/day/000001.SH.csv')}
    for name,months in MONTHS.items():
        for y in range(1984,2006):
            for m in months:
                key = f'{name}_{y}{m:02}00'
                out[key] = BASE+key+'.csv'
    return out


def fetch(item):
    key,url = item
    dest = CACHE/key
    if not dest.exists():
        for i in range(3):
            try:
                with urlopen(Request(url,headers={'User-Agent':'C27-public-research/1.0'}),timeout=40) as r:
                    assert r.status==200 and r.url==url
                    dest.write_bytes(r.read())
                time.sleep(.65)
                break
            except OSError as exc:
                if i==2 or getattr(exc,'code',0) not in (502,503,504):
                    raise
                time.sleep(4*(i+1))
    return dict(file=key,url=url,sha256=sha256(dest.read_bytes()).hexdigest(),bytes=dest.stat().st_size,
                fetched_utc=datetime.fromtimestamp(dest.stat().st_mtime,timezone.utc).isoformat(timespec='seconds'))


def acquire():
    CACHE.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(fetch,jobs().items()))
    print(len(rows),'public input files')
    return rows


def chain(name):
    parts=[]
    for path in sorted(CACHE.glob(name+'_??????00')):
        f = pd.read_csv(path,usecols=['DATETIME','FINAL','VOLUME'],parse_dates=['DATETIME'])
        f = f.set_index('DATETIME')
        assert f.index.is_unique and f.index.is_monotonic_increasing
        f['code'] = int(path.name.split('_')[1][:6])
        parts.append(f.reset_index())
    bills = pd.concat(parts)
    px = bills.pivot(index='DATETIME',columns='code',values='FINAL').sort_index()
    vol = bills.pivot(index='DATETIME',columns='code',values='VOLUME').reindex_like(px)
    assert px.columns.is_monotonic_increasing
    active = vol.gt(0)&px.gt(0)
    keep = active.any(axis=1)
    px,vol,active=px[keep],vol[keep],active[keep]
    date = px.index
    permitted = px.columns.to_numpy()[None,:] > (date.year*100+date.month).to_numpy()[:,None]
    valid = active & active.shift(1,fill_value=False) & permitted
    prior = vol.shift(1).where(valid,other=-1)
    code = prior.idxmax(axis=1).where(valid.any(axis=1))
    choosing = prior.columns.to_numpy()[None,:]==code.to_numpy()[:,None]
    series = (px/px.shift(1)).where(choosing).sum(axis=1,min_count=1).loc['1984':'2005-01']
    assert series.iloc[1:].gt(0).all()
    series.iloc[0] = 1
    print(name,len(series),series.min(),series.max(),series.index.min(),series.index.max())
    return pd.DataFrame({name.title():100*series.cumprod(),
                         name.title()+'_contract':code.reindex(series.index).astype('Int64')})


def build():
    sources = pd.DataFrame(acquire())
    dest = INPUT/'fx_legacy_sources.csv'
    if dest.exists():
        assert pd.read_csv(dest).sha256.to_list()==sources.sha256.to_list()
    else:
        sources.to_csv(dest,index=False)
    x = pd.read_csv(CACHE/'tdx',index_col=0,parse_dates=[0]).Close.loc[:'2005-01']
    y = pd.read_csv(CACHE/'hq',index_col=0,parse_dates=[0]).close.loc[:'2005-01']
    assert x.index.equals(y.index) and x.index.is_unique and x.index.is_monotonic_increasing
    assert x.gt(0).all() and len(x)==3474 and max(abs(x/y-1))<.004
    raw = pd.concat([chain(k) for k in MONTHS]+[(100*x/x.iloc[0]).rename('China')],axis=1)
    current = load()[1]
    checks=[]
    for k in ['Copper','Gold','China','China_HQ']:
        lhs,rhs = (x,y) if k=='China_HQ' else (raw[k].dropna(),current[k].dropna())
        comp = pd.concat([lhs,rhs],axis=1,join='inner')
        r = comp.pct_change().dropna()
        corr = r.iloc[:,0].corr(r.iloc[:,1])
        checks.append(dict(series=k,alternate='HQChart' if k=='China_HQ' else 'Yahoo',
                           paired_levels=len(comp),start=comp.index.min(),end=comp.index.max(),
                           paired_return_corr=corr,max_abs_return_gap_bp=10000*abs(r.iloc[:,0]-r.iloc[:,1]).max()))
    pd.DataFrame(checks).to_csv(INPUT/'fx_legacy_checks.csv',index=False,float_format='%.10g')
    save(raw.sort_index().rename_axis('date').reset_index(),'fx_legacy')


if __name__=='__main__':
    build()
