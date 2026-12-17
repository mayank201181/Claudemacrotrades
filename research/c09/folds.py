"""Refit releases on the later common boundary of mixed-source questions."""
from functools import lru_cache
import gzip
import pandas as pd

from protocol import HERE, verify
from signals import (open_long, clocks, catalogue, calculate, regular, original_clock,
    source_inventory, leads, Signal, US, FIRST, RATES, START, CACHE, COLUMNS, empty_clock)

FOLDS = HERE / 'common_clocks.csv.gz'
REGISTER = HERE / 'common_signals.csv'


def common_joint():
    import joint_inputs
    panels = joint_inputs.read_us(CACHE)
    d, receipts = joint_inputs.build({k:x.loc[RATES:] for k,x in panels.items()})
    d.to_csv(CACHE/'joint_1976.csv',index=False,lineterminator='\n')
    path = HERE/'joint_1976_sources.csv'
    body = receipts.to_csv(index=False,lineterminator='\n').encode()
    if path.exists() and body!=path.read_bytes():
        raise ValueError('Changed joint data')
    path.write_bytes(body)
    print('Refitted to 1976',len(d))


def alternate():
    """Use the C08 baseline clock if supplied. For other rules warm up again from scratch."""
    inputs = source_inventory()
    alt_joint = dict(tuple(open_long('joint_1976').groupby('series')))
    base = catalogue()
    for floor in (FIRST, RATES):
        for name, rows in base.groupby('series',sort=False):
            r = rows.iloc[0]
            if pd.Timestamp(r.discovery_start)>=floor:
                continue
            if floor==RATES and r.economy not in (US,'WLD'):
                continue
            raw = inputs[name][2] if r.origin != 'joint' else alt_joint[name]
            data = regular(raw,floor) if raw is not None else None
            for row in rows.itertuples():
                if row.transform=='level' and row.rule=='C08' and name in leads():
                    c = original_clock(name,floor)
                else:
                    c = calculate(data,row.transform,row.rule)
                yield Signal(row.signal,name,row.economy,row.transform,row.rule,c,row.origin,floor)


def prepare_common():
    verify()
    common_joint()
    meta,allrows=[],[]
    for s in alternate():
        meta.append(s.meta())
        if len(s.clock):
            allrows.append(s.clock.assign(signal=s.id,year=s.start.year))
    meta=pd.DataFrame(meta)
    assert not meta.duplicated(['signal','discovery_start']).any()
    meta.to_csv(REGISTER,index=False)
    rows=pd.concat(allrows,ignore_index=True).astype({'direction':int,'eligible':int})
    assert not rows.duplicated(['signal','year','available']).any()
    body=rows[['signal','year',*COLUMNS]].to_csv(index=False,date_format='%Y%m%d',lineterminator='\n').encode()
    FOLDS.write_bytes(gzip.compress(body,compresslevel=6,mtime=0))
    print('Later clocks',len(meta),len(rows))


@lru_cache(1)
def supplemental():
    table = pd.read_csv(FOLDS)
    for field in ['month','available']:
        table[field]=pd.to_datetime(table[field].astype(str),format='%Y%m%d')
    table['eligible']=table.eligible.astype(bool)
    paths={k:d[COLUMNS].reset_index(drop=True) for k,d in table.groupby(['signal','year'],sort=False)}
    result={}
    for r in pd.read_csv(REGISTER).itertuples():
        start = pd.Timestamp(r.discovery_start)
        key = r.signal, start.year
        c = paths.get(key,empty_clock())
        assert len(c)==r.n
        result[key]=Signal(r.signal,r.series,r.economy,r.transform,r.rule,c,r.origin,start)
    return result


def clock_for(idx,floor):
    s=clocks()[idx]
    if floor==s.start:
        return s
    if floor < s.start or floor not in (FIRST,RATES):
        raise ValueError((idx,floor))
    return supplemental()[idx,floor.year]


if __name__=='__main__':
    prepare_common()
