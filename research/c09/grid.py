"""The outcome-free C09 discovery registry. IDs are zero-based throughout."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
import csv
import gzip
import io
import json

import numpy as np
import pandas as pd

from calendars import bundle, CACHE, START, CUT
from protocol import HERE, REF, WORK, digest, save_new, verify
from signals import (catalogue, DISCOVERY, HOLDOUT, US, FIRST, RATES,
                     WINDOWS, FOCAL, is_rate, CATALOG, CLOCKS)

EQUITIES = ('SPX','NDX','RUT','SPXEW')
DOLLARS = ('DXY', 'DTWEXBGS', 'NEER_USA')
RATES_US = ('US2Y', 'US10Y')
METALS = ('GOLD', 'COPPER')
ASSETS = EQUITIES + DOLLARS + RATES_US + METALS
BENCH = ('SPX','DXY')
POLICY = ('hiking', 'cutting', 'pause')
TREND = ('bull', 'bear')
DRAWDOWN = ('dd10','dd15','dd20')
STRESS = ('high_vix','low_vix')
MACRO = ('ip_pos','ip_nonpos','slope_pos','slope_nonpos')
OWN = ('above_ma','below_ma','high_rv','low_rv')
US_STATES = TREND + DRAWDOWN + POLICY + STRESS + MACRO
SPLIT_STATES = TREND + POLICY + STRESS
HORIZONS = (21,63,126)
SIGNS = (1,-1)
# Non-equity, non-FX market proxies have no more than one geographic owner.
PEERS = tuple(iso for iso in DISCOVERY if iso != 'WLD')
CAL_FILE = HERE / 'targets.csv'
MENU_FILE = HERE / 'menus.csv'
PLAN_FILE = HERE / 'grid.csv.gz'
GRID_FILE = HERE / 'grid.json'
INPUT_FILES = ('cash','fx','neer','broad','yields','yields_available','usmacro',
               'usmacro_extra','oecd','bci','joint','joint_1976')
LABELS = (
    'US anchor families', 'US surveys and substitutes', 'US archived and alternative signals',
    'Local monthly panels', 'World series', 'Overseas releases before US moves',
    'Matured SPX joint histories', 'Matured dollar joint histories',
    'US two-release confirmations', 'Anchor filters with an independent series',
    'Anchor market states', 'US level turns by market state', 'Substitute filters by market state',
    'Joint histories by market state', 'Confirmed anchors by market state',
    'Confirmed US level turns by market state',
)
# Confirming families chosen before any B score. Always use distinct series.
CONFIRM = FOCAL + ('ORDERS_HISTORY_USA','GACDFSA066MSFRBPHI','NOCDFSA066MSFRBPHI',
    'CLI_USA','BCI_USA','curve3m','curve5s30s','baa','real10','payrolls','claims','permits')
DUPLICATES = (('PMI_USA','PMI_FF_USA'), ('ORDERS_HISTORY_USA','ORDERS_USA'),
              ('EMPLOYMENT_HISTORY_USA','EMPLOYMENT_USA'))
ISO_MAP = pd.read_csv(REF / 'market_map.csv',keep_default_na=False).set_index('economy')
RESERVE_GB = (('BCI_GBR','IP_GBR'),('PMI_GBR','IP_GBR'),('curve_GBR','FTSE'),('IP_GBR','NEER_GBR'),
              ('IP_GBR','GBPUSD'))


@dataclass(frozen=True)
class Target:
    economy: str
    mode: str
    family: str
    instrument: str
    event: str = ''
    horizon: int = 0
    sign: int = 0

    def key(self):
        return self.economy, self.family, self.instrument, self.event

    @property
    def start(self):
        if self.economy != US:
            return START
        if self.instrument in RATES_US:
            return RATES
        return FIRST


def target_iter():
    for iso in (US,*PEERS,'WLD'):
        # Retain calendar identities without loading or inspecting event rows.
        for key in sorted(bundle()['routes']):
            code, fam, sym, event, strict = key.split('|')
            if code != iso or strict != '0' or fam not in ('macro','policy') or sym == 'ECB':
                continue
            yield Target(iso, 'event', fam, sym, event)
        if iso == 'WLD':
            continue
        if iso == US:
            equity = EQUITIES
            others = DOLLARS + RATES_US + METALS
        else:
            equity = (ISO_MAP.loc[iso,'equity'],)
            if iso == 'HKG':
                equity += ('HSCEI',)
            spot = ISO_MAP.loc[iso,'fx']
            others = ('NEER_'+iso,) + ((spot,) if spot and spot!='EURUSD' else ())
        assert all(equity) and not any(s in ('EURUSD','AUDUSD','USDJPY') for s in others)
        for sym in equity:
            for depth, event in product((10,15,20), ('peak','trough','stabilisation')):
                yield Target(iso, 'event', 'equity'+str(depth), sym, event)
        for sym in others:
            for threshold, event in product(('sigma15','sigma20','sigma25'), ('peak','trough')):
                yield Target(iso, 'event', threshold, sym, event)
        for sym, horizon, sign in product(equity + others, HORIZONS, SIGNS):
            asset = ('equity' if sym in equity else 'yield' if sym in RATES_US else
                     'metal' if sym in METALS else 'currency')
            yield Target(iso, 'forward', asset, sym, horizon=horizon, sign=sign)


TARGETS = tuple(target_iter())
assert len(set(TARGETS)) == len(TARGETS)
TARGET_ID = {t:i for i,t in enumerate(TARGETS)}
ORIGIN_0 = (('IP_USA','macro','trough'),('SPX','equity10','stabilisation'),
            ('DXY','sigma20','peak'))
ORIGIN_1 = (('IP_USA','macro','peak'),('SPX','equity10','trough'),
            ('DXY','sigma20','trough'))


def modes(iso, mode, instruments=None):
    return tuple(i for i,t in enumerate(TARGETS)
                 if t.economy==iso and t.mode==mode and (instruments is None or t.instrument in instruments))


def event_menu(iso, name):
    def keep(t):
        if t.instrument == name or (name, t.instrument) in DUPLICATES or (t.instrument, name) in DUPLICATES:
            return False
        if iso == 'GBR' and (name, t.instrument) in RESERVE_GB:
            return False
        return True
    return tuple(i for i in modes(iso,'event') if keep(TARGETS[i]))


def pair_menu(a, b):
    return tuple(TARGET_ID[Target(US,'event',fam,sym,event)]
                 for sym,fam,event in (*ORIGIN_0,*ORIGIN_1) if sym not in (a,b))


@lru_cache(None)
def forward_menu(symbols=ASSETS, state='all'):
    if state in OWN[:2]:
        # Own price average on SPX would be identical to the US market state.
        symbols = tuple(s for s in symbols if s!='SPX')
    return modes(US,'forward',symbols)


@lru_cache(None)
def descriptor():
    return {r.signal:r for r in catalogue().itertuples()}


def related(a,b):
    return a==b or (a,b) in DUPLICATES or (b,a) in DUPLICATES


def menus():
    """Yield entire, immutable families in computation priority order."""
    records = tuple(descriptor().values())
    home = [r for r in records if r.economy == US and r.origin != 'joint']
    native = [r for r in records if r.economy in PEERS]
    base = [r for r in home if r.transform=='level' and r.rule=='C08']
    ids = {r.series:r.signal for r in base}
    assert all(s in ids for s in CONFIRM) and 'IP_ALFRED' not in ids
    anchors = [r for r in home if r.series in FOCAL]
    us_e = {s:event_menu(US,s) for s in ids}
    extended = [r for r in home if r.signal != ids[r.series]]
    pbench = forward_menu(BENCH)
    pair_fwd = forward_menu(BENCH + ('NDX','DTWEXBGS') + RATES_US + METALS)
    for batch, rows in enumerate([anchors,
            [r for r in home if r.series not in FOCAL and not r.origin.startswith('c08_')],
            [r for r in home if r.origin.startswith('c08_')]],1):
        for r in rows:
            yield batch,r.signal,-1,'all',us_e[r.series]
            yield batch,r.signal,-1,'all',forward_menu()
    for r in native:
        yield 4,r.signal,-1,'all',event_menu(r.economy,r.series)
        yield 4,r.signal,-1,'all',modes(r.economy,'forward')
    for r in records:
        if r.economy=='WLD':
            yield 5,r.signal,-1,'all',event_menu('WLD',r.series)
            yield 5,r.signal,-1,'all',event_menu(US,r.series)
            yield 5,r.signal,-1,'all',forward_menu()
    for r in native:
        yield 6,r.signal,-1,'all',modes(US,'event',BENCH)
        yield 6,r.signal,-1,'all',pbench
    for anchor,batch in (('SPX',7),('DXY',8)):
        for r in records:
            if r.series.startswith('joint_'+anchor+'_'):
                yield batch,r.signal,-1,'all',event_menu(US,r.series)
                yield batch,r.signal,-1,'all',forward_menu()
    for a,b in combinations(base,2):
        if not related(a.series,b.series):
            yield 9,a.signal,b.signal,'all',pair_menu(a.series,b.series)
            yield 9,a.signal,b.signal,'all',pair_fwd
    for r,name in product(extended, CONFIRM):
        if r.series in FOCAL and not related(r.series,name):
            yield 10,r.signal,ids[name],'all',pair_menu(r.series,name)
            yield 10,r.signal,ids[name],'all',pair_fwd
    for batch,rows,symbols,states in (
            (11,anchors,ASSETS,US_STATES+OWN),
            (12,[r for r in base if r.series not in FOCAL],ASSETS,US_STATES+OWN),
            (13,[r for r in extended if r.series not in FOCAL],BENCH,US_STATES),
            (14,[r for r in records if r.origin=='joint'],BENCH,SPLIT_STATES+DRAWDOWN)):
        for r,state in product(rows,states):
            yield batch,r.signal,-1,state,forward_menu(symbols,state)
    for a,b in combinations(base,2):
        if related(a.series,b.series):
            continue
        if a.series in FOCAL or b.series in FOCAL:
            for state in US_STATES+OWN:
                yield 15,a.signal,b.signal,state,forward_menu(BENCH+RATES_US,state)
    other = [r for r in base if r.series not in FOCAL]
    for a,b in combinations(other,2):
        if not related(a.series,b.series):
            for state in SPLIT_STATES+DRAWDOWN:
                yield 16,a.signal,b.signal,state,pbench


def boundary_of(signal, confirm, state, iso, instrument=None):
    floor = START
    for key in (signal, confirm):
        if key >= 0:
            floor = max(floor,pd.Timestamp(descriptor()[key].discovery_start))
    if iso==US:
        floor=max(floor, RATES if instrument in RATES_US or state.startswith('slope_') else FIRST)
    return floor


def write_tables():
    verify()
    assert (HERE/'primary_receipt.json').is_file()
    assert not set(catalogue().economy) & set(HOLDOUT)
    assert all(t.economy not in HOLDOUT for t in TARGETS)
    pd.DataFrame([asdict(t) for t in TARGETS]).rename_axis('target').to_csv(CAL_FILE)
    sets, rows, checks = {}, [], set()
    stats = {b:dict(batch=b,family=label,cells=0,exposures=0,event=0,forward=0)
             for b,label in enumerate(LABELS,1)}
    offset = 0
    for batch,src,sec,state,menu in menus():
        assert menu and len(menu)==len(set(menu))
        iso,mode = TARGETS[menu[0]].economy,TARGETS[menu[0]].mode
        assert all(t.economy==iso and t.mode==mode for t in map(TARGETS.__getitem__,menu))
        assert sec==-1 or not related(descriptor()[src].series,descriptor()[sec].series)
        # Cross-check uniqueness even where menu ranges overlap.
        key = (min(src,sec),max(src,sec),state,iso,mode)
        assert key not in checks, key
        checks.add(key)
        menu_id = sets.setdefault(menu,len(sets))
        for w,side,side2 in product(range(4), SIGNS, SIGNS if sec>=0 else (0,)):
            rows.append((offset,batch,src,side,sec,side2,w,state,menu_id,len(menu)))
            offset+=len(menu)
            stats[batch]['cells']+=len(menu)
            stats[batch][mode]+=len(menu)
            stats[batch]['exposures']+=1
    menu_df = pd.DataFrame([(i,j,t) for menu,i in sets.items() for j,t in enumerate(menu)],
                           columns=['menu','slot','target'])
    menu_df.to_csv(MENU_FILE,index=False)
    plan = pd.DataFrame(rows,columns=['first_cell','batch','signal','side','confirm','side2',
                                      'window','state','menu','size'])
    assert plan.batch.is_monotonic_increasing and int(plan['size'].sum())==offset
    body = plan.to_csv(index=False,lineterminator='\n').encode()
    PLAN_FILE.write_bytes(gzip.compress(body,mtime=0,compresslevel=6))
    return dict(cells=offset,exposures=len(plan),targets=len(TARGETS),menus=len(sets),
                batches=list(stats.values()))


@lru_cache(None)
def grid():
    return pd.read_csv(PLAN_FILE)


@lru_cache(None)
def lookup():
    return {int(i):tuple(g.target) for i,g in pd.read_csv(MENU_FILE).groupby('menu')}


def question(cell):
    d = grid()
    i = d.first_cell.to_numpy().searchsorted(cell,side='right')-1
    r = d.iloc[i]
    assert 0<=cell-r.first_cell<r['size']
    return r,TARGETS[lookup()[r.menu][cell-r.first_cell]]


def input_hashes():
    return {file+'.csv':digest(CACHE/(file+'.csv')) for file in INPUT_FILES}


def grid_hashes():
    files = ['signals.py','folds.py','joint_inputs.py','grid.py','grid.md','common_signals.csv',
             'common_clocks.csv.gz','targets.csv','menus.csv','grid.csv.gz',
             'signals.csv','discovery_clocks.csv.gz','primary_receipt.json','manifest_b.json',
             *sorted(f.name for f in HERE.glob('*_sources.csv'))]
    return {k:digest(HERE/k) for k in files}


def freeze():
    contents = write_tables()
    save_new('grid.json',dict(**contents, input_hashes=input_hashes(), sha256=grid_hashes(),
            windows=WINDOWS, macro_start=str(FIRST.date()), rates_start=str(RATES.date()),
            period_end=str(CUT.date()), discovery=[US,*DISCOVERY], reserved=list(HOLDOUT)))
    print(contents)


def verify_grid():
    info=json.loads(GRID_FILE.read_text())
    if grid_hashes()!=info['sha256'] or input_hashes()!=info['input_hashes']:
        raise ValueError('The design or public-input hashes have changed')
    receipt=json.loads((HERE/'grid_receipt.json').read_text())
    assert receipt['sha256']['grid.json']==digest(GRID_FILE)
    for k,v in json.loads((HERE/'primary_receipt.json').read_text())['sha256'].items():
        assert digest(HERE/k)==v
    return info


if __name__ == '__main__':
    freeze()
