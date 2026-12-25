"""Settlement-to-settlement point changes. Never difference raw deliveries across a switch."""
from functools import lru_cache
import json
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, END

D11_EXTRA = ['2010-04-02','2012-04-06','2012-10-29','2012-10-30',
             '2015-04-03','2016-10-10','2016-11-11']
ADDED = ['2014-03-18','2016-12-21','2021-04-02','2023-04-07','2026-04-03']
TICKS = dict(ZN=64, ZF=128, ZT=256, ZB=32, UB=32, TN=64)


@lru_cache(maxsize=None)
def yahoo(sym):
    # D11 markets.py quote(), including the exchange-local early close.
    r, = json.loads((CACHE/(sym+'.json')).read_text())['chart']['result']
    meta = r['meta']
    assert meta['symbol'] == sym+('.CBT' if sym.endswith('27') else '=F')
    t = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert(meta['exchangeTimezoneName'])
    t = t.tz_localize(None).normalize()
    data = pd.DataFrame(r['indicators']['quote'][0], index=t).loc['2008':END].dropna(subset='close')
    assert data.index.is_unique and data.index.is_monotonic_increasing
    assert data.index[-1] == pd.Timestamp(END)
    return data


def cmt():
    # D11 markets.py cmt(). Require yield dates identical to the actual futures endpoints.
    body = ZipFile(CACHE/'h15.zip').read('H15_data.xml')
    raw = body.split(b'SERIES_NAME="RIFLGFCY10_N.B"',1)[1].split(b'</kf:Series>',1)[0]
    pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', raw.decode())
    fed = pd.Series({pd.Timestamp(d):float(v) for v,d in pairs}).sort_index().loc['2008':END]
    tsy = pd.read_csv(CACHE/'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END,'10 Yr'].dropna()
    common = fed.index.intersection(tsy.index)
    assert len(common) > 200 and np.allclose(fed[common], tsy[common], atol=.01)
    return tsy.combine_first(fed)


def tick(x, n=64):
    return (x*n).round()/n


def srf(name):
    return pd.read_csv(CACHE/(name+'.csv'), parse_dates=['date'], index_col='date').loc['2008':]


def d11_nearby():
    x = yahoo('ZN').close.copy()
    days = pd.to_datetime(D11_EXTRA)
    ty = srf('TY')
    assert x.reindex(days).isna().all()
    x = x.combine_first(tick(ty.loc[days,'settle']))
    return x.reindex(x.index.union(pd.to_datetime(ADDED[:2])))


def active_history(index):
    """Dated TY front. ret1 is the log change of today's delivery from its prior settle."""
    z = srf('TY').loc[index]
    previous = z.settle*np.exp(-z.ret1)
    assert ((previous - tick(previous)).abs() < .00013).all()
    close = tick(z.settle)
    delta = close-tick(previous)
    matched = z.front.eq(z.front.shift())
    np.testing.assert_allclose(delta[matched], close.diff()[matched])
    return pd.DataFrame(dict(delta=delta, mark=close, hi=tick(z.high), lo=tick(z.low),
                             contract=z.front, source='SRF', ranges='SRF'))


def delivery(index):
    """March, June, September or December contract for the quarter of a date."""
    return pd.Series([f'{d.year}{"HMUZ"[(d.month-1)//3]}' for d in index], index=index)


def following(d):
    return delivery([d+pd.DateOffset(months=3)]).iloc[0]


def year19(y, st):
    """Two overlapping strips. Hold Yahoo through the first delivery week,
    then the already rolled Stooq leg, differencing that same leg on switch day."""
    old = y.loc['2019']
    other = st.loc['2019']
    assert old.index.equals(other.index)
    x = old.copy()
    x['source'] = 'Yahoo'
    x['contract'] = delivery(x.index)
    x['delta'] = old.close.diff()
    x.iloc[0, x.columns.get_loc('delta')] = old.close.iloc[0]-y.loc['2018-12-31','close']
    for m in [3,6,9,12]:
        days = x.index[x.index.month == m]
        np.testing.assert_allclose(old.close.loc[days[-4:]], other.close.loc[days[-4:]])
        use = days[5:]
        x.loc[use,['high','low','close']] = other.loc[use,['high','low','close']]
        x.loc[use,'source'] = 'Stooq'
        x.loc[use,'contract'] = following(days[0])
        x.loc[use,'delta'] = other.close.diff().loc[use]
    x['ranges'] = x.source
    return x.rename(columns={'close':'mark','high':'hi','low':'lo'})


def liquid(st, y):
    """OI-rolled additive strip. Recover quoted levels for the range check only.
    Differencing the adjusted series means offset estimation cannot change a return.
    """
    a = pd.read_csv(CACHE/'TYadj.csv', parse_dates=['DATE'], index_col='DATE')
    assert a.index.is_monotonic_increasing and a.index.is_unique
    delta = a.px_adj_diff.diff()
    assert (delta-tick(delta)).abs().max() < .0001
    assert (tick(delta)*a.ret_splice.dropna()).min() >= 0
    a['delta'] = tick(delta)
    a = a.drop(pd.to_datetime(['2020-01-01','2025-09-01','2026-07-03','2026-09-07']))
    assert a.index[-1] == pd.Timestamp('2026-09-25')
    a['contract'] = a.held_ticker.map(lambda t: str(2020+int(t[-1]))+t[2])
    # Take the modal additive offset per delivery on non-expiry dates.
    offset = tick(y.close.reindex(a.index)-a.px_adj_diff).where(a.index.month%3 != 0)
    adjustment = offset.groupby(a.contract).transform(lambda z: z.mode().iloc[0])
    a['mark'] = tick(a.px_adj_diff+adjustment)
    a['source'] = 'TY_adj'
    a['ranges'] = 'unavailable'
    a['hi'] = np.nan
    a['lo'] = np.nan
    for label, daily in [('Yahoo',y), ('Stooq',st)]:
        # Require the same closing quote. Prefer the liquid OHLC in delivery months.
        b = daily.reindex(a.index)
        ok = b.close.eq(a.mark) & b.high.ge(b.low)
        a.loc[ok, 'hi'] = b.high[ok]
        a.loc[ok, 'lo'] = b.low[ok]
        a.loc[ok, 'ranges'] = label
    return a


def tail(sym):
    near, mar = yahoo(sym), yahoo(sym+'H27')
    leg = near.loc['2026-09-28':'2026-11-20'].copy()
    leg['delta'] = near.close.diff().reindex(leg.index)
    leg['contract'] = '2026Z'
    leg['source'] = 'Yahoo'
    # Switch at the 20 Nov close, before the generic switches. First P&L uses
    # the prior settlement of H27. No December-March spread enters daily P&L.
    nxt = mar.loc['2026-11-23':].copy()
    assert pd.Timestamp('2026-11-20') in mar.index
    nxt['delta'] = mar.close.diff().reindex(nxt.index)
    nxt['contract'] = '2027H'
    nxt['source'] = 'Yahoo_H27'
    both = pd.concat([leg,nxt])
    both['ranges'] = both.source
    return both.rename(columns={'close':'mark','high':'hi','low':'lo'})


@lru_cache(maxsize=1)
def zn():
    y = tick(yahoo('ZN')[['high','low','close']])
    st = tick(pd.read_csv(CACHE/'stooq.csv', parse_dates=['date'], index_col='date'))
    early = d11_nearby().loc['2008-07-01':'2018'].index
    a = active_history(early)
    b = year19(y, st)
    c = liquid(st, y)
    d = tail('ZN')
    z = pd.concat([f[['source','contract','mark','delta','hi','lo','ranges']] for f in (a,b,c,d)])
    assert z.index.is_unique and z.index.is_monotonic_increasing and z.delta.notna().all()
    assert z.index[-1] == pd.Timestamp(END) and z.index.dayofweek.max() <= 4
    # The additive level's arbitrary zero cancels in every statistic, including MA distance.
    z['px'] = z.delta.cumsum()
    z['px'] += z.mark.iloc[-1] - z.px.iloc[-1]
    z['switch'] = z.contract.ne(z.contract.shift())
    same = ~z.switch
    np.testing.assert_allclose(z.delta[same], z.mark.diff()[same])
    z['high'] = z.hi+z.px-z.mark
    z['low'] = z.lo+z.px-z.mark
    z['tr'] = np.maximum(z.high,z.px.shift())-np.minimum(z.low,z.px.shift())
    z['atr'] = z.tr.rolling(20).mean()
    z['yield'] = cmt().reindex(z.index)
    for h in (5,20,60):
        z[f'prior{h}'] = z.px.diff(h)
    z['ma_dist'] = z.px-z.px.rolling(200).mean()
    return z


def other_changes(sym, calendar):
    """Secondary own-future check. Mask any unbridged delivery change.

    The main common ZN response does not require contracting the sample to
    the shortest history. Peer outcomes require complete same-delivery changes.
    """
    if sym == 'ZN':
        return zn().delta
    near = yahoo(sym).close.reindex(calendar)
    delta = near.diff()
    # 2s and 5s stop on the last business day. Long contracts stop seven
    # business days before month end. Allow extra days for feed exceptions.
    for month, dates in near.loc[:'2026-09'].groupby(calendar[calendar <= '2026-09-30'].to_period('M')):
        if month.month%3:
            continue
        days = dates.index
        first = -2 if sym in ('ZT','ZF') else -9
        if str(month) in ['2013-12','2015-09'] and sym not in ('ZT','ZF'):
            first = -13
        delta.loc[days[first:]] = np.nan
        j = calendar.searchsorted(days[-1])+1
        if sym in ('ZT','ZF') and j < len(calendar):
            delta.iloc[j] = np.nan
    if sym in ('ZT','ZF'):
        raw = srf({'ZT':'TU','ZF':'FV'}[sym])
        v = tick(raw.settle-raw.settle*np.exp(-raw.ret1), TICKS[sym])
        ix = calendar.intersection(v.loc[:'2018'].index)
        delta.loc[ix] = v.loc[ix]
    else:
        # Restore post-switch days (the generic has moved to the new contract).
        for month, dates in near.loc[:'2026-09'].groupby(calendar[calendar <= '2026-09-30'].to_period('M')):
            if month.month%3 == 0:
                ix = dates.index[-5:]
                delta.loc[ix] = near.diff().loc[ix]
    end = tail(sym)
    delta.loc[end.index.intersection(calendar)] = end.delta
    return delta
