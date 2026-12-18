"""Rebuild the Brent scan and check its dated ledger. Run python code/t03_brent.py.

Only the manually reviewed wire columns of t03_events.csv are inputs. Other
columns are recalculated from public data. Never deserialize a news archive.
"""
import argparse
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
import json
import re

import numpy as np
import pandas as pd
import requests

from common import state
from public_us import CUT, ROOT, WORK

OUT = WORK / 't03'
CACHE = OUT / 'sources'
LEDGER = Path(__file__).with_name('t03_events.csv')
MARKER = Path(__file__).with_name('t03_marker.json')
NEWS = ['day0', 'tag', 'wire_date', 'agency', 'via', 'record_utc', 'evidence',
        'source', 'corroboration']
GIT = 'https://raw.githubusercontent.com/'
FRONT = GIT + ('visheshnarayan/oil-futures-event-arbitrage/'
               '43c97aa6bea54a31456d6617f0419de20773cbbc/data/brent_futures')
TENORS = GIT + ('juanfp02/sovereign_credit_risk_in_commodity_exporting_economies/'
                '4e99601dc50c61554e2929f5da6f18022db73d33/data/oil_futures.csv')
STRIP = GIT + ('bohanzhang2024-bz/brent-nelson-siegel/'
               'ca7b200ed32531a54e51a1140492385e4a2c5462/data/raw/brent_futures.csv')
CFTC = 'https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/petroleum_lf'
HISTORY = {
    'visheshnarayan_data_brent_futures.csv': FRONT + '.csv',
    'visheshnarayan_data_brent_futures_2.csv': FRONT + '_2.csv',
    'juanfp02_data_oil_futures.csv': TENORS,
    'bohanzhang2024-bz_data_raw_brent_futures.csv': STRIP,
}
MONTHS = 'FGHJKMNQUVXZ'
NY = 'America/New_York'


def cached(key, url):
    CACHE.mkdir(exist_ok=True, parents=True)
    file = CACHE / key
    if not file.exists():
        r = requests.get(url, timeout=90, allow_redirects=False,
                         headers={'User-Agent': 'D04-public-research/1.0'})
        if r.status_code != 200:
            raise ValueError(f'{key} HTTP {r.status_code}')
        file.write_bytes(r.content)
    return file


def chart_url(sym, start='1998-01-01', end='2026-12-18'):
    a, b = (int(pd.Timestamp(t, tz='UTC').timestamp()) for t in (start, end))
    return (f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(sym)}'
            f'?period1={a}&period2={b}&interval=1d')


def chart(sym, mark=False):
    if mark:
        # First UTC hour after the NY session boundary. Ignore the new session's
        # prices, including the last live quote appended to the Dec 17 daily bar.
        key = f'dated_{sym}_1d2026-12-17_23:00.json'
        url = chart_url(sym, '2026-12-17 23:00')
    else:
        key, url = sym + '.json', chart_url(sym)
    result, = json.loads(cached(key, url).read_bytes())['chart']['result']
    meta = result['meta']
    assert (meta['symbol'], meta['exchangeName'], meta['dataGranularity']) == (sym, 'NYM', '1d')
    if mark:
        return round(100 * meta['chartPreviousClose'])
    idx = pd.to_datetime(result['timestamp'], unit='s', utc=True).tz_convert(NY)
    idx = idx.tz_localize(None).normalize()
    q = pd.Series(result['indicators']['quote'][0]['close'], index=idx).dropna()
    q = q.loc[q.index < CUT]
    assert q.index.is_unique and q.index.is_monotonic_increasing
    return (100 * q).round().astype(int)


def money(key, asof, released):
    """NYMEX futures only. Supplemental context, never used as TFF positioning."""
    raw = cached(f'petroleum_lf{key}.htm', CFTC + key + '.htm').read_text('latin-1')
    section = raw.split('BRENT LAST DAY - NEW YORK MERCANTILE EXCHANGE')[1]
    assert 'Code-06765T' in section[:180] and 'Updated ' + released in raw
    assert 'Futures Only, ' + asof in section[:320]
    row = re.search(r'(?m)^All\s*:[^:]+:([^:]+):', section).group(1)
    values = [int(v.replace(',', '')) for v in row.split()]
    assert len(values) == 11
    return values[5] - values[6]


def series():
    a, b, tenors, strip = [cached(k, u) for k, u in HISTORY.items()]
    old = pd.concat([pd.read_csv(f, thousands=',', parse_dates=['Date'], date_format='%m/%d/%Y',
                                 index_col='Date').Price for f in (a, b)]).sort_index().loc['1998':]
    old = old.mul(100).round().astype(int)
    generic = chart('BZ=F')
    splice = old.index[-1]
    assert splice == pd.Timestamp('2023-09-18') and old[splice] == generic[splice]
    px = pd.concat([old, generic[generic.index > splice]])
    assert px.index.is_unique and px.index.is_monotonic_increasing and px.gt(0).all()

    # The proxy tenor panel sometimes carries a stale or differently rolled M1.
    # Accept only exact-cent matches on the relevant front-calendar dates.
    early = pd.read_csv(tenors, index_col='date', parse_dates=['date'], date_format='%d.%m.%Y')
    early = early[['Brent_1m', 'Brent_6m']].mul(100).round()
    early.columns = ['m1', 'm6']
    early['pair'] = 'tenors'

    # ICE expiry data apply beyond the available panel of daily prices. Rank
    # through (inclusive) last trade. Require five delivery months between legs.
    df = pd.read_csv(strip, parse_dates=['query_date', 'fut_last_trade_dt()'])
    expiry = df[['fut_last_trade_dt()', 'FUT_MONTH_YR']].drop_duplicates().sort_values(
        'fut_last_trade_dt()').set_index('fut_last_trade_dt()')
    delivery = pd.to_datetime(expiry.FUT_MONTH_YR, format='%b %y').dt.to_period('M')
    assert delivery.index.is_unique and (delivery.astype(int).diff().dropna() == 1).all()
    tape = df.pivot(index='query_date', columns='fut_last_trade_dt()',
                    values='px_last(dates=#dt)').mul(100).round()
    contracts = {}
    for code in ('G', 'J', 'K', 'N'):
        sym = f'BZ{code}27.NYM'
        quotes = chart(sym)
        if code in 'GN':
            quotes.loc[CUT] = chart(sym, mark=True)
        contracts[pd.Period(f'2027-{MONTHS.index(code)+1:02}', freq='M')] = quotes
    feb = contracts[pd.Period('2027-02', freq='M')]
    assert px.iloc[-1] == feb.loc[px.index[-1]]
    px.loc[CUT] = feb.loc[CUT]
    legs = {}
    for date in px.loc['2026':].index:
        i = expiry.index.searchsorted(date, side='left')
        m1, m6 = delivery.iloc[i], delivery.iloc[i+5]
        pair = f'{m1}/{m6}'
        if date in tape.index:
            a, b = tape.loc[date, expiry.index[[i, i+5]]]
            legs[date] = (a, b, 'ICE ' + pair)
        elif m6 in contracts:
            legs[date] = (px[date], contracts[m6].get(date, np.nan), 'NYM ' + pair)
    late = pd.DataFrame.from_dict(legs, orient='index', columns=early.columns)
    curve = pd.concat([early, late]).reindex(px.index)
    curve['spread'] = (curve.m1 - curve.m6).where(curve.m1.eq(px)) / 100
    assert curve.loc['2026-08-31':'2026-09-01', 'pair'].eq('NYM 2026-11/2027-04').all()
    assert curve.at[CUT, 'pair'] == 'NYM 2027-02/2027-07'
    return px, curve, feb, tape


def scan(px, curve, frame):
    """Thresholds, highs and givebacks use exact cents and observed trading dates."""
    dates = px.index.to_series()
    prior = px.shift()
    high = prior.rolling(21).max()
    trigger = (px * 1000 >= prior * 1035) & (px > high)
    news = pd.read_csv(LEDGER, usecols=NEWS, index_col='day0', parse_dates=['day0'],
                       keep_default_na=False)
    news = news.loc[news.tag != 'unverified']
    assert news.index.is_unique and news.loc[CUT, 'tag'] == 'marker'
    assert news.agency.isin(['Reuters', 'Bloomberg', 'AFP', 'AP']).all()
    assert news.source.str.startswith('https://github.com/').all()
    assert news.wire_date.between('2000-01-01', str(CUT.date())).all()
    assert pd.to_datetime(news.wire_date).gt(dates.shift().loc[news.index]).all()
    assert pd.to_datetime(news.wire_date).le(news.index).all()
    assert trigger.reindex(news.index).eq(news.tag.ne('marker')).all()

    # Intermediaries may timestamp a rolling update. Only 14:30 NY is used for
    # the stricter comparison, following D03. Keep undated times distinct.
    times = pd.to_datetime(news.record_utc, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    limit = pd.Timedelta(hours=14, minutes=30)
    timely = times.gt(dates.shift().loc[news.index] + limit) & times.le(news.index + limit)
    news['by_cut'] = timely.astype('Int64').where(times.notna())
    d = pd.DataFrame(index=px.index)
    d['price_match'] = trigger
    d['prior'] = dates.shift()
    d['high_start'] = dates.shift(21)
    d['jump_pct'] = 100 * (px / prior - 1)
    d['vs_high_pct'] = 100 * (px / high - 1)
    d['legs_prior'], d['legs_day0'] = curve.pair.shift(), curve.pair
    d['spread_prior'], d['spread_day0'] = curve.spread.shift(), curve.spread
    d['steeper'] = np.select([d.spread_prior.isna() | d.spread_day0.isna(),
                              (d.spread_day0 > d.spread_prior) & (d.spread_prior > 0)],
                             ['unknown', 'yes'], default='no')
    for h in (1, 5, 20):
        d[f't{h}'] = dates.shift(-h)
        d[f'r{h}'] = 100 * (px.shift(-h) / px - 1)
        if h > 1:
            low = px.rolling(h).min().shift(-h)
            d[f'back_by_{h}'] = low.le(prior).where(low.notna()).astype('Int64')
            d[f'back_at_{h}'] = px.shift(-h).le(prior).where(low.notna()).astype('Int64')
    # Earliest closing retracement time for the cumulative chart. Require a full
    # 20-close window to avoid recording censored dates as no retracement.
    first = np.select([px.shift(-h).le(prior) for h in range(1, 21)], range(1, 21), default=0)
    d['first_back'] = pd.Series(first, index=px.index).where(d.t20.notna()).astype('Int64')
    d = d.loc[(trigger & (px.index.year >= 2000)) | (px.index == CUT)].copy()
    d = d.join(frame[['fx_5d_start', 'fx_5d_pct', 'fx_21d_start', 'fx_21d_pct', 'z_5d',
                      'fx_63d_pct', 'z_63d', 'mom_20_sign', 'from_high_pct', 'from_low_pct',
                      'z_21d', 'above_50', 'above_200', 'rv_ratio', 'y2_date', 'y2_5_bp',
                      'y2_21_bp']].rename(columns=lambda s: s.replace('fx_', 'pre_')))
    d = news.reindex(d.index).join(d)
    d['tag'] = d.tag.fillna('unverified')
    d.index.name = 'day0'
    hist = d.loc[d.price_match]
    assert hist.t20.le(CUT).all()
    assert hist.back_by_20.ge(hist.back_by_5).all()
    return d


def rebuild():
    """Check each derived date and recalculate the few point-in-time references."""
    px, curve, feb, tape = series()
    frame = state(px / 100, us_lag=1)
    events = scan(px, curve, frame)
    events.to_csv(OUT / 'events.csv', float_format='%.8f', date_format='%Y-%m-%d')
    assert px.index[-2] == pd.Timestamp('2026-12-16')
    window = px.iloc[-22:-1]
    fixed = feb.loc[window.index]
    assert len(window) == len(fixed) == 21
    # Compare identical delivery months across the two end-of-month rolls.
    june = tape['2026-04-30']
    may = tape['2026-03-31']
    nym = chart('BZ=F')
    marker = {
        'apr16_2015_nym_pct': round(100 * (nym['2015-04-16'] / nym['2015-04-15'] - 1), 5),
        'mar31_june_pct': round(100 * (june['2026-03-31'] / june['2026-03-30'] - 1), 5),
        'as_of': str(CUT.date()),
        'feb_close': px[CUT] / 100,
        'feb_prior': px.iloc[-2] / 100,
        'm1_high': window.max() / 100,
        'm1_date': str(window.idxmax().date()),
        'feb_high': fixed.max() / 100,
        'feb_date': str(fixed.idxmax().date()),
        'mar02_may_pct': round(100 * (may['2026-03-02'] / may['2026-02-27'] - 1), 5),
        'apr01_june_pct': round(100 * (june['2026-04-01'] / june['2026-03-31'] - 1), 5),
        'money_dec08': money('120826', 'December 08, 2026', 'December 11, 2026'),
        'money_dec14': money('121426', 'December 14, 2026', 'December 16, 2026'),
    }
    (OUT / 'marker.json').write_text(json.dumps(marker, indent=2) + '\n')


def replay():
    """No network or C12 checkout. Only derived rows and cited marker figures."""
    from t03_report import report
    OUT.mkdir(exist_ok=True, parents=True)
    (ROOT / 'charts').mkdir(exist_ok=True)
    dates = ['day0', 'prior', 'high_start', 'y2_date', 't1', 't5', 't20']
    d = pd.read_csv(LEDGER, index_col='day0', parse_dates=dates)
    marker = json.loads(MARKER.read_text())
    assert d.index.is_monotonic_increasing and d.index.is_unique and d.index[-1] == CUT
    assert marker['as_of'] == str(CUT.date()) and d.at[CUT, 'tag'] == 'marker'
    assert d.price_match.eq((d.jump_pct >= 3.5) & (d.vs_high_pct > 0)).all()
    assert d.prior.lt(d.index).all() and d.y2_date.lt(d.prior).all()
    h = d[d.price_match]
    for n in (5, 20):
        assert h.first_back.between(1, n).eq(h[f'back_by_{n}']).all()
        assert h[f'back_at_{n}'].le(h[f'back_by_{n}']).all()
    frame = d.rename(columns=lambda c: c.replace('pre_', 'fx_')).rename(columns={'prior': 'pre_date'})
    frame.attrs.update(unit='%', rate='US 2y')
    refs = {'front': FRONT + '.csv', 'front2': FRONT + '_2.csv',
            'tenors': TENORS, 'strip': STRIP,
            'nym': chart_url('BZ=F'), 'money1': CFTC + '120826.htm',
            'money2': CFTC + '121426.htm', 'feb': chart_url('BZG27.NYM', '2026-12-17 23:00'),
            'jul': chart_url('BZN27.NYM', '2026-12-17 23:00')}
    report(d, frame, marker, refs)
    print('Brent', d.tag.value_counts().to_dict(), sha256(LEDGER.read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', action='store_true', help='Regenerate tables and figure offline')
    if not parser.parse_args().replay:
        rebuild()
        for original, name in [(LEDGER, 'events.csv'), (MARKER, 'marker.json')]:
            if (OUT / name).read_bytes() != original.read_bytes():
                raise ValueError(f'Check work/t03/{name} against code/{original.name}')
    replay()
