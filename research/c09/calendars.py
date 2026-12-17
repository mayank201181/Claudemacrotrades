"""Use the pinned C08 support code once. Persist date masks, never price histories."""
from __future__ import annotations

import base64
from functools import lru_cache
import gzip
import hashlib
import json
import sys
import zipfile

import numpy as np
import pandas as pd

from protocol import HERE, REF, WORK, verify

sys.path.insert(0, str(REF))
import panel
import policy
import turning

CACHE = WORK / 'inputs'
PACK = HERE / 'c08_support.json.gz'
DAY = pd.Timedelta(days=1)
START, CUT = pd.Timestamp('1900-01-01'), pd.Timestamp('2026-12-16')
AXIS = pd.date_range(START, CUT)
N_BLOCKS = 1 + (CUT - START).days // 270
MASK_FIELDS = ('candidates', 'alarm_support')
TKEY = ['series', *panel.KEY]


def rng(*parts):
    data = '|'.join(str(x) for x in (20261217, 'C09', *parts)).encode()
    return np.random.default_rng(int.from_bytes(hashlib.sha256(data).digest()[:8], 'little'))


def days(dates):
    return pd.DatetimeIndex(dates).to_numpy(dtype='datetime64[D]').astype('i8')


def blocks(dates):
    result = (days(dates) - days([START])[0]) // 270
    assert np.all((result >= 0) & (result < N_BLOCKS))
    return result


@lru_cache(None)
def market(name):
    x = pd.read_csv(CACHE / (name + '.csv'), index_col='date', parse_dates=['date'],
                    low_memory=False, float_precision='round_trip')
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x.loc[:CUT]


@lru_cache(None)
def phases(iso):
    p = pd.read_csv(REF / 'phase_changes.csv.gz', keep_default_na=False, parse_dates=['date'])
    p = p[p.economy == iso].set_index('date').phase
    assert p.index.is_unique and p.index.is_monotonic_increasing and p.index[0] == START
    return p.reindex(AXIS, method='ffill')


@lru_cache(None)
def phase_codes(iso):
    phase = phases(iso).shift(fill_value='')
    return pd.factorize(phase, sort=True)[0].astype(np.int16), sorted(set(phase))


def phase(iso, dates):
    return phases(iso).reindex(pd.DatetimeIndex(dates) - DAY, fill_value='').to_numpy(dtype=str)


@lru_cache(None)
def leads():
    d = pd.read_csv(REF / 'lead_calendar.csv.gz', parse_dates=['month', 'available'])
    assert not d.duplicated(['series', 'available']).any()
    assert not d.duplicated(['series', 'month']).any()
    assert d.available.max() <= CUT
    d['usable'] = True
    d['eligible'] = d.eligible.astype(bool)
    return {s: x.sort_values('available').reset_index(drop=True) for s, x in d.groupby('series')}


@lru_cache(None)
def original():
    with zipfile.ZipFile(REF / 'C08_tables.zip') as z:
        return pd.read_csv(z.open('turning_point_table.csv'), low_memory=False)


@lru_cache(None)
def events():
    return {k: g for k, g in panel.read_all().groupby(panel.KEY)}


def event_frame(key):
    return events().get(tuple(key), panel.read_all().iloc[:0])


@lru_cache(None)
def policy_calendar():
    moves = pd.read_csv(REF / 'policy_moves.csv', parse_dates=['date','published','effective'],
                        keep_default_na=False)
    pieces = []
    for (_, _), group in moves.groupby(['economy', 'segment']):
        opening = group.loc[group.clock == 'open', 'date'].item()
        closing = group.loc[group.clock == 'close', 'date'].item()
        d = group[group.move != 0].sort_values('date')
        pieces.append(policy.get_phase(d, opening, closing))
    return pd.concat(pieces, ignore_index=True)


def pack_mask(values):
    v = np.asarray(values, dtype=bool)
    assert len(v) == len(AXIS)
    return base64.b64encode(np.packbits(v).tobytes()).decode()


def unpack_mask(string):
    data = np.frombuffer(base64.b64decode(string), dtype=np.uint8)
    return np.unpackbits(data, count=len(AXIS)).astype(bool)


def build_support():
    """C08 stage adapters replace only file readers. All event support is C08 code."""
    macro = pd.read_csv(REF / 'macro_dates.csv.gz', parse_dates=['date', 'known', 'available'])
    lookup = pd.read_csv(REF / 'macro_map.csv').set_index('series')
    macro['freq'] = macro.series.map(lookup.freq)
    macro['economy'] = macro.series.map(lookup.economy)
    support = macro[macro.known.notna()].copy()
    assert (len(support), support.eligible.sum()) == (28951, 14150)
    assert not macro.freq.isna().any()
    assert panel.CALENDAR.equals(AXIS)
    panel.cycle = phases
    panel.policy = turning.policy = policy_calendar
    panel.macro = turning.macro = lambda: macro
    panel.macro_windows = turning.macro_windows = lambda: support
    panel.wide = turning.wide = lambda name: market({'markets': 'cash', 'fx': 'fx'}[name])
    masks, routes = {}, {}

    def store(values):
        packed = pack_mask(values)
        sha = hashlib.sha256(packed.encode()).hexdigest()
        masks[sha] = packed
        return sha

    keys = sorted(set(original()[panel.KEY].itertuples(index=False, name=None)))
    for key in keys:
        for strict in [False, True]:
            ix, states = turning.candidates(key, strict)
            assert ix.is_unique and ix.is_monotonic_increasing and ix.isin(AXIS).all()
            assert np.array_equal(states, phase(key[0], ix))
            mask = turning.support_alarm(key, strict)
            assert mask.index.equals(AXIS)
            routes[route(key, strict)] = [store(AXIS.isin(ix)), store(mask.values)]
    bundle = {'origin': str(START.date()), 'cut': str(CUT.date()), 'fields': MASK_FIELDS,
              'routes': routes, 'masks': masks}
    data = json.dumps(bundle, separators=(',', ':'), sort_keys=True).encode()
    PACK.write_bytes(gzip.compress(data, mtime=0))
    print(len(keys), 'targets,', len(masks), 'date masks,', PACK.stat().st_size, 'bytes')


def route(key, strict):
    return '|'.join([*key, str(int(strict))])


@lru_cache(None)
def bundle():
    d = json.loads(gzip.decompress(PACK.read_bytes()))
    assert all(hashlib.sha256(s.encode()).hexdigest() == k for k, s in d['masks'].items())
    return d


@lru_cache(80)
def support(key, strict=False):
    d = bundle()
    a, b = d['routes'][route(key, strict)]
    ix = AXIS[unpack_mask(d['masks'][a])]
    mask = pd.Series(unpack_mask(d['masks'][b]), index=AXIS)
    return ix, phase(key[0], ix), mask


if __name__ == '__main__':
    verify()
    build_support()
