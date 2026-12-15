"""Fixed Cartesian key set. No price or outcome code is imported here."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
import gzip
import io
import json
import os
import sys
import subprocess
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
SEED = 20261215
CUTOFF = pd.Timestamp('2026-12-14 23:53:42+00:00')
C01 = 'c6cfd84df28b3c2a50497035727c343dff599985'
SPLITS = ('development', 'validation', 'holdout')
ARMS = ('plain', 'macro', 'trend', 'both')
HORIZONS = (5, 10, 20, 30)
BANKS = ('USD', 'EUR', 'JPY', 'GBP', 'AUD', 'CAD')
CLOCKS = ('first_hike', 'last_hike', 'first_cut', 'hawkish', 'cut_pause')
A_DRAWS, B_DRAWS, BOOT = 1000, 199, 4999
KEYS = ['asset', 'variant', 'arm', 'h', 'frequency']


def universe():
    from technicals import feeds
    fx = [k for k,v in feeds.assets().items() if v[0]=='FX G10' and k!='DXY']
    assert len(fx)==45
    return {'FX':sorted(fx+'USDCNH USDKRW USDSGD USDTWD USDINR USDMXN USDBRL USDZAR DXY'.split()),
            'Equities':'SPX NDX SX5E DAX FTSE N225 TOPIX HSI KOSPI TAIEX ASX200'.split(),
            'Rates':'US2Y US10Y US2Y10Y DE10Y JP10Y UK10Y AU10Y'.split(),
            'Commodities':'WTI COPPER GOLD_FUT'.split()}


@dataclass(frozen=True)
class Model:
    family: str
    variant: str
    k: int = 15
    gap: int = 35
    spacing: int = 30
    frequency: str = 'weekly'
    horizons: tuple = HORIZONS
    @property
    def event(self):
        return self.family in ('POLICY','POLITICAL','SHOCK')


def menu():
    v = [Model('PATH', 'path'+str(w), gap=w+30) for w in (20,60,120,250)]
    v += [Model('PATH','dtw60',gap=90), Model('CALENDAR','path60_month',gap=90),
          Model('STATE','own'), Model('STATE','cross'), Model('CALENDAR','own_month'),
          Model('STATE','M-DESK'), Model('TAIL','asymmetry')]
    for key in ('us_vintage','global_vintage','long_rates'):
        v.append(Model('MACRO',key))
        v.append(Model('MACRO',key,15,68,63,'monthly',(21,42,63)))
    for bank in BANKS:
        for clock in CLOCKS:
            v.append(Model('POLICY',bank+'_'+clock,5))
    v += [Model('POLITICAL','inauguration',5), Model('POLITICAL','tariff',5),
          Model('SHOCK','oil_jump',5)]
    v += [Model('DIVERGENCE',key,horizons=(1,)+HORIZONS)
          for key in ('equity_fx','equity_fx_krw','dollar_yield')]
    v += [Model('CORRELATION','corr20'),Model('CORRELATION','corr60'),
          Model('VOLATILITY','vix_curve'),Model('VOLATILITY','vol_move'),
          Model('POSITIONING','cot7')]
    v += [Model('CURVE','pca_'+c) for c in ('US','DE','JP')]
    v += [Model('ENSEMBLE','path_vol',gap=90)]
    v += [Model('PATH','century_path',15,15,3,'archive',(1,2,3)),
          Model('MACRO','century_macro',15,4,3,'archive',(1,2,3))]
    return v


def digest(p):
    h = sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def write_json(path, obj):
    temp = path.with_suffix('.draft')
    temp.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n')
    temp.replace(path)


def csv(df, path):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.suffix == '.gz':
        with path.open('wb') as f, gzip.GzipFile(fileobj=f,filename='',mode='wb',compresslevel=6,mtime=0) as g:
            with io.TextIOWrapper(g, encoding='utf-8', newline='') as s:
                df.to_csv(s,index=False,lineterminator='\n')
    else:
        df.to_csv(path,index=False,lineterminator='\n')


def read(path, **kw):
    return pd.read_csv(path,float_precision='round_trip',**kw)


def trial(asset,variant,arm,h,frequency):
    return f'{asset}|{variant}|{arm}|{h}|{frequency}'


def inventory():
    d = read(REPO/'technicals/a33_cost_map.csv').set_index('asset').round_trip_quote_units
    return pd.DataFrame([dict(asset=a,asset_class=c,cost_quote=d.get(a,np.nan),
                              fallback_atr=np.nan if a in d else
                              (0.04 if c=='FX' or a=='GOLD_FUT' else 0.06))
                         for c,assets in universe().items() for a in assets])


def grid():
    rows = []
    for m in menu():
        for c,assets in universe().items():
            names = assets+['@'+c]
            if m.frequency=='archive':
                names = {'Rates':['SHILLER_RATE'], 'Equities':['SHILLER_SP']}.get(c,[])
            for a in names:
                for arm in ARMS:
                    for h in m.horizons:
                        rows.append((trial(a,m.variant,arm,h,m.frequency),a,c,m.family,
                                     m.variant,arm,h,m.frequency,m.k,m.gap,m.spacing))
    f = pd.DataFrame(rows,columns=['cell','asset','asset_class','family','variant','arm',
                                     'h','frequency','k','gap','spacing'])
    assert f.cell.is_unique
    return f


def verify(directory=HERE,locked=False):
    reg = json.loads((directory/'manifest.json').read_text())
    for path,val in reg['registration'].items():
        if digest(directory/path) != val:
            raise ValueError('Frozen file changed: '+path)
    if locked:
        if digest(directory/'candidates.csv') != reg['candidates_sha256']:
            raise ValueError('Candidates changed')
    return reg


def freeze(directory=HERE):
    path = directory/'manifest.json'
    if path.exists():
        raise FileExistsError('Freeze already exists')
    f = grid()
    csv(inventory(),directory/'inventory.csv')
    csv(f,directory/'grid.csv.gz')
    files = ['definitions.md','methods_catalogue.md','political_dates.csv','inventory.csv',
             'grid.csv.gz','code/protocol.py','prior_research.csv']
    hashes = {p:digest(directory/p) for p in files}
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=REPO,text=True).strip()
    obj = dict(seed=SEED,cutoff_utc=CUTOFF.isoformat(),base_commit=git('merge-base','HEAD','origin/main'),
               c01_commit=C01, registration=hashes, total_cells=len(f),split_rows=len(f)*3,
               by_family=f.family.value_counts().to_dict(),by_class=f.asset_class.value_counts().to_dict(),
               by_frequency=f.frequency.value_counts().to_dict(),definitions_sha256=hashes['definitions.md'],
               methods_catalogue_sha256=hashes['methods_catalogue.md'],definitions_recorded_utc=utc(),
               holdout_runs=[])
    write_json(path,obj)
    print(verify(directory))


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--freeze',action='store_true')
    args = p.parse_args()
    if args.freeze:
        freeze()
    else:
        g = grid()
        print(pd.crosstab(g.family,g.frequency,margins=True))
        print(inventory().groupby('asset_class').size())
