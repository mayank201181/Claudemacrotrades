"""Time ordering, holiday compression, trailing exposures and attribution.

All timestamps are local session labels. A forward row is keyed by the
largest absolute source shock since the last target close. A return never
rolls to the next date merely because its first mark is missing.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from definitions import (ASIA_SOURCES, BANK, COMMODITY, EAST, FX, GRID, INDEX, NY_SOURCES,
                         PROXY_RATE, RATES, STATES, WEST, floor)
from public import AS_OF, NY_CUT, BARS, read
from news import flags

DAY = pd.Timedelta(days=1)
HOURS = {'BRENT', 'COPPER', 'GOLD', 'DXY'}
INDICATIVE = {'KRW', 'INR', 'TWD', 'IDR', 'MYR', 'PHP'}
SHORT = {'JGB_F', 'US2_F', 'BUND_F'}


@lru_cache(None)
def tape(name, kind='daily'):
    return read(name, kind)


def exists(name, kind):
    return (BARS / kind / (name + '.csv')).exists()


def move(a, b, name):
    """Differences in yield bp or continuously compounded price bp."""
    if name in RATES:
        return b - a
    with np.errstate(invalid='ignore', divide='ignore'):
        return (np.log(b) - np.log(a)) * (-1e4 if name in PROXY_RATE else 1e4)


def normal(x, minimum):
    """Exactly the preceding 21 observations, no partial window and no centred scale."""
    return x.abs().shift().rolling(21, min_periods=21).mean().mul(1.2533).clip(lower=minimum)


def slope(x, y):
    """OLS slope with an intercept over the *previous* 250 completed joint sessions.

    Missing outcomes never enter the training window. Refuse a beta spanning
    more than 550 calendar days, e.g. on resumption after a history gap.
    """
    pairs = pd.DataFrame({'x': x, 'y': y}).dropna()
    if pairs.empty:
        return pd.Series(np.nan, index=x.index)
    a = pairs.x.rolling(250)
    v = a.var()
    b = a.cov(pairs.y) / v.where(v > 1e-12)
    start = pd.Series(pairs.index, index=pairs.index).shift(249)
    # searchsorted(left) excludes the current outcome even when it is available.
    k = pairs.index.searchsorted(x.index, side='left') - 1
    before = b.to_numpy()[k]
    age = (x.index - start.to_numpy()[k]).days
    return pd.Series(before, index=x.index).where((k >= 249) & (age <= 550))


def prior(series, days, max_age=7):
    pos = series.index.searchsorted(days, side='left') - 1
    ok = (pos >= 0) & ((days - series.index[pos]).days <= max_age)
    return pd.Series(series.to_numpy()[pos], index=days).where(ok)


@lru_cache(None)
def states():
    """Data on date d are not eligible for a regime until a later date."""
    s = pd.DataFrame(index=GRID)
    for market in ['VIX', 'MOVE']:
        if not exists(market, 'daily'):
            s[market.lower()] = np.nan
            continue
        level = tape(market).close.dropna()
        med = level.shift().rolling(250).median()
        side = level.ge(med).astype(float).where(med.notna())
        s[market.lower()] = prior(side, GRID)
    px = pd.concat([tape('SPX').close, tape('US10Y').close], axis=1, keys=['equity', 'rate']).dropna()
    rho = np.log(px.equity).diff().rolling(60).corr(-px.rate.diff())
    s['corr'] = prior((rho > 0).astype(float).where(rho.notna()), GRID)
    return s


def session_values(x, symbol, open_col='open', close_col='close'):
    a = x[open_col]
    if 'usable' in x:
        a = a.where(x.usable == 1)
    return move(a, x[close_col], symbol)


def daily_change(symbol, x):
    change = move(x.close.shift(), x.close, symbol)
    if 'roll' in x:
        # A switch is allowed to retain the incoming intraday leg only.
        change = change.where(x['roll'].eq(0), move(x.open, x.close, symbol))
    return change.where(x.index.to_series().diff().dt.days <= 14)


@lru_cache(None)
def source(symbol, mode='NY'):
    """Standardize the actual clock being tested, not a broader day."""
    if mode == 'CC':
        x = tape(symbol)
        change = daily_change(symbol, x)
    elif mode == 'Asia':
        x = tape(symbol, 'asia' if symbol in FX else 'daily')
        change = session_values(x, symbol)
    elif symbol in HOURS:
        x = tape(symbol, 'futures' if mode == 'future' else 'west')
        change = session_values(x, symbol, 'eight')
    else:
        x = tape(symbol, 'ny' if symbol == 'VIX' else 'daily')
        change = session_values(x, symbol)
    d = pd.DataFrame({'move': change, 'level': x.close})
    d = d.loc[(d.index.weekday < 5) & (d.index <= (AS_OF if mode == 'Asia' else NY_CUT))].copy()
    d['sigma'] = normal(d.move, floor(symbol))
    d['z'] = d.move / d.sigma
    d['big'] = d.z.abs().ge(2)
    # For continuous CFDs without leg identifiers, a full close-to-close
    # return can contain a switch. Use only subsequent within-NY moves.
    if symbol in {'US2_F', 'BRENT', 'COPPER'} or mode == 'future':
        d['increment'] = d.move
    else:
        d['increment'] = daily_change(symbol, x).reindex(d.index)
    return d


@lru_cache(None)
def target(symbol, kind):
    x = tape(symbol, kind)
    out = pd.DataFrame(index=x.index)
    out['open'] = x.open.where(x.usable == 1) if 'usable' in x else x.open
    out['close'] = x.close
    out['base'] = x.close.shift()
    out['move'] = daily_change(symbol, x)
    minimum = 35. if (kind, symbol) == ('kl','IDR') else floor(symbol)
    out['sigma'] = normal(out.move, minimum)
    if symbol in ('JP10Y', 'AU10Y'):
        # Delayed assessments enter the target scale only after release.
        out['sigma'] = out.sigma.shift(2 if symbol == 'JP10Y' else 10)
    # Special, non-observable overnight links are not zeros.
    if 'roll' in x:
        out.loc[x['roll'].ne(0), ['base', 'open']] = np.nan
    if symbol in BANK and kind != 'fix':
        out = out.join(flags(symbol, x.index))
    return out


def compress(s, dates, reverse=False):
    """Exactly one row per receiving session, including holidays.

    The largest |z| is the event and the date cluster. The sum of session z's
    in the same closure is the combined predictor. Keep all component dates
    in the exported holiday ledger. Unknown intervening z's invalidate a sum.
    """
    pos = dates.searchsorted(s.index, side='left' if reverse else 'right')
    n = (pos < len(dates)).sum()
    if not n:
        return pd.DataFrame()
    s = s.iloc[:n]
    pos = pos[:n]
    first = np.r_[0, np.flatnonzero(np.diff(pos)) + 1]
    last = np.r_[first[1:], len(pos)] - 1
    z = s.z.to_numpy()
    anchor = first.copy()
    for i in np.flatnonzero(first != last):
        group = np.nan_to_num(np.abs(z[first[i]:last[i]+1]), nan=-1.)
        anchor[i] += np.argmax(group)
    t = dates.take(pos[first])
    result = pd.DataFrame(dict(event=s.index[anchor], first=s.index[first], last=s.index[last],
                               source_end=last, target_pos=pos[first], legs=last-first+1,
                               x=np.add.reduceat(z, first), shock=z[anchor], source_sigma=s.sigma.to_numpy()[last],
                               shocks=np.add.reduceat(s.big.to_numpy(int), first)), index=t)
    result['holiday'] = np.busday_count(s.index[anchor].to_numpy('datetime64[D]'),
                                        t.to_numpy('datetime64[D]')) > (0 if reverse else 1)
    result['holiday'] |= result.legs.gt(1)
    # Treat a stale end or trading halt as missing rather than a giant gap.
    return result.loc[(t - result['first']).dt.days <= 14].copy()


def lagged_state(d):
    e = pd.DatetimeIndex(d.event)
    d['date_id'] = GRID.get_indexer(e)
    if (d.date_id < 0).any() or not e.is_unique:
        raise ValueError('A pair must have at most one vote per source date')
    for col, x in states().items():
        d[col] = x.reindex(e).to_numpy()
    return d


def as_array(x):
    return np.asarray(x, dtype=float)


def source_path(d, s, future_day):
    """Increment through last NY close strictly before each local close.

    Count missing increments explicitly. No same-date American close can
    help decide whether an Asian market caught up earlier that day.
    """
    a = d.source_end.to_numpy()
    b = s.index.searchsorted(future_day, side='left') - 1
    valid = (b >= a) & future_day.notna() & ((future_day - s.index[b]).days <= 5)
    # A truncated source is not a multi-day flat. Allow the ordinary weekend
    # after a Friday and the Asian Friday immediately after the data cutoff.
    after = (future_day > s.index[-1] + pd.offsets.BDay(1))
    valid &= ~after
    cumulative = s.increment.fillna(0).cumsum().to_numpy()
    holes = s.increment.isna().cumsum().to_numpy()
    result = (cumulative[b] - cumulative[a]) / d.source_sigma.to_numpy()
    return np.where(valid & (holes[b] == holes[a]), result, np.nan)


def attach_gap(d):
    """Classify using facts available at the first print."""
    diff = d.pred - d.gap
    d['side'] = np.sign(d.pred)
    d['residual'] = -diff
    d['aim'] = np.sign(diff)
    d['large'] = diff.abs().ge(1) & d.pred.abs().ge(.25)
    d['under'] = d.large & (d.side * diff > 0)
    d['over'] = d.large & (d.side * diff < 0)
    d['broken'] = d.pred.abs().ge(.25) & (d.gap * d.side <= .25 * d.pred.abs())
    d['opposite'] = d.broken & (d.gap * d.side < 0)
    return d


def attribution(d, s, y):
    """First sign-crossing on alternating Asia/NY checkpoints.

    The first mover is revalued in target units via the original beta.
    Missing checkpoints censor a first crossing. Zero = still open at +5,
    1 = first crossed on a target print, 2 = first crossed on a source print.
    """
    width = d.residual.abs().to_numpy()
    aim = as_array(d.aim)
    tc = aim * as_array(d.day)
    complete = np.isfinite(tc + width)
    who = np.where(complete & (tc >= width), 1., 0.)
    step = np.where(who == 1, 0., np.nan)
    d['hit0'] = np.where(complete, who == 1, np.nan)
    dates = pd.Series(y.index, index=y.index)
    done = tc.copy()
    src_done = np.zeros(len(d))
    target_at_hit = np.where(who == 1, tc, np.nan)
    source_at_hit = np.where(who == 1, 0., np.nan)
    for k in range(1, 6):
        end = pd.DatetimeIndex(dates.shift(-k).reindex(d.index))
        src = source_path(d, s, end)
        latest = -aim * as_array(d.beta) * src
        complete &= np.isfinite(latest)
        hit = (who == 0) & complete & (done + latest >= width)
        who[hit], step[hit] = 2., k - .5
        source_at_hit[hit], target_at_hit[hit] = latest[hit], done[hit]
        v = y.close.shift(-k).reindex(d.index)
        done = aim * as_array(move(d['mark'], v, d.attrs['target']) / d.sigma)
        if d.attrs['target'] == 'JGB_F':
            roll = tape('JGB_F')['roll'].rolling(k).sum().shift(-k).reindex(d.index)
            done[~roll.eq(0).to_numpy()] = np.nan
        complete &= np.isfinite(done)
        hit = (who == 0) & complete & (done + latest >= width)
        who[hit], step[hit] = 1., k
        source_at_hit[hit], target_at_hit[hit] = latest[hit], done[hit]
        src_done = latest
    d['first_cross'] = np.where((who != 0) | complete, who, np.nan)
    d['when'] = step
    d['source5'] = src
    # For intraday-only leader paths pay each separate entry and exit.
    d['source_rounds'] = 1
    if d.attrs['source'] in {'US2_F','BRENT','COPPER'} and d.attrs['mode'] == 'NY':
        stops = s.index.searchsorted(end, side='left') - 1
        d['source_rounds'] = (stops - d.source_end).where(end.notna())
        d['source5'] = d.source5.where(d.source_rounds > 0)
    d['target_part'] = done
    d['source_part'] = src_done
    d['target_at_hit'] = target_at_hit
    d['source_at_hit'] = source_at_hit
    return d


def east_panel(src, dst, mode='NY', kind='daily'):
    s, y = source(src, mode), target(dst, kind)
    d = compress(s, y.index)
    if d.empty:
        return d
    d.attrs.update(source=src, target=dst, mode=mode, kind=kind)
    q = y.reindex(d.index)
    d['sigma'] = q.sigma
    # For liquid FX the unit is a 17 NY day ending strictly before the
    # last source session. No part of the current shock inflates its divisor.
    if kind == 'asia' and dst != 'THB':
        fx = tape(dst)
        sig = normal(daily_change(dst, fx), floor(dst))
        d['sigma'] = sig.reindex(d['first']).to_numpy()
    threshold = d.sigma.shift().rolling(63, min_periods=42).median()
    d['vol'] = d.sigma.ge(threshold).astype(float).where(threshold.notna())
    d['total'] = q.move / d.sigma
    # Weekly RBA estimates and next-day MoF publications can describe
    # outcomes only. Fit their orientations with a release embargo.
    d['beta'] = slope(d.x, d.total)
    if dst in ('JP10Y', 'AU10Y'):
        d['beta'] = d.beta.shift(2 if dst == 'JP10Y' else 10)
    d['pred'] = d.x * d.beta
    d['mark'] = q.open
    d['gap'] = move(q.base, q.open, dst) / d.sigma
    d['day'] = move(q.open, q.close, dst) / d.sigma
    d['known'] = q['known'] if 'known' in q else -1
    d['news'] = q['news'] if 'news' in q else -1
    d['ny17'] = np.nan
    if kind == 'asia' and dst != 'THB':
        ny = tape(dst).close.reindex(d['last']).to_numpy()
        d['ny17'] = move(q.base, ny, dst) / d.sigma
    dates = pd.Series(y.index, index=y.index)
    for k in [1, 4, 5]:
        end = y.close.shift(-k).reindex(d.index)
        at = dates.shift(-k).reindex(d.index)
        # Guard roll windows in JGB sensitivity and right-censor halts.
        ok = ((at - d.index).dt.days <= 14 + k)
        if dst in SHORT:
            rolls = tape(dst)['roll']
            ok &= rolls.rolling(k).sum().shift(-k).reindex(d.index).eq(0)
        d['end' + str(k)] = at.where(ok)
        d['next' + str(k)] = (move(q.close, end, dst) / d.sigma).where(ok)
    d['after'] = d.day + d.next4
    d['after5'] = d.day + d.next5
    d = lagged_state(attach_gap(d))
    if mode == 'NY' and kind == 'asia' and src in ('SPX', 'DXY', 'GOLD', 'BRENT', 'COPPER'):
        # Secondary simultaneous mark. Only like-for-like 08 and 17 Singapore.
        same = tape(src, 'asia').reindex(d.index)
        d['sync'] = session_values(same, src) / d.source_sigma
        d['sync_part'] = -d.aim * d.beta * d['sync']
    if not d.gap.notna().any():
        return d
    return attribution(d, s, y)


def west_window(src, dst, region, kind='main'):
    """No response starts before the source close, including in British summer time."""
    start = 'later' if src in ('CNH', 'JPY') else 'late' if src == 'HSI' else 'open'
    if dst == 'US10Y' and region == 'EU':
        x = tape(dst, 'europe')
        a, b = start, 'close'
    elif (dst in ('SPX', 'US10Y')) and region == 'NY':
        x, a, b = tape(dst), 'open', 'close'
    else:
        x = tape(dst, 'futures' if kind == 'future' else 'west')
        nine = 'ny' if dst == 'BUND_F' else 'nine'
        a, b = (start, nine) if region == 'EU' else (nine, 'close')
    w = session_values(x, dst, a, b)
    if dst == 'BUND_F':
        w = w.where(x['roll'].eq(0), x[a+'_chain'])
    return w, normal(w, floor(dst))


def west_panel(src, dst, region, kind='main'):
    x = source(src, 'Asia')
    response, sigma = west_window(src, dst, region, kind)
    d = compress(x, response.index, reverse=True)
    if d.empty:
        return d
    d.attrs.update(source=src, target=dst, mode=region, kind=kind)
    d['sigma'] = sigma.reindex(d.index)
    threshold = d.sigma.shift().rolling(63, min_periods=42).median()
    d['vol'] = d.sigma.ge(threshold).astype(float).where(threshold.notna())
    d['session'] = response.reindex(d.index) / d.sigma
    d['beta'] = slope(d.x, d.session)
    d['pred'] = d.x * d.beta
    d['side'] = np.sign(d.pred)
    return lagged_state(d)


def east_kind(dst):
    if dst in INDICATIVE:
        if exists(dst, 'onshore'):
            return 'onshore'
        return 'regional' if exists(dst, 'regional') else 'local'
    return 'asia' if dst in FX else 'daily'


def east_specs():
    for src in NY_SOURCES + ['US2_F']:
        # No unobserved US2Y opening mark. The par-yield day and the
        # timed Treasury future are independently identified sensitivities.
        mode = 'CC' if src == 'US2Y' else 'NY'
        for dst in EAST + ['JGB_F']:
            kind = east_kind(dst)
            proxy = (src in ('US2_F', 'BRENT', 'COPPER') or dst == 'JGB_F')
            lane = ('local' if kind == 'local' else 'regional' if kind == 'regional' else
                    'par' if src == 'US2Y' else 'proxy' if proxy else 'direct')
            yield src, dst, mode, kind, lane
            if dst in INDEX and exists(dst, 'hour'):
                yield src, dst, mode, 'hour', 'hour'
            if exists(dst, 'kl'):
                yield src, dst, mode, 'kl', 'kl'
            if kind in ('onshore', 'regional'):
                yield src, dst, mode, 'local', 'local'
    # Independent daily-close read. Includes all 10 sources (US2Y above)
    # and never gets pooled with the shock inside NY hours.
    for src in NY_SOURCES[1:]:
        for dst in EAST:
            yield src, dst, 'CC', east_kind(dst), 'daily'
    for src in ['BRENT', 'COPPER', 'GOLD']:
        for dst in EAST:
            yield src, dst, 'future', east_kind(dst), 'future'


def west_specs():
    for src in ASIA_SOURCES[:-1] + ['JGB_F']:
        for dst in ['BUND_F', *WEST[1:]]:
            for region in ['EU', 'NY']:
                proxy = src == 'JGB_F' or dst in ('BUND_F', 'COPPER') or (dst == 'SPX' and region == 'EU')
                yield src, dst, region, 'main', 'proxy' if proxy else 'direct'
                if dst == 'COPPER':
                    yield src, dst, region, 'future', 'future'
