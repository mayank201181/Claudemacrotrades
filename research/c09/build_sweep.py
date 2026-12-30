"""Serialize signed, partitioned C09 inputs for the C++ discovery engine."""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from calendars import days, blocks, rng, N_BLOCKS, phase
from signals import US, FIRST, RATES, START, CUT, ARCHIVE, WINDOWS, catalogue
from folds import clocks, supplemental
from grid import (grid, TARGETS, lookup, descriptor, US_STATES, OWN, ASSETS,
                  RATES_US, verify_grid, boundary_of)
from panels_b import (event_panel, forecast, decisions, months_phase, state_paths,
                      strata, state_symbol)
from protocol import HERE, WORK, digest, stamp, verify
from inference import weights

DATA=ARCHIVE/'inputs.bin'
BINARY=ARCHIVE/'run_grid'
STATE_NAMES=('all',)+US_STATES+OWN
SYMBOLS=(US,)+ASSETS
N_DRAWS=1000
MAGIC=20261217
STAT_FIELDS=('n_active','n','hits','multi','free','pool','pool_hits','era_ok','era_pos',
             'rot_n','rot_ex','perm_n','perm_ex','worker','obs_qualifies','reserved')
STATS=np.dtype([(k,'<f8') for k in ('expected','p','t','sr','skew','kurt','se')]+
               [('offset','<u8')]+[(k,'<i4') for k in STAT_FIELDS])
assert STATS.itemsize==128


@lru_cache(None)
def stream(name):
    return rng('Bshift',name).random(N_DRAWS)


def rotation(name,n):
    u=stream(name)
    if n>=48:
        shifts=24+np.floor(u*(n-47)).astype(int)
    elif n>1:
        legal=np.arange(24,24+n)
        legal=legal[legal%n!=0]
        shifts=legal[np.floor(len(legal)*u).astype(int)]%n
    else:
        shifts=np.zeros(N_DRAWS,dtype=int)
    return np.r_[0,shifts]


def ints(out,*v):
    np.asarray(v,dtype='<i4').tofile(out)


def matrix(out,*cols):
    np.stack(cols,axis=1).astype('<i4').tofile(out)


def write_signals(out):
    tapes=[*clocks().values(),*supplemental().values()]
    ints(out,len(tapes))
    seen=set()
    for s in tapes:
        k=(s.id,s.start.year)
        assert k not in seen
        seen.add(k)
        c=s.clock
        assert c.available.is_monotonic_increasing and c.available.is_unique
        n=len(c)
        ints(out,*k,n)
        matrix(out,days(c.available),c.direction)
        rotation(s.name,n).astype('<i4').tofile(out)
    print(stamp(),'monthly tapes',len(tapes),flush=True)


def write_targets(out):
    ints(out,len(TARGETS))
    for i,t in enumerate(TARGETS):
        is_event=t.mode=='event'
        if is_event:
            panel=event_panel(t)
            d=panel.dates
            ids=strata(d,panel.status)
            flag=panel.is_event.astype(int)
            terminal=d.year
        else:
            path=forecast(t.instrument,t.horizon,t.start)
            d=path.dates
            ids=strata(d,months_phase(t.economy,t.start))
            flag=np.where(np.isfinite(path.change),(path.change*t.sign>0).astype(int),-1)
            terminal=path.stop.year.fillna(9999)
        sym=SYMBOLS.index(t.instrument) if t.instrument in SYMBOLS else 0
        ints(out,i,int(is_event),t.start.year,sym,len(d))
        matrix(out,days(d),d.year,blocks(d),ids,flag,terminal)
    print(stamp(),'targets',len(TARGETS),flush=True)


def write_states(out):
    entries=set()
    for floor in (FIRST,RATES):
        for s in STATE_NAMES[1:]:
            for sym in ASSETS:
                if floor==FIRST and (s.startswith('slope_') or sym in RATES_US):
                    continue
                entries.add((s,state_symbol(s,sym),floor))
    ints(out,len(entries))
    for s,sym,floor in sorted(entries):
        a=state_paths(s,sym,floor)
        assert a.shape==(N_DRAWS+1,len(decisions(floor))) and a.min()>=-1 and a.max()<=1
        ints(out,STATE_NAMES.index(s),SYMBOLS.index(sym),floor.year,a.shape[1])
        a.astype('i1').tofile(out)
    print(stamp(),'state histories',len(entries),flush=True)


def write_plan(out):
    from grid import LABELS
    d=grid()
    m=lookup()
    ints(out,len(m))
    for key,v in m.items():
        ints(out,key,len(v),*v)
    start_year=catalogue().discovery_start.str[:4].astype(int).to_numpy()
    year=np.maximum(start_year[d.signal],np.where(d.confirm>=0,start_year[d.confirm],1900))
    year=np.maximum(year,np.where(d.state.str.startswith('slope_'),1976,1900))
    assert len(d)==525424 and d['size'].sum()==11350976 and d.batch.max()==len(LABELS)
    state=d.state.map(dict(zip(STATE_NAMES,range(len(STATE_NAMES)))))
    assert state.notna().all()
    ints(out,len(d))
    matrix(out,d.first_cell,d.batch,d.signal,d.side,d.confirm,d.side2,d.window,state,d.menu,d['size'],year)
    aud=pd.read_csv(HERE/'audit_cells.csv').cell
    ints(out,len(aud),*aud)
    print(stamp(),'exposures',len(d),flush=True)


def prepare():
    verify()
    verify_grid()
    ARCHIVE.mkdir(parents=True,exist_ok=True)
    path=DATA.with_suffix('.pending')
    with path.open('wb') as out:
        ints(out,MAGIC,N_DRAWS,N_BLOCKS,STATE_NAMES.index(OWN[0]))
        for w in WINDOWS:
            ints(out,*w)
        write_signals(out)
        write_targets(out)
        write_states(out)
        write_plan(out)
        ints(out,MAGIC)
    path.replace(DATA)
    weights('B').T.copy().astype('<f8').tofile(ARCHIVE/'weights.bin')
    receipt=dict(utc=stamp(),input_sha256=digest(DATA),weights_sha256=digest(ARCHIVE/'weights.bin'),
                 blocks=N_BLOCKS,draws=2000,record_bytes=STATS.itemsize,
                 fields=[k for k in STATS.names],grid_receipt=digest(HERE/'grid_receipt.json'))
    (ARCHIVE/'prepared.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(stamp(),'prepared',DATA.stat().st_size,flush=True)


def compile_engine(name,source=None):
    out=ARCHIVE/name
    cmd=['g++','-O3','-march=native','-std=c++17','-fopenmp','-ffp-contract=off',
         '-Wall','-Wextra','-Werror=return-type',str(HERE/(source or name+'.cpp')),'-o',str(out)]
    subprocess.run(cmd,check=True)
    return out


if __name__=='__main__':
    prepare()
