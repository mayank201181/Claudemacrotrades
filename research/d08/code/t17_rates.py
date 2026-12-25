"""Topic 17. FOMC calendar, named federal funds contracts and daily meeting steps.

Dated prices follow D06 t04_pricing.py, c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9,
with the C12 accrued-rate strip. Board implementation dates follow D03 t7_rates.py,
fec9c1401242a424afb595fbbfead5579ceaf48c. No realized size enters a price.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

from lxml import html
import numpy as np
import pandas as pd
import requests

import common  # inserts pinned C12 into the import path
import rates
from sources import CACHE, CODE, END, WORK, read_git

DIR = WORK / 't17'
DAY = pd.Timedelta('1d')
JAN = pd.Timestamp('2027-01-27')
C03 = '9d8052a742960f610468e3fbab950ae261984177'
CANCELLED = pd.Timestamp('2020-03-18')


def acquire():
    """Keep historical archives immutable. Live web pages roll. Verify their extracts."""
    DIR.mkdir(parents=True, exist_ok=True)
    for r in pd.read_csv(CODE / 't17_sources.csv').itertuples():
        dest = DIR / r.file
        assert dest.parent == DIR and r.url.startswith('https://')
        domain = urlsplit(r.url).hostname
        assert domain in {'www.federalreserve.gov', 'raw.githubusercontent.com',
                          'codeload.github.com', 'query1.finance.yahoo.com'}
        if r.file == 'c03.csv':
            dest.write_bytes(read_git(C03, 'research/c03/events.csv'))
        elif not dest.exists():
            # Yahoo intraday history eventually expires. Retain the dated strip.
            if (domain == 'query1.finance.yahoo.com' and r.file.endswith('_1h.json')
                    and (CODE / 't17_live.csv').exists() and (CODE / 't17_targets.csv').exists()):
                continue
            response = requests.get(r.url, timeout=120, allow_redirects=False,
                                    headers={'User-Agent': 'D08-public-research/1.0'})
            response.raise_for_status()
            assert response.status_code == 200
            dest.write_bytes(response.content)
        if domain in {'raw.githubusercontent.com', 'codeload.github.com'}:
            assert sha256(dest.read_bytes()).hexdigest() == r.sha256, r.file


def decision_date(year, label):
    label = label.replace(' (cancelled)', '')
    month = re.findall('[A-Za-z]+', label)[-1][:3]
    day = re.findall(r'\d+', label)[-1]
    return pd.Timestamp(f'{month} {day} {year}')


def calendar():
    dates = []
    for year in range(1994, 2021):
        doc = html.parse(str(DIR / f'fed{year}.htm'))
        for el in doc.xpath('//h5[contains(.," Meeting - ")]'):
            label = el.text_content().split(' Meeting')[0]
            if 'unscheduled' in label or (year == 2003 and label == 'September 15'):
                continue  # pre-meeting discussion, decision on the 16th per USMPD
            dates.append(decision_date(year, label))
    doc = html.parse(str(DIR / 'fomccalendars.htm'))
    for el in doc.xpath('//div[contains(@class,"fomc-meeting__date")]'):
        year = int(el.xpath('preceding::h4[1]')[0].text_content().strip()[:4])
        label = el.getprevious().text_content() + ' ' + el.text_content()
        if 2021 <= year <= JAN.year and '(' not in label:
            dates.append(decision_date(year, label))
    dates = pd.DatetimeIndex(sorted(dates))
    assert dates.is_unique and dates.to_period('M').is_unique and CANCELLED in dates
    assert (dates.to_series().groupby(dates.year).size() == 8).all() and len(dates) == 34 * 8
    us = pd.read_parquet(DIR / 'fedmonetary.parquet', columns=['Date', 'Unscheduled'])
    assert set(us.loc[us.Unscheduled == 0, 'Date']) == set(dates[dates <= '2026-07-29']) - {CANCELLED}
    assert dates[dates > END][0] == JAN and dates[dates > END][1] == pd.Timestamp('2027-03-17')
    return dates


def decisions():
    levels = []
    for name in ['openmarket_archive.htm', 'openmarket.htm']:
        doc = html.parse(str(DIR / name))
        for table in doc.xpath('//table'):
            year = int(table.xpath('preceding::h4[1]')[0].text_content().strip())
            if not 1990 <= year <= END.year:
                continue
            for row in table.xpath('.//tbody/tr'):
                label, up, down, level = [c.text_content().strip() for c in row.xpath('td|th')]
                effective = pd.Timestamp(f"{label.rstrip('*')} {year}")
                when = effective - DAY if year >= 2015 else effective
                upper = round(float(level.split('-')[-1]) * 100)
                bp = int(up) if up.isdigit() and int(up) else -int(down.split('-')[0])
                levels.append((when, effective, upper, bp))
    actions = pd.DataFrame(levels, columns=['date', 'effective', 'target_bp', 'move_bp'])
    actions = actions.set_index('date', verify_integrity=True).sort_index().loc[:END]
    assert actions.target_bp.diff().iloc[1:].eq(actions.move_bp.iloc[1:]).all()
    return actions


def symbol(month):
    return f"ZQ{'FGHJKMNQUVXZ'[month.month - 1]}{month.year % 100:02}"


def effr():
    with ZipFile(CACHE / 'h15.zip') as f:
        body = f.read('H15_data.xml')
    raw = body.split(b'SERIES_NAME="RIFSPFF_N.B"', 1)[1].split(b'</kf:Series>', 1)[0]
    pairs = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', raw)
    return pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in pairs}).sort_index().loc[:END]


def market():
    """Dated closes and a separate observed-volume flag in the early sample."""
    close, vol = {}, {}
    with ZipFile(DIR / 'pyfedwatch.zip') as z:
        for path in sorted(z.namelist()):
            if '/contracts/' not in path or not path.endswith('.xlsx'):
                continue
            sym = Path(path).stem
            bars = pd.read_excel(BytesIO(z.read(path)), index_col='Date')
            assert bars.index.is_unique and bars.Symbol.eq(sym).all()
            close[sym] = bars.Close
            vol[sym] = bars.Volume
    prices = pd.DataFrame(close).sort_index().loc['1992-01-01':'2023-09-15']
    trades = pd.DataFrame(vol).sort_index().reindex(prices.index)
    assert trades.loc[:'2000'].max().max() == 0
    src = {k: 'pyfedwatch' for k in prices.index}
    # ZQ.c exchange data are UTC bars. Use a one-calendar-day availability lag.
    chain = [pd.read_parquet(DIR / f'ZQ.c.{i}.parquet') for i in range(3)]
    bridge = {}
    for i, df in enumerate(chain):
        for r in df.loc['2023-09-18':'2024-08-23'].itertuples():
            k = r.Index
            if k.weekday() < 5 and r.volume > 0:
                bridge.setdefault(k, {})[symbol(k.to_period('M') + i)] = r.close
                src[k] = 'ZQ.c'
    later = pd.read_parquet(DIR / 'zq_bars.parquet')
    later = later.pivot(index='session_end_date', columns='delivery', values='px')
    later.index = pd.to_datetime(later.index)
    later = later.loc['2024-08-26':'2026-07-29']
    later.columns = [symbol(pd.Period(m, freq='M')) for m in later.columns]
    src.update({k: 'aistatcharts' for k in later.index})
    all_px = pd.concat([prices, pd.DataFrame(bridge).T, later], verify_integrity=True).sort_index()
    return all_px, src, trades


def archive():
    fw = pd.read_csv(DIR / 'fwstay.csv', parse_dates=['meeting_date', 'us_trade_date'])
    fw = fw[(fw.us_trade_date > '2026-07-29') & (fw.us_trade_date < fw.meeting_date)]
    fw = fw[(fw.meeting_date - fw.us_trade_date).dt.days <= 39]
    fw = fw[fw.time_basis.isin(['settlement_export', 'page_asof'])]
    return fw.set_index(['meeting_date', 'us_trade_date'], verify_integrity=True).sort_index()


def fw_step(row, target_upper):
    # Some October snapshots carried September's old target. Read the distribution
    # against the already announced Board target, never the later decision.
    mass = json.loads(row.aggregated_ranges)
    scale = {'page_asof': 1, 'settlement_export': 100}[row.time_basis]
    weights = {int(k.split('-')[1]) - target_upper: scale * v for k, v in mass.items()}
    assert abs(sum(weights.values()) - 100) < .05
    bp = sum(d * p / 100 for d, p in weights.items())
    pct = sum(p for d, p in weights.items() if d > 0)
    stale = int(row.current_target.split('-')[1]) != target_upper
    return bp, pct, stale


def legs(mtg, busy, k):
    """Prefer a clean adjacent month and the lower expansion factor."""
    m = mtg.to_period('M')
    before = m - 1 not in busy and m - 1 >= k.to_period('M')
    after = m + 1 not in busy
    d, remaining = mtg.day, mtg.days_in_month - mtg.day
    if after and d >= 4 and (not before or d >= remaining):
        return 'post', [symbol(m), symbol(m + 1)]
    if before and remaining >= 4:
        return 'pre', [symbol(m - 1), symbol(m)]
    assert remaining >= 4
    return ('MTD' if k.to_period('M') == m else 'base'), [symbol(m)]


def step(kind, k, mtg, implied, known, target):
    d, days = mtg.day, mtg.days_in_month
    if kind in ('pre', 'post'):
        return 100 * (implied[1] - implied[0]) * days / (d if kind == 'post' else days - d)
    if kind == 'MTD':
        inputs = dict(ZQ=pd.Series(implied, index=[k]), ff=known, Fed=target)
        return rates.fed_strip(inputs, k, mtg)['priced_bp']
    old = target.loc[:k] if mtg.year < 2008 else known.loc[:k - DAY]
    assert kind == 'base' and k < mtg.replace(day=1)
    return 100 * (implied[0] - old.iat[-1]) * days / (days - d)


def live():
    """Use only the last completed 16:00–17:00 NY trading hour, no rolling metadata."""
    dest = CODE / 't17_live.csv'
    paths = [DIR / f'ZQ{month}27.CBT_1h.json' for month in 'FG']
    if all(p.exists() for p in paths):
        ticks, volumes = [], []
        stamp = pd.Timestamp('2026-12-21 21:00:00Z')
        for p in paths:
            chart, = json.loads(p.read_text())['chart']['result']
            assert chart['meta']['symbol'] == p.name.split('_')[0]
            df = pd.DataFrame(chart['indicators']['quote'][0],
                              index=pd.to_datetime(chart['timestamp'], unit='s', utc=True))
            assert df.at[stamp, 'volume'] > 0
            ticks.append(round(df.at[stamp, 'close'], 4))
            volumes.append(int(df.at[stamp, 'volume']))
        values = {s: pd.Series([100 - v], index=[END]) for s, v in zip(['ZQF27', 'ZQG27'], ticks)}
        step_bp = rates.future_strip(values, END, 'Fed', JAN)['priced_bp']
        pd.DataFrame([dict(close=END, first_hour_utc=stamp, meeting=JAN,
                          jan_close=ticks[0], feb_close=ticks[1], jan_volume=volumes[0],
                          feb_volume=volumes[1], feb_minus_jan_rate_bp=100 * (ticks[0] - ticks[1]),
                          priced_bp=step_bp, binary_pct=step_bp * 4)]).to_csv(dest, index=False,
                                                                            float_format='%.10g')
    x = pd.read_csv(dest).iloc[0]
    assert pd.Timestamp(x.close) == END and pd.Timestamp(x.meeting) == JAN
    assert np.isclose((x.jan_close - x.feb_close) * 100, x.feb_minus_jan_rate_bp)
    assert min(x.jan_volume, x.feb_volume) > 0
    assert np.isclose(x.feb_minus_jan_rate_bp * 31 / 27, x.priced_bp)
    assert np.isclose(x.priced_bp * 4, x.binary_pct)
    return x


def pricing(schedule, target):
    """Daily signed bp for each scheduled meeting. Only target levels already public."""
    px, src, vol = market()
    known, fw = effr(), archive()
    busy = set(schedule.to_period('M'))
    rows = []
    for mtg in schedule[schedule <= END]:
        start = mtg - pd.DateOffset(months=1) - 8 * DAY
        timeline = px.loc[start:mtg - DAY].index
        for k in timeline:
            name = src[k]
            available = k + int(name == 'ZQ.c') * DAY
            if available >= mtg:
                continue
            method, syms = legs(mtg, busy, k)
            q = [px.at[k, s] for s in syms]
            if not np.isfinite(q).all():
                continue
            traded = np.nan
            if name == 'pyfedwatch':
                traded = int(all(vol.at[k, s] > 0 for s in syms))
            bp = round(step(method, k, mtg, 100 - np.asarray(q), known, target), 8)
            rows.append((mtg, k, available, name, method, '+'.join(syms), traded, bp,
                         np.clip(4 * bp, 0, 100), False))
        if mtg in fw.index.levels[0]:
            for k, row in fw.loc[mtg].loc[start:mtg - DAY].iterrows():
                bp, pct, stale = fw_step(row, round(target.loc[:k].iat[-1] * 100))
                rows.append((mtg, k, k, 'FedWatch', row.time_basis, '', np.nan, bp, pct, stale))
    cols = ['event', 'quote', 'available', 'source', 'method', 'contracts', 'positive_vol',
            'priced_bp', 'hike_pct', 'stale_target']
    x = pd.DataFrame(rows, columns=cols).sort_values(['event', 'available'])
    assert not x.duplicated(['event', 'available']).any()
    # For same-method intervals isolate the futures quote change. Remove the
    # mechanical change to the base when a new overnight fixing becomes known.
    x['market_delta_bp'] = x.groupby('event').priced_bp.diff()
    same = x.method == x.groupby('event').method.shift()
    x.loc[~same, 'market_delta_bp'] = np.nan
    for mtg, group in x.loc[x.method.isin(['MTD', 'base'])].groupby('event'):
        quotes = px.loc[group.quote, symbol(mtg)]
        delta = -100 * quotes.diff() * mtg.days_in_month / (mtg.days_in_month - mtg.day)
        selection = group.index[same.loc[group.index]]
        x.loc[selection, 'market_delta_bp'] = delta.loc[group.loc[selection, 'quote']].values
    x['market_delta_bp'] = x.market_delta_bp.round(8)
    # Alternate base anchored to the old target through 2007, last published
    # effective rate thereafter. Keep last four days of monthly leverage out.
    x['base_check_bp'] = np.nan
    for i, r in x.iterrows():
        if r.source == 'FedWatch':
            x.at[i, 'base_check_bp'] = r.priced_bp
        elif r.quote < r.event.replace(day=1):
            d = r.event.days_in_month
            m = r.event.to_period('M')
            if d - r.event.day >= 4:
                q, factor = px.at[r.quote, symbol(m)], d / (d - r.event.day)
            else:
                assert m + 1 not in busy
                q, factor = px.at[r.quote, symbol(m + 1)], 1.
            base = target.loc[:r.quote].iat[-1] if r.event.year < 2008 else known.loc[:r.quote - DAY].iat[-1]
            x.at[i, 'base_check_bp'] = round((100 - q - base) * 100 * factor, 8)
    return x, front(px)


def front(px):
    """Front-contract *price* state only. The meeting screen never uses this splice."""
    old = pd.Series({d: px.at[d, symbol(d)] for d in px.index
                     if d <= pd.Timestamp('2023-09-15')}).dropna()
    data, = json.loads((DIR / 'nearby.json').read_text())['chart']['result']
    dates = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    new = pd.Series(data['indicators']['quote'][0]['close'],
                    index=dates.tz_localize(None).normalize()).dropna().round(4)
    new = new.loc['2023-09-18':'2026-12-18']
    x = pd.concat([old, new], verify_integrity=True).sort_index()
    path = DIR / 'ZQZ26.CBT_1h.json'
    if path.exists():
        q, = json.loads(path.read_text())['chart']['result']
        assert q['meta']['symbol'] == 'ZQZ26.CBT'
        t = pd.Timestamp('2026-12-21 21:00:00Z')
        bar = pd.DataFrame(q['indicators']['quote'][0],
                           index=pd.to_datetime(q['timestamp'], unit='s', utc=True)).loc[t]
        assert bar.volume > 0
        x.loc[END] = round(bar.close, 4)
    else:
        # Reference survives after Yahoo rolls this hour off its archive.
        t = pd.read_csv(CODE / 't17_targets.csv')
        x.loc[END] = t.loc[t.asset == 'ZQ', 'level'].drop_duplicates().item()
    assert x.index.is_unique and x.index.max() == END and x.between(85, 101).all()
    return x


def meetings(schedule, actions, prices):
    """All scheduled dates first, delivery joined after pricing, cancellation left open."""
    cuts = prices.event - pd.DateOffset(months=1)
    initial = prices.loc[prices.available <= cuts].groupby('event').tail(1)
    x = initial.set_index('event', verify_integrity=True).sort_index()
    assert x.index.equals(schedule[schedule <= END])
    x.index.name = 'event'
    x['cutoff'] = x.index - pd.DateOffset(months=1)
    x['lag_days'] = (x.cutoff - x.available).dt.days
    assert x.lag_days.between(0, 4).all()
    assert (x.index.to_series().shift().dropna() < x.available.iloc[1:]).all()
    x['over80'] = x.hike_pct.ge(80)
    x['bucket'] = np.select([x.over80 & (x.priced_bp <= 25), x.over80],
                            ['20–25 bp', 'Over 25 bp'], default='Below screen')
    x['modal_bp'] = np.floor(x.priced_bp / 25 + .5) * 25
    x['modal_pct'] = 100 - 4 * abs(x.priced_bp - x.modal_bp)
    x['specific80'] = x.modal_bp.gt(0) & x.modal_pct.ge(80)
    x['base80'] = x.base_check_bp.ge(20).where(x.source.ne('FedWatch'), x.over80)
    assert x.base_check_bp.notna().all()
    last = prices.groupby('event').tail(1).set_index('event')
    x['last_quote'] = last.quote
    x['last_bp'] = last.priced_bp.where((last.index - last.available).dt.days <= 4)
    x['reprice_bp'] = x.last_bp - x.priced_bp
    for label, bound in [('30d', prices.event - 30 * DAY),
                         ('twin', cuts - DAY)]:
        alt = prices.loc[prices.available <= bound].groupby('event').tail(1).set_index('event')
        x['quote_' + label] = alt.quote
        x['p_' + label] = alt.hike_pct
    # Intermeeting decisions are separate. Do not discard a path because of intervening news.
    emergency = actions.loc[~actions.index.isin(schedule)]
    x['intermeeting'] = [', '.join(f'{d:%Y-%m-%d} {r.move_bp:+} bp'
                                   for d, r in emergency.loc[k + DAY:t - DAY].iterrows())
                         for k, t in zip(x.available, x.index)]
    x['actual_bp'] = actions.move_bp.reindex(x.index).fillna(0)
    x.loc[CANCELLED, ['actual_bp', 'last_bp', 'last_quote', 'reprice_bp']] = [np.nan, np.nan, pd.NaT, np.nan]
    x['hiked'] = x.actual_bp.gt(0).astype(float).where(x.actual_bp.notna())
    x['hit_size'] = x.actual_bp.eq(x.modal_bp).astype(float).where(x.actual_bp.notna())
    assert x.over80.sum() == x.loc[x.over80, 'hiked'].count()
    assert x.loc[x.over80, 'last_bp'].notna().all()
    assert x.loc['2026-10-28', 'stale_target'] and x.loc['2026-10-28', 'hike_pct'] < 80
    return x
