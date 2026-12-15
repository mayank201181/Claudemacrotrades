"""All daily lengths, using the same comparisons and clocks as the core atlas."""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from numba import njit

from atlas import Context, working_tape, table
from paths import Tape, alias, bars, best, day, HORIZONS, METHODS, MAIN, NAMES, BASKET

ROOT=Path(__file__).resolve().parents[1]
WIDTHS=np.arange(5,757,dtype=np.int16)
LIMITED=('USIG','USHY','BAA_AAA','BAA10Y','BAA20Y')
LOADERS={'extended':'extended_cash','extended_fx':'extended_fx','curves':'curves_source','credit':'credit_source'}
EXTRA={'SILVER_FUT':'Silver','BTCUSD':'Bitcoin / USD','NATGAS':'US natural gas','BASKET':'Six-market basket',
       'USIG':'US investment-grade OAS','USHY':'US high-yield OAS','BAA_AAA':'Baa minus Aaa',
       'BAA10Y':'Baa minus US 10Y','BAA20Y':'Baa minus US 20Y'}


EXTRA_FEEDS={'supplement':'supplement','curve_extra':'curve_extra'}


def inputs(work,out,cutoff,fetch):
    from run_current import pinned
    import importlib
    pinned(work,fetch)
    for key,name in LOADERS.items():
        mod=importlib.import_module(name)
        mod.build(work/'raw'/key,out,cutoff,fetch)
    for key,name in EXTRA_FEEDS.items():
        if not (ROOT/'code'/(name+'.py')).is_file():
            continue
        mod=importlib.import_module(name)
        mod.build(work/'raw'/key,out.parent/key,cutoff,fetch)
    (out/'as_of.txt').write_text(cutoff.isoformat()+'\n')


def info(core,wide):
    chunks=[]
    for name in ('cash','fx','rates',*LOADERS):
        home='wide' if name in LOADERS else 'core'
        src=wide if home=='wide' else core
        df=pd.read_csv(src/('coverage_'+name+'.csv'))
        df['area']=home
        df['feed']=name
        chunks.append(df)
    for key in EXTRA_FEEDS:
        p=wide.parent/key/('coverage_'+key+'.csv')
        if p.is_file():
            df=pd.read_csv(p)
            df['area']=key
            df['feed']=key
            chunks.append(df)
    tab=pd.concat(chunks,ignore_index=True)
    tab=tab.loc[~tab.asset.str.endswith('_M')].copy()
    for a in tab.loc[tab.asset.duplicated(),'asset']:
        if (wide/'bars'/f'{a}.csv').is_file() and (core/'bars'/f'{a}.csv').is_file():
            one,two=bars(wide,a),bars(core,a)
            if not one.equals(two):
                raise ValueError('Two inconsistent histories for '+a)
    tab=tab.drop_duplicates('asset',keep='first')
    tab.loc[tab.asset.eq('VIX'),'asset_class']='Volatility'
    tab=tab.fillna({'n':0})
    current=working_tape(core,'BASKET')
    tab=pd.concat([tab,pd.DataFrame([dict(asset='BASKET',area='core',feed='basket',
        asset_class='Basket',n=len(current.dates),unit='joint',detail='Equal weight on common dates.',
        source=', '.join(alias(n) for n in BASKET),expected=tab.loc[tab.asset=='SPX','expected'].iloc[0],
        first=day(current.dates[0]),last=day(current.dates[-1]),status='common dates')])],ignore_index=True)
    tab['code']=tab.asset
    tab.asset=tab.asset.map(alias)
    tab['stale_days']=(pd.to_datetime(tab.expected)-pd.to_datetime(tab['last'])).dt.days.clip(lower=0)
    tab['n']=tab.n.astype(int)
    tab.loc[tab.asset_class=='FX','unit']='quote'
    tab['rate']=tab.unit.eq('bp')|tab.asset_class.eq('Rates')
    tab['name']=[NAMES.get(c,EXTRA.get(c,v if pd.notna(v) else
                  (c[:3]+'/'+c[3:] if g=='FX' else c))) for c,v,g in zip(tab.code,tab.name,tab.asset_class)]
    tab['restricted']=tab.asset.isin(LIMITED)
    assert tab.asset.is_unique
    return tab.sort_values(['asset_class','asset']).reset_index(drop=True)


def tape(core,wide,r):
    if r['code']=='BASKET':
        return working_tape(core,'BASKET')
    loc={'core':core,'wide':wide}.get(r['area'],wide.parent/r['area'])
    return Tape.make(bars(loc,r['code']),rates=(r['rate'],))


@njit(cache=True)
def select(matrix,widths):
    # Return a compact set of ranks without revisiting the continuation.
    m=len(widths)
    chosen=np.full((m,3,5),-1,np.int32)
    metrics=np.full((m,3,5),np.nan)
    counts=np.zeros((m,3),np.int32)
    for k in range(m):
        for col in range(3):
            d=matrix[k,:,col]
            counts[k,col]=np.isfinite(d).sum()
            js=best(d,60,5)
            for rank,j in enumerate(js):
                chosen[k,col,rank]=j
                metrics[k,col,rank]=d[j]
    return chosen,metrics,counts


def write_pq(frame,path,quality=9):
    path.parent.mkdir(parents=True,exist_ok=True)
    # Stable, portable types. Preserve the full precision of ranking privately.
    tab=pa.Table.from_pandas(frame,preserve_index=False)
    pq.write_table(tab,path,compression='zstd',compression_level=quality,write_statistics=True,
                   use_dictionary=True,data_page_version='2.0',row_group_size=128000)


@lru_cache(maxsize=2)
def context_at(core):
    return Context(core)


def scan_one(job):
    core,wide,temp,row=job
    a=row['asset']
    out=temp/a
    out.mkdir(exist_ok=True,parents=True)
    if not row['n']:
        return a,'No clean price series',0
    if row['n']<=120:
        return a,'At most 120 observations',0
    t=tape(core,wide,row)
    if row['n']!=t.t+1 or row['last']!=day(t.dates[-1]):
        raise ValueError('Coverage mismatch for '+a)
    if t.region_length()<60 or not t.usable(5):
        return a,'Incomplete current volatility history',0
    if row['stale_days']>14:
        return a,'No current endpoint within 14 calendar days',0
    ctx=context_at(core)
    # Weekends also count for a market that trades seven days a week.
    maximum=int(WIDTHS.max())
    if row['asset_class']=='Crypto':
        maximum=max(maximum,t.t-int(t.dates.searchsorted(t.dates[-1]-pd.DateOffset(years=3))))
    ws=np.arange(5,min(maximum,t.region_length())+1,dtype=np.int16)
    # The distance kernel allocates one contiguous block. Reuse its memory
    # without an extra stack/copy for the largest daily tapes.
    lookup=t.lookup(ws)
    base=lookup[int(ws[0])].base
    matrix=base if base is not None and base.shape==(len(ws),t.t+1,3) else np.stack(list(lookup.values()))
    js,metrics,counts=select(matrix,ws)
    del lookup,base,matrix
    ix,mi,ri=np.where(js>=0)
    selected=js[ix,mi,ri]
    wsx=ws[ix]
    assert np.all(selected+60<t.t-np.maximum(wsx.astype('int64'),60))
    dates=t.dates.strftime('%Y-%m-%d').to_numpy()
    start=dates[t.t-ws.astype(np.int64)]
    daily=pd.DataFrame(dict(asset=a,window=ws,current_start=start,as_of=row['last']))
    for c,name in enumerate(METHODS):
        daily['eligible_'+name]=counts[:,c]
        daily['n_'+name]=(js[:,c]>=0).sum(axis=1).astype('int8')
    write_pq(daily,out/'support.parquet')
    if not len(ix):
        return a,'No complete disjoint historical window',0
    # Sorted by rank first for runs of neighbouring windows sharing one episode.
    matches=pd.DataFrame(dict(asset=a,method=np.array(METHODS)[mi],rank=(ri+1).astype('int8'),
        window=wsx,start=dates[selected-wsx],end=dates[selected],distance=metrics[ix,mi,ri]))
    matches=matches.sort_values(['method','rank','window'])
    write_pq(matches,out/'matches.parquet')
    rows=[]
    for i in np.unique(selected):
        common=dict(asset=a,end=dates[i],**{f'expiry_{h}':dates[i+h] for h in HORIZONS})
        for k,n in enumerate(t.names):
            hist=t.forward(i,k)
            note=ctx.composite(t,i,k)
            rows.append(dict(**common,leg=alias(n),unit='bp' if t.rates[k] else '%',
                **hist,backdrop=note['backdrop'],url=note['source_url']))
    write_pq(pd.DataFrame(rows),out/'episodes.parquet')
    age,kind=t.turn()
    result=dict(as_of=row['last'],age=age,kind=kind,current_run=t.region_length()+1,
                gap_count=int(t.segment[-1]),widths=int((daily.n_vol>0).sum()),
                full_widths=int((daily.n_vol==5).sum()),max_width=int(daily.window[daily.n_vol>0].max()),
                shape_widths=int((daily.n_shape>0).sum()),n_distinct=len(np.unique(selected)),
                evaluated=int(counts[:,0].astype(np.int64).sum()))
    (out/'run.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    return a,'',len(matches)


def scan(core,wide,temp,jobs=3,only=None):
    temp.mkdir(parents=True,exist_ok=True)
    src=info(core,wide)
    if only:
        src=src[src.asset.isin(only)].copy()
    jobspec=[(core,wide,temp,row) for row in src.to_dict('records')]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        notes=list(pool.map(scan_one,jobspec))
    results=pd.DataFrame(notes,columns=['asset','issue','matches'])
    print('Scanned',len(notes),'assets,',results.matches.sum(),'matches',flush=True)
    if not only:
        table(results,temp/'status.csv')
    return results


def render(core,wide,scans,output,cutoff,jobs=2):
    from wide_export import pack, charts
    from wide_view import make
    from wide_report import report
    dest=output/'wide'
    src,df,_=pack(core,wide,scans,dest)
    charts(core,wide,dest,src,df,jobs)
    books=make(core,wide,scans,dest,src)
    report(dest,scans,src,df,books,cutoff)


def refresh(work,target,output,cutoff,fetch,do_inputs=True,inputs_only=False):
    """Broader outputs use separate folders for each private rebuild."""
    import stage
    home=work if target.name=='core' else work/(target.name+'_expanded')
    home.mkdir(exist_ok=True,parents=True)
    wide=home/'wide'
    jobs=max(1,min(3,int(os.environ.get('C04_WORKERS','2'))))
    if do_inputs:
        if fetch:
            try:
                stage.restore(work,True)
            except (OSError,subprocess.CalledProcessError) as e:
                print('Staged inputs unavailable:',e)
        inputs(work,wide,cutoff,fetch)
    if inputs_only:
        return
    if (target/'as_of.txt').read_text().strip()!=cutoff.isoformat():
        raise ValueError('Wrong core cutoff')
    if (wide/'as_of.txt').read_text().strip()!=cutoff.isoformat():
        raise ValueError('Wrong broad cutoff')
    for name in ('wide_checks.csv','wide_flags.csv'):
        (output/name).unlink(missing_ok=True)
    scan(target,wide,home/'scans',jobs)
    render(target,wide,home/'scans',output,cutoff,jobs)
