"""Strip returns before currency conversion. Missing observations are not cash flows."""
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

import numpy as np
import pandas as pd

from scripts.freshness import is_session, prior_close, lag

from .sources import ROOT

PAIRS = dict(Japan='USDJPY', Europe='EURUSD', Korea='USDKRW', Taiwan='USDTWD',
             Canada='USDCAD', Australia='AUDUSD', Other=None)
# Use UK publication calendar for the London observation deadline, Japan for domestic trusts.
CLOCKS = {'Japan': ('XJPX', 0), 'Europe': ('XLON', 1)}
DAY = timedelta(days=1)


def deadline(calendar, delay, last, now):
    """Sessions of publisher lag. NY conversion grace ends 22:15 UTC."""
    now = now.astimezone(timezone.utc)
    boundary = now.date() + DAY * int(now.time() >= time(22, 15))
    pub = prior_close(boundary, calendar, 'daily')
    nxt = pub + DAY
    while not is_session(calendar, nxt):
        nxt += DAY
    due = pub
    for _ in range(delay):
        due = prior_close(due, calendar, 'daily')
    n = lag(calendar, last, due)
    # An early T+1 publication already satisfies the next deadline.
    for _ in range(lag(calendar,due,last)):
        nxt += DAY
        while not is_session(calendar,nxt):
            nxt += DAY
    return dict(as_of=last.isoformat(), due=due.isoformat(), stale_days=n,
                next_due_utc=datetime.combine(nxt, time(22, 15), timezone.utc).isoformat(),
                status='stale' if n else 'ok')


def etf_flow(before, after, nav, split=1):
    return (after - before * split) * nav


def mutual_flow(before, after, prev_tr, tr):
    return after - before * (tr / prev_tr)


@lru_cache(None)
def scheduled(origin, d):
    if origin == 'Europe':
        # Dublin valuations also occur on several London bank holidays.
        return is_session('XDUB', d) and is_session('XLON', d)
    return is_session('XJPX', d)


def strip(q, fund, rates, events=None):
    """An identified structural day is a new anchor. Quarantine unexplained resets."""
    events = events or {}
    d = q.index
    if 'flow' in q:
        # MUFG relay bucket: yen flows already stripped by this engine in the cloud.
        fx = rates.reindex(d)
        reason = pd.Series('', index=d)
        reason[~(fx.gt(0) & np.isfinite(fx))] = 'missing_fx'
        return (q.flow / fx).where(reason.eq('')), reason, q.flow * 1e9
    if 'shares' in q:
        flow = etf_flow(q.shares.shift(), q.shares, q.nav)
    else:
        flow = mutual_flow(q.assets.shift(), q.assets, q.tr.shift(), q.tr)
    start = (q.assets > 0) & ~(q.assets.shift() > 0)
    reason = pd.Series('', index=d)
    reason[start] = 'seed'
    if fund.get('prospective') and start.iloc[0]:
        # Observation begins mid-life. The next adjacent session is a valid first change.
        reason.iloc[0] = 'baseline'
    reason[q.assets <= 0] = 'zero_or_closure'
    # Check missing local valuation days without discarding published holiday observations.
    gaps = [b for a, b in zip(d, d[1:]) if (b-a).days > 1 and
            any(scheduled(fund['origin'], (a+pd.Timedelta(days=j)).date()) for j in range(1,(b-a).days))]
    reason.loc[gaps] = 'reanchor'
    if 'cash' in q:
        reason[q.cash > 0] = 'payout_review'
    reset = (q.nav.pct_change(fill_method=None).abs() > .4)
    reason[reset] = 'possible_split'
    for key, event in events.items():
        if key in d:
            reason.loc[key] = event
    fx = rates.reindex(d) if rates is not None else pd.Series(1., index=d)
    valid = fx.gt(0) & np.isfinite(fx)
    large = flow.abs().gt(q.assets.shift() * .25) & (flow.abs()/fx > 25e6)
    if 'order' in q:
        large &= q.shares.diff().ne(q.order.shift())
    reason[large & reason.eq('')] = 'large_review'
    reason[~valid & reason.eq('')] = 'missing_fx'
    result = (flow / fx / 1e9).where(reason.eq(''))
    if fund['bucket'] == 'global':
        table = pd.read_csv(ROOT / 'weights.csv', dtype={'id':str})
        table = table[table.id == fund['id']].copy()
        table.index = pd.to_datetime(table.first_use)
        w = table.us_weight.sort_index().reindex(d, method='ffill')
        result *= w
        reason[w.isna() & reason.eq('')] = 'weight_pending'
    return result, reason, flow


def period_totals(daily, freq='W-FRI'):
    """Only sum complete periods. Missing scheduled positions propagate."""
    grouped = daily.resample(freq)
    return grouped.sum(min_count=1).where(grouped.count().eq(grouped.size()))


def aggregate(register, frames, fx, end, calendar_start, actions=None):
    days = pd.date_range(calendar_start, end, freq='B')
    fridays = days.to_period('W-FRI').end_time.normalize()
    by_class, events = {}, {}
    for r in register:
        key = r['id']
        rate = None if r['currency']=='USD' else fx[r['currency']]
        y, reason, local = strip(frames[key], r, rate, (actions or {}).get(key, {}))
        events[key] = reason
        # A closed venue contributes no subscription. Pre-launch and quarantines are excluded.
        active = days[days >= y.index.min()]
        closed = pd.Series([not scheduled(r['origin'], d.date()) for d in active],index=active)
        s = y.reindex(active)
        s.loc[closed & ~active.isin(y.index)] = 0.
        if r['bucket'] == 'global':
            # Do not create a history of zero exposure before any documented weight.
            if y.notna().any():
                s.loc[active < y.first_valid_index()] = np.nan
            else:
                s[:] = np.nan
        by_class[key] = s.reindex(days)
    frame = pd.DataFrame(by_class, index=days)
    buckets = {}
    for origin in PAIRS:
        ids = [r['id'] for r in register if r['origin']==origin and r['bucket']=='us' and r['hedge']=='no']
        if ids:
            buckets[origin] = ids
    buckets['hedged'] = [r['id'] for r in register if r['bucket']=='us' and r['hedge']=='yes']
    buckets['global_us'] = [r['id'] for r in register if r['bucket']=='global' and r['hedge']=='no']
    buckets['total'] = [r['id'] for r in register if r['bucket']=='us' and r['hedge']=='no']
    # Strict for missing observations in a launched class. Explicitly logged event exclusions
    # remove the affected class from its entire week, not just that day's return.
    daily, weekly = {}, {}
    for name, ids in buckets.items():
        if not ids:
            continue
        subset = frame[ids]
        invalid = {}
        excluded = {}
        for k in ids:
            reason = events[k].reindex(days)
            started = (days >= frames[k].index.min())
            if name == 'global_us':
                started &= days >= frame[k].first_valid_index() if frame[k].notna().any() else False
            if reason.eq('baseline').any():
                started &= days > frames[k].index.min()
            dropped = reason.notna() & ~reason.isin(['', 'missing_fx','baseline'])
            invalid[k] = subset[k].isna() & started & ~dropped
            excluded[k] = dropped
        unavailable = pd.DataFrame(invalid).any(axis=1)
        ex_weeks = pd.DataFrame(excluded).resample('W-FRI').max()
        whole_week = ex_weeks.reindex(fridays).set_axis(days)
        daily[name] = subset.mask(whole_week).sum(axis=1,min_count=1).mask(unavailable)
        ws = subset.resample('W-FRI').sum(min_count=1)
        ws = ws.mask(pd.DataFrame(excluded).resample('W-FRI').max())
        weekly[name] = ws.sum(axis=1,min_count=1).mask(unavailable.resample('W-FRI').max())
    daily, weekly = pd.DataFrame(daily), pd.DataFrame(weekly)
    # A partial launch week and an incomplete final calendar week cannot be signals.
    return daily, weekly.loc[(weekly.index <= end) & (weekly.index - pd.Timedelta(days=4) >= calendar_start)], events, frame
