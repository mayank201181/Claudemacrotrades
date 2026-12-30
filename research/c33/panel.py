"""Translate dated news into pre-specified sessions, matched controls and states.

Daily moves are additive bp of price, or changes in yield bp. All time
arguments below are integer UTC minutes. Only normalized moves leave scratch.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from rules import ASSET, CUTOFF, DATA, DAY, MINUTE_NS, NZ, ROOT, SPLIT, WORK, minutes

CUT = CUTOFF.value // MINUTE_NS
BREAK = minutes([SPLIT])[0]
FIRST = minutes(['2005-01-01'])[0]
WEEKS = np.arange(5, 31)
OFFSETS = {'close':0, 'next':1, 'd5':5, 'd20':20, 'late':5}


def time_grid(frame):
    """Use each historical bell and publication lag in the venue's own zone."""
    def at(day, hhmm):
        local = pd.DatetimeIndex(day + pd.to_timedelta(hhmm + ':00'))
        return local.tz_localize(zone).tz_convert('UTC').as_unit('ns').asi8 // MINUTE_NS
    close = np.zeros(len(frame), dtype='i8')
    published = close.copy()
    for zone, part in frame.groupby('zone'):
        i = frame.index.get_indexer(part.index)
        close[i] = at(part.index, part.cut)
        published[i] = at(part.index + pd.to_timedelta(part.lag, unit='D'), part.pub_cut)
    if np.any(np.diff(close) <= 0) or np.any(published < close):
        raise ValueError('Bad measurement or publication order')
    # A prior move needs both observations on the record.
    return close, np.maximum.accumulate(published)


@lru_cache
def specs():
    return pd.read_csv(ROOT / 'markets.csv').set_index('market', verify_integrity=True)


def increments(df, rates=False):
    """No switch jump. A missing incoming settlement breaks the chain."""
    previous = df.close.shift() + df.prev_adjust
    dx = df.close - previous
    if not rates:
        dx = dx * 1e4 / previous.abs().replace(0, np.nan)
    gap = df.index.to_series().diff().dt.days
    return dx.where(df.segment.eq(df.segment.shift()) & gap.le(10))


def scales(dx, pub, bell, floor):
    """21 prior published movements. Omitted roll days never count as zeros."""
    ok = np.flatnonzero(np.isfinite(dx))
    values = np.abs(np.asarray(dx)[ok])
    pos = np.searchsorted(pub[ok], bell, side='left')
    prev = np.r_[0., np.cumsum(values)]
    lower = np.maximum(0, pos-21)
    x = NZ * (prev[pos]-prev[lower])/21
    age = bell - pub[ok[np.minimum(len(ok)-1, lower)]] if len(ok) else np.full_like(bell, 99*DAY)
    return np.where((pos >= 21) & (age <= 63*DAY), np.maximum(floor, x), np.nan)


def forward(dx, horizon):
    """Close 0 through close +h. Missing links invalidate the whole window."""
    return pd.Series(dx).rolling(horizon+1, min_periods=horizon+1).sum().shift(-horizon).to_numpy()


def reverse_by_half(dx, scale):
    """First crossing is measured at closes. Overshoots count once."""
    first = dx / scale
    route = np.array([forward(dx, i) / scale for i in range(1, 6)])
    crosses = route * np.sign(first) <= .5 * np.abs(first)
    ok = (np.abs(first) >= .5) & np.isfinite(route[-1])
    return np.where(ok, crosses.any(axis=0).astype(float), np.nan), np.where(
        ok & crosses.any(axis=0), np.argmax(crosses, axis=0) + 1, 0)


def nearest(distance, valid):
    score = np.where(valid & np.isfinite(distance), distance, np.inf)
    # The candidate axis is in order of increasing age. Ties choose recent days.
    idx = np.argsort(score, axis=-1, kind='stable')[..., :3]
    return idx, np.take_along_axis(score, idx, -1) < np.inf


def daily_controls(bell, scale, public, eligible):
    """Candidates are past sessions at the same weekday, selected without the response."""
    days = bell // DAY
    dates = days[:,None] - 7 * WEEKS
    candidate = np.searchsorted(days, dates).clip(0, len(days)-1)
    touched = np.zeros(len(days)+1, dtype=bool)
    touched[np.searchsorted(bell, public, side='right')] = True
    diff = np.abs(np.log(scale[:,None]/scale[candidate]))
    valid = ((days[candidate] == dates) & (diff <= np.log(2))
             & ~touched[candidate] & eligible[candidate])
    take, valid = nearest(diff, valid)
    return np.where(valid, np.take_along_axis(candidate, take, -1), -1), touched[:-1]


def fade_controls(z, touched, has_path):
    """Match the initial direction and magnitude known at the first close."""
    ctrl = np.empty((len(z), 3), dtype=int)
    buckets = np.digitize(np.abs(z), [.5, 1., 2.])
    for start in range(0, len(z), 512):
        src = np.arange(start, min(start+512, len(z)))[:,None]
        prev = np.maximum(-1, src - np.arange(26, 253))
        valid = ((prev >= 0) & (buckets[src] == buckets[prev]) & (z[src]*z[prev] > 0)
                 & ~touched[prev] & has_path[prev])
        take, good = nearest(np.abs(z[src]-z[prev]), valid)
        ctrl[src.ravel()] = np.where(good, np.take_along_axis(prev, take, -1), -1)
    return ctrl


def med3(x):
    """Row median of up to three observations, retaining missing triples."""
    w = np.sort(x, axis=-1)
    a, b, c = w[..., 0], w[..., 1], w[..., 2]
    return np.where(np.isnan(b), a, np.where(np.isnan(c), (a+b)/2, b))


def control_measures(values, controls, cost=None):
    """Return matched median, share positive, share negative, size and cost."""
    w = np.where(controls >= 0, values[controls], np.nan)
    n = np.isfinite(w).sum(axis=1)
    den = np.where(n > 0, n, np.nan)
    c = None if cost is None else med3(np.where(np.isfinite(w), cost[controls], np.nan))
    return med3(w), (w > 0).sum(axis=1)/den, (w < 0).sum(axis=1)/den, n, c


@dataclass
class Tape:
    name: str
    bell: np.ndarray
    pub: np.ndarray
    active: np.ndarray
    fresh: np.ndarray
    dx: np.ndarray
    normal: np.ndarray
    fee: np.ndarray
    ctrl: np.ndarray
    fade_ctrl: np.ndarray
    values: dict
    matched: dict
    first_half: np.ndarray
    rolling: np.ndarray
    labels: np.ndarray

    def at(self, ts):
        j = np.searchsorted(self.bell, ts, side='right')
        i = j.clip(1, len(self.bell)-1)
        good = ((j == i) & (self.bell[i-1] < ts) & (self.active[i] > ts)
                & (self.bell[i]-ts <= 7*DAY) & (ts <= CUT) & np.isfinite(self.normal[i]))
        return i, good


def tape(name, public):
    spec = specs().loc[name]
    x = pd.read_csv(WORK / f'bars/{name}.csv', index_col='date', parse_dates=True)
    if ASSET[name] == 'FX' and not (x.zone.eq('America/New_York') & x.cut.eq('17:00')).all():
        raise ValueError('Outside NY sessions')
    bell, pub = time_grid(x)
    active = bell - x.age_hours.to_numpy()*60
    fresh = x.age_hours.eq(0).to_numpy()
    dx = increments(x, rates=ASSET[name]=='rates').to_numpy()
    # At the preceding economic close use only observations actually released
    # by that time. A mark published later is an outcome, never a feature.
    normal = scales(dx, pub, np.r_[bell[0], bell[:-1]+1], spec.floor)
    fee = spec.round_trip / normal
    ctrl, touched = daily_controls(bell, normal, public, np.isfinite(dx) & fresh & np.roll(fresh, 1))
    values, matched = {}, {}
    idx = np.arange(len(x))
    for label, h in OFFSETS.items():
        end = np.minimum(len(x)-1, idx+h)
        v = forward(dx,h) / normal
        if label == 'late':
            v -= dx / normal
        ok = (fresh & np.roll(fresh, 1) & fresh[end] & (pub[end] <= CUT)
              & ~((bell < BREAK) & (pub[end] >= BREAK)))
        values[label] = np.where(ok, v, np.nan)
        # In holiday clusters 35 calendar days may cover fewer than 20
        # trading days. Never let a control path finish in the event window.
        settled = pub[np.minimum(len(pub)-1, ctrl+h)] <= bell[np.maximum(idx-1,0),None]
        matched[label] = control_measures(values[label], np.where(settled, ctrl, -1), fee)
    fade, day = reverse_by_half(dx, normal)
    ok = np.isfinite(values['d5']) & (forward(fresh.astype(float),5) == 6)
    values['fade'] = np.where(ok, fade, np.nan)
    fctrl = fade_controls(values['close'], touched, np.isfinite(values['fade']))
    w = np.where(fctrl >= 0, values['fade'][fctrl], np.nan)
    n = np.isfinite(w).sum(axis=1)
    matched['fade'] = np.nansum(w,axis=1)/np.where(n, n, np.nan)
    return Tape(name, bell, pub, active, fresh, dx, normal, fee, ctrl, fctrl, values,
                matched, day, x.roll.to_numpy(), x.index.strftime('%Y-%m-%d').to_numpy())


def observed_index(ts, published, max_days):
    idx = np.searchsorted(published, ts, side='left') - 1
    keep = (idx >= 0) & ((ts-published[idx]) <= max_days*DAY)
    return idx, keep


def positioning(name, ts):
    f = pd.read_csv(WORK/'cot.csv')
    x = f.loc[f.market.eq(name)].sort_values('release')
    if not len(x):
        return np.full(ts.shape, np.nan)
    r = x.net.shift().rolling(156, min_periods=104)
    lo, hi = r.quantile(.1), r.quantile(.9)
    value = np.where(lo.isna() | hi.eq(lo), np.nan,
                     np.where(x.net >= hi, 1., np.where(x.net <= lo, -1., 0.)))
    pos, good = observed_index(ts, minutes(x.release), 21)
    return np.where(good, value[pos], np.nan)


def stock_bond(ts):
    both = []
    for m in ('SPX','US10Y'):
        x = pd.read_csv(WORK/f'bars/{m}.csv', index_col='date', parse_dates=True)
        q = increments(x, rates=m=='US10Y')
        both.append(pd.DataFrame({m:q, m+'pub':time_grid(x)[1]}, index=x.index))
    x = pd.concat(both, axis=1, join='inner').dropna()
    r = x.SPX.rolling(63, min_periods=63).corr(-x.US10Y).to_numpy()
    i, good = observed_index(ts, x[['SPXpub','US10Ypub']].max(axis=1).to_numpy(), 10)
    return np.where(good, r[i], np.nan)


def endstamp_table(q, width, is_rate):
    """Both endpoints of the same tape, no partial H1 or crossing a gap."""
    t = q.minute.to_numpy(dtype=np.int64)
    p = q.close.to_numpy(dtype=float)
    k = 60 // width
    if width == 1:
        # Allow thin missing minute buckets only between observed endpoints.
        # Lookup uses a small dense index rather than nearest-neighbour interpolation.
        loc = np.full(t[-1]-t[0]+61, -1, dtype=np.int32)
        loc[t-t[0]] = np.arange(len(t), dtype=np.int32)
        end = loc[t-t[0]+60]
        start = np.flatnonzero(end - np.arange(len(t)) >= 45)
        end = end[start]
    else:
        start = np.flatnonzero(t[k:]-t[:-k] == 60)
        end = start + k
    move = p[end] - p[start]
    if not is_rate:
        move = 1e4 * move / np.abs(p[start])
    return t[start], move


def hour_grid(name, clocks, start_day, stop_day):
    """Only the requested UTC times. If sources overlap use one intact interval."""
    cover = pd.read_csv(DATA/'intraday_coverage.csv')
    files = cover.loc[cover.market.eq(name)].sort_values(['minutes','series'], kind='stable')
    h = np.full((stop_day-start_day, len(clocks)), np.nan)
    providers = np.zeros_like(h, dtype='int16')
    lookup = np.full(DAY, -1, dtype=int)
    lookup[clocks] = np.arange(len(clocks))
    for ix, row in files.iterrows():
        q = pd.read_parquet(WORK/'minute'/row.file)
        t, m = endstamp_table(q, int(row.minutes), ASSET.get(name)=='rates')
        j = lookup[t % DAY]
        i = t // DAY - start_day
        valid = (j >= 0) & (i >= 0) & (i < len(h))
        i, j, m = i[valid], j[valid], m[valid]
        free = providers[i,j] == 0
        h[i[free],j[free]] = m[free]
        providers[i[free], j[free]] = ix+1
    return h, providers


def hour_matches(grid, provider, scale, allowed):
    """Same weekday, UTC minute and source. Never substitute the nearest quote."""
    out = np.full((grid.size, 3), -1, dtype=np.int32)
    k = grid.shape[1]
    starts = np.flatnonzero(np.isfinite(grid.ravel()) & np.isfinite(scale.ravel()))
    for i in range(0, len(starts), 10000):
        take = starts[i:i+10000,None]
        candidate = np.maximum(-1, take - k*7*WEEKS)
        a, b = scale.ravel()[take], scale.ravel()[candidate]
        distance = np.abs(np.log(a/b))
        keep = ((candidate >= 0) & allowed.ravel()[candidate] & (distance <= np.log(2))
                & (provider.ravel()[take] == provider.ravel()[candidate]))
        chosen, valid = nearest(distance, keep)
        out[take.ravel()] = np.where(valid, np.take_along_axis(candidate, chosen, -1), -1)
    return out


def hourly(tape, ts, exact, public):
    clocks = np.unique(ts[0, exact] % DAY)
    a, b = FIRST//DAY-222, CUT//DAY+1
    grid, source = hour_grid(tape.name, clocks, a, b)
    origins = (np.arange(a,b)[:,None]*DAY + clocks)
    i, ok = tape.at(origins)
    # No continuous-future switch day. Require an observed normal scale and
    # a complete hour inside the study era, even when far from the next bell.
    ok &= ((tape.rolling[i] == 0) & (origins + 60 <= CUT)
           & ~((origins < BREAK) & (origins + 60 >= BREAK)))
    scale = np.where(ok, tape.normal[i], np.nan)
    charge = tape.fee[i].ravel()
    value = (grid/scale).ravel()
    allowed = ~np.isin(origins//DAY, public//DAY)
    ctrls = hour_matches(grid, source, scale, allowed)
    aggregate = control_measures(value, ctrls, charge)
    idx = (ts//DAY-a)*len(clocks) + np.searchsorted(clocks, ts % DAY)
    valid = np.broadcast_to(exact, ts.shape) & (idx >= 0) & (idx < len(value))
    idx = np.where(valid, idx, 0)
    return (idx, valid, value, aggregate, charge, origins.ravel(), ctrls, source.ravel())


def as_string(array, idx):
    return ['|'.join(map(str, array[row[row >= 0]])) for row in idx]
