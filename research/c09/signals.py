"""Monthly point-in-time transformations. This module sees predictors, never outcomes."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import gzip
import hashlib
import json

import numpy as np
import pandas as pd

from calendars import CACHE, CUT, DAY, START, days, leads, rng
from protocol import HERE, REF, WORK, verify

PARTITION = json.loads((HERE / 'manifest_b.json').read_text())
DISCOVERY = tuple(s for s, v in PARTITION['economies'].items() if v['sample'] == 'DISCOVERY')
HOLDOUT = tuple(s for s, v in PARTITION['economies'].items() if v['sample'] == 'HOLDOUT')
US = 'USA'
FIRST = pd.Timestamp('1970-01-01')
RATES = pd.Timestamp('1976-01-01')
WINDOWS = ((30, 180, 5), (30, 270, 7), (60, 365, 7), (90, 450, 7))
TRANSFORMS = ('level', 'd3', 'd6', 'd12', 'diffusion', 'z36', 'slope')
RULES = ('C08', 'BB4', 'BB6', 'BB9', 'mean')
FOCAL = ('PMI_USA', 'curve2', 'IP_USA')
COLUMNS = ['month', 'available', 'direction', 'eligible']
YIELDS = {'T10Y1YM':'curve1', 'T10Y2YM':'curve2', 'T10Y3MM':'curve3m', 'T30Y5YM':'curve5s30s',
          'BAA10YM':'baa', 'FII5':'real5', 'FII10':'real10'}
ISM = {'PMI_USA', 'ORDERS_USA', 'EMPLOYMENT_USA', 'PRODUCTION_USA', 'INVENTORIES_USA',
       'SUPPLIERS_USA', 'ORDERS_HISTORY_USA', 'EMPLOYMENT_HISTORY_USA', 'PMI_FF_USA',
       'ISM_PRICES_USA'}
ARCHIVE = WORK / 'discovery'
CATALOG = HERE / 'signals.csv'
CLOCKS = HERE / 'discovery_clocks.csv.gz'


@dataclass
class Signal:
    id: int
    name: str
    iso: str
    transform: str
    rule: str
    clock: pd.DataFrame
    origin: str
    start: pd.Timestamp

    @property
    def base(self):
        return self.transform == 'level' and self.rule == 'C08'

    def meta(self):
        c = self.clock
        return dict(signal=self.id, series=self.name, economy=self.iso, transform=self.transform,
                    rule=self.rule, origin=self.origin, discovery_start=self.start.date(),
                    n=len(c), verified=int(c.eligible.sum()), up=int((c.direction == 1).sum()),
                    down=int((c.direction == -1).sum()),
                    first=c.available.iloc[0].date() if len(c) else '',
                    last=c.available.iloc[-1].date() if len(c) else '',
                    clock_sha256=hashlib.sha256(clock_body(c)).hexdigest())


def clock_body(c):
    return c[COLUMNS].astype({'eligible': int, 'direction': int}).to_csv(
        index=False, lineterminator='\n').encode()


def is_rate(name):
    return (name in YIELDS.values() or name in ('hy_oas', 'ig_oas')
            or ('joint_' in name and any(leg in name for leg in ('_US2Y_', '_US10Y_'))))


def boundary(name, iso):
    if iso == US:
        return RATES if is_rate(name) else FIRST
    return START


def open_long(filename):
    return pd.read_csv(CACHE / (filename + '.csv'), parse_dates=['date', 'available'],
                       float_precision='round_trip')


def curves():
    raw, clocks = (pd.read_csv(CACHE / (name+'.csv'), index_col='date', parse_dates=['date'],
                                float_precision='round_trip') for name in ('yields', 'yields_available'))
    assert raw.index.equals(clocks.index) and raw.columns.equals(clocks.columns)
    for key in raw:
        if key not in YIELDS and not key.startswith('curve_'):
            continue
        x = pd.DataFrame({'date': raw.index + pd.offsets.MonthEnd(0),
                          'value': raw[key] * (-1 if key == 'BAA10YM' else 1),
                          'available': pd.to_datetime(clocks[key]), 'eligible': 0}).dropna()
        if key in ('T10Y2YM', 'T10Y3MM', 'BAA10YM'):
            x['eligible'] = 1
        yield YIELDS.get(key, key), x.reset_index(drop=True)


def raw_series(allowed):
    for source in ['usmacro', 'usmacro_extra', 'oecd', 'bci']:
        frame = open_long(source)
        for name, x in frame.groupby('series'):
            iso = US if source.startswith('usmacro') else name.split('_')[-1]
            if iso not in allowed or name in ('IP_AUS', 'IP_NZL', 'IP_CHE', 'IP_ALFRED'):
                continue
            yield name, iso, source, x
    for name, x in curves():
        iso = name[-3:] if name.startswith('curve_') else US
        if iso in allowed:
            yield name, iso, 'yields', x


def regular(x, start=START, end=CUT):
    """No fill. Leave a hole as soon as any contributing month is missing."""
    x = x.loc[x.date.between(start, end) & x.available.between(start, end)].copy()
    x = x.loc[x.date.dt.to_period('M') < (end + DAY).to_period('M')]
    if x.empty:
        return pd.DataFrame(columns=['value','available','eligible'])
    x = x.sort_values('date')
    x.index = x.date.dt.to_period('M').dt.start_time
    assert x.index.is_unique and x.date.le(x.available).all()
    return x[['value','available','eligible']].reindex(pd.date_range(x.index.min(), x.index.max(), freq='MS'))


def transform(value, method):
    """Return transformed values and length of the backward dependency (in months)."""
    if method == 'level':
        return value, 1
    if method in ('d3', 'd6', 'd12'):
        k = int(method[1:])
        return value.diff(k).where(value.rolling(k+1).count() == k+1), k+1
    if method == 'diffusion':
        d = value.diff()
        return 100 * (d > 0).astype(float).where(d.notna()).rolling(6).mean(), 7
    if method == 'z36':
        prior = value.shift().rolling(36)
        sd = prior.std()
        return (value - prior.mean()) / sd.where(sd > 1e-12), 37
    if method == 'slope':
        return value.rolling(3).mean().diff(), 4
    raise KeyError(method)


def turns(value, rule):
    """Signal is recorded only at the confirmation print. Flat paths give zero."""
    if rule in ('mean', '50'):
        threshold = value.shift().rolling(36).mean() if rule == 'mean' else 50.
        gap = (value - threshold).round(10)
        prev = gap.shift()
        side = ((gap.gt(0) & prev.le(0)).astype(int) - (gap.lt(0) & prev.ge(0)).astype(int))
        return side, gap.notna() & prev.notna(), 38 if rule == 'mean' else 2
    sm = value.rolling(3).mean().round(10)
    if rule == 'C08':
        a = sm.shift(2)
        other = pd.concat([sm.shift(k) for k in (0,1,3,4)], axis=1)
        return ((a < other.min(axis=1, skipna=False)).astype(int) -
                (a > other.max(axis=1, skipna=False)).astype(int)), sm.rolling(5).count().eq(5), 7
    flank = int(rule[2:])
    length = 2*flank + 1
    v = sm.to_numpy()
    ok = sm.rolling(length).count().eq(length)
    side = pd.Series(0, index=value.index, dtype=int)
    last, previous, earlier = None, -10000, {}
    for t in np.flatnonzero(ok):
        if t == 0 or not ok.iat[t-1]:
            last, previous, earlier = None, -10000, {}
        a = v[t-length+1:t+1]
        if a.argmin() == flank and np.any(a[flank+1:] > a[flank]):
            kind = 1
        elif a.argmax() == flank and np.any(a[flank+1:] < a[flank]):
            kind = -1
        else:
            continue
        if kind == last or t - previous < flank or t - earlier.get(kind, -10000) < max(2*flank, 15):
            continue
        side.iat[t] = kind
        last, previous, earlier[kind] = kind, t, t
    return side, ok, length+2


def empty_clock():
    return pd.DataFrame({'month': pd.DatetimeIndex([]), 'available': pd.DatetimeIndex([]),
                         'direction': np.array([], np.int8), 'eligible': np.array([], bool)})


def calculate(frame, method, rule, end=CUT):
    if frame.empty:
        return empty_clock()
    value, k = transform(frame.value, method)
    side, ok, m = turns(value, rule)
    length = k + m - 1
    release = pd.Series(days(frame.available), index=frame.index).where(frame.available.notna())
    latest = release.rolling(length).max()
    valid = ok & latest.notna()
    availability = pd.to_datetime(latest.fillna(0).astype('int64'), unit='D').where(valid)
    valid &= (availability <= end) & (availability <= frame.index + pd.offsets.MonthEnd() + 125*DAY)
    c = pd.DataFrame({'month': frame.index, 'available': availability, 'direction': side,
                      'eligible': frame.eligible.rolling(length).min().eq(1)})
    c = c[valid].drop_duplicates('available', keep='last').sort_values('available')
    c = c[COLUMNS].reset_index(drop=True)
    assert c.available.is_unique
    return c


def original_clock(name, start, end=CUT):
    x = leads()[name]
    # All seven reference months must be on this side of the sample boundary.
    valid = x.available.between(start, end) & (x.month >= start + pd.DateOffset(months=6))
    return x.loc[valid, COLUMNS].reset_index(drop=True)


def source_inventory():
    raw = {}
    for name, iso, source, data in raw_series({US, *DISCOVERY}):
        assert name not in raw
        raw[name] = (iso, source, data)
    base = pd.read_csv(REF / 'lead_coverage.csv')
    for entry in base.itertuples():
        if entry.economy in (US, *DISCOVERY):
            if entry.series in raw:
                assert raw[entry.series][0] == entry.economy
            else:
                raw[entry.series] = (entry.economy, 'c08_' + entry.origin, None)
    return raw


def variants(name, raw):
    yield 'level', 'C08'
    if raw is None or name.startswith('joint_'):
        return
    for method in TRANSFORMS:
        for rule in RULES:
            if (method, rule) != ('level', 'C08'):
                yield method, rule
        if method == 'diffusion' or (method == 'level' and name in ISM):
            yield method, '50'


def generate():
    inventory = source_inventory()
    idx = 0
    for name, (iso, origin, raw) in sorted(inventory.items()):
        start = boundary(name, iso)
        frame = regular(raw, start) if raw is not None else None
        for method, rule in variants(name, raw):
            if (method, rule) == ('level', 'C08') and name in leads():
                c = original_clock(name, start)
            else:
                c = calculate(frame, method, rule)
            yield Signal(idx, name, iso, method, rule, c, origin, start)
            idx += 1
    for name, data in open_long('joint').groupby('series'):
        start = boundary(name, US)
        c = calculate(regular(data, start), 'level', 'C08')
        yield Signal(idx, name, US, 'level', 'C08', c, 'joint', start)
        idx += 1


def prepare():
    verify()
    assert (HERE / 'primary_receipt.json').is_file()
    ARCHIVE.mkdir(exist_ok=True, parents=True)
    records, clocks = [], []
    for signal in generate():
        assert signal.iso not in HOLDOUT
        records.append(signal.meta())
        if len(signal.clock):
            clocks.append(signal.clock.assign(signal=signal.id))
    meta = pd.DataFrame(records)
    assert not meta.duplicated(['series', 'economy', 'transform', 'rule']).any()
    assert len(meta[meta.origin == 'joint']) == 672
    meta.to_csv(CATALOG, index=False)
    rows = pd.concat(clocks, ignore_index=True).astype({'direction':int,'eligible':int})
    # Dated direction codes only. Store dates compactly, retaining all neutral releases.
    rows = rows[['signal','month','available','direction','eligible']]
    body = rows.to_csv(index=False, date_format='%Y%m%d', lineterminator='\n').encode()
    CLOCKS.write_bytes(gzip.compress(body, compresslevel=6, mtime=0))
    print('Signal clocks', len(rows), 'ledger bytes', CLOCKS.stat().st_size)
    print(meta.groupby('origin').agg(series=('series','nunique'), signals=('signal','size'), slots=('n','sum')))


@lru_cache(1)
def catalogue():
    return pd.read_csv(CATALOG, keep_default_na=False).set_index('signal', drop=False)


@lru_cache(1)
def clocks():
    x = pd.read_csv(CLOCKS)
    for field in ['month','available']:
        x[field] = pd.to_datetime(x[field].astype(str), format='%Y%m%d')
    x['eligible'] = x.eligible.astype(bool)
    paths = {k: q[COLUMNS].reset_index(drop=True) for k,q in x.groupby('signal', sort=False)}
    result = {}
    for r in catalogue().itertuples():
        c = paths.get(r.signal, empty_clock())
        assert r.n == len(c)
        result[r.signal] = Signal(r.signal, r.series, r.economy, r.transform, r.rule, c, r.origin,
                                  pd.Timestamp(r.discovery_start))
    return result


if __name__ == '__main__':
    prepare()
