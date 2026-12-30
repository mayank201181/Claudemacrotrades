"""D11 §7. Daily nearby contracts, last trade proxies and cross-source checks.

The Brent history and checks are D08's pinned 590753c module. Do not use the
D08 endpoint or a December 24 generic regular-market price for the new close.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from common import price
from markets import quote
from sources import CACHE, CODE, END, NY, OUTPUT, PINS, WORK, read_git

ROOT = WORK / 't07'
LATE = pd.Timestamp('2026-09-09')
LETTER = 'FGHJKMNQUVXZ'
INSTRUMENTS = ('HO', 'WTI', 'Brent')


def inputs():
    ROOT.mkdir(parents=True, exist_ok=True)
    for row in pd.read_csv(CODE / 't07_sources.csv').itertuples():
        url = urlsplit(row.url)
        assert url.scheme == 'https' and url.hostname == 'raw.githubusercontent.com'
        assert Path(row.file).name == row.file
        f = ROOT / row.file
        if not f.exists():
            r = requests.get(row.url, timeout=120, allow_redirects=False)
            assert r.status_code == 200, (row.file, r.status_code)
            assert sha256(r.content).hexdigest() == row.sha256
            f.write_bytes(r.content)
        assert sha256(f.read_bytes()).hexdigest() == row.sha256
    old = ROOT / 't05_inputs.py'
    old.write_bytes(read_git(PINS['d08'], 'research/d08/code/t05_inputs.py'))
    spec = spec_from_file_location('d08_inputs', old)
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    previous.ROOT = ROOT
    return previous


def ny_early():
    # EIA's spring workbook predates the historical gaps in its December copy.
    book = pd.ExcelFile(ROOT / 'PET_PRI_FUT_S1_D_2026_05.xls')
    legs, calendars = {}, {}
    for asset, sheet in [('HO', 'Data 4'), ('WTI', 'Data 1')]:
        ref = book.parse(sheet, index_col=0, header=2).loc['1998':'2006'].iloc[:, :2]
        calendars[asset] = ref.index
        v = ref.loc[:'2004'].copy()
        v.columns = [asset, asset + '2']
        assert v[asset].notna().all() and len(v.loc['2000']) == 249
        legs[asset] = v
    x = pd.concat(legs.values(), axis=1)
    assert x[['WTI', 'HO']].notna().all().all() and len(x.loc[:'1999']) == 501
    # The auxiliary HO series rolls early. Only an exact named month is usable.
    ref = pd.read_csv(ROOT / 'HO.csv', index_col=0, parse_dates=[0]).reindex(x.index)
    prompt = x.index.to_period('M') + 1
    delivery = pd.Series([str(m.year) + LETTER[m.month-1] for m in prompt], index=x.index)
    use = ref.front.eq(delivery) & (ref.settle-x.HO).abs().round(5).le(.0005)
    x.loc[use, 'HO'] = ref.settle[use].round(4)
    assert use.loc['2000':'2000-08'].sum() == 133
    assert calendars['HO'].equals(calendars['WTI'])
    return x, calendars['HO']


def ny_history():
    frames = []
    for asset, file in [('HO', 'Heatingoil(HO)'), ('WTI', 'Crudeoil')]:
        raw = pd.read_csv(ROOT / (file + '.csv'), index_col=0, usecols=[0, 1, 2, 3],
                          parse_dates=[0], date_format='%d/%m/%Y').dropna(how='all')
        assert raw.notna().all().all() and raw.index.is_unique
        # Closed-day repeated triplets. 3 Jul 2006 is stale for CL, no shared mark.
        omit = raw.diff().abs().max(axis=1).eq(0)
        assert set(raw.index[omit].strftime('%F')) <= {
            '2006-07-03', '2006-11-24', '2021-04-02', '2023-04-07', '2026-04-03'}
        v = raw.loc[~omit].iloc[:, :2].copy()
        v.columns = [asset, asset+'2']
        if asset == 'HO':
            v = (v / 100).round(4)
        delta = (v[asset] - price(asset)).abs().dropna().round(4)
        assert len(delta) > 5400 and delta.ne(0).sum() < 12
        frames.append(v)
    x = pd.concat(frames, axis=1)
    assert x.loc[x.isna().any(axis=1)].index.strftime('%F').tolist() == ['2006-07-03', '2007-01-02']
    # EIA omits the 2 Jan 2007 electronic session. A named February HO
    # settlement and positive volume corroborate the dated NYMEX close.
    day = pd.Timestamp('2007-01-02')
    assert abs(x.at[day, 'WTI'] - price('WTI').at[day]) < .001
    ref = pd.read_csv(ROOT / 'HO.csv', index_col=0, parse_dates=[0]).loc[day]
    assert ref.front == '2007G' and ref.volume > 0 and ref.settle == price('HO').at[day]
    x.at[day, 'HO'] = ref.settle
    return x.drop(index='2006-07-03')


def brent_history(d08):
    early, _ = d08.early()
    contracts, tape = d08.listed()
    hist, _ = d08.generic(contracts, tape)
    # D08 removed an identical triplet. The independent export has real volume,
    # a non-zero intraday range and exactly the same M1 on 26 September 2014.
    day = pd.Timestamp('2014-09-26')
    p = pd.read_csv(CACHE / 'Brent05.csv', index_col=0, parse_dates=[0], date_format='%m/%d/%Y')
    assert pd.notna(p.at[day, 'Vol.']) and p.at[day, 'High'] > p.at[day, 'Low']
    sr = pd.read_csv(ROOT / 'aaryan-gandhi_Brent(CO).csv', parse_dates=[0], index_col=0,
                     usecols=[0, 1, 2], date_format='%d/%m/%Y').loc[day]
    assert p.at[day, 'Price'] == sr.CO1
    hist.loc[day, ['CO1', 'CO2', 'front']] = [sr.CO1, sr.CO2, hist.at[day-pd.Timedelta(days=1), 'front']]
    panel = pd.concat([early.loc['1998':], hist.sort_index()])[['CO1', 'CO2', 'front']]
    panel.columns = ['Brent', 'Brent2', 'delivery']
    return panel, contracts


def strip():
    out = {}
    for day in ('2026-09-30', '2026-10-30', '2026-11-30'):
        data = json.loads((ROOT / f'axel_{day}.json').read_text())
        asof = pd.Timestamp(data['updated'][:10])
        assert asof <= pd.Timestamp(day)
        for name in ('WTI Crude Oil (CL)', 'Brent Crude Oil (BZ)', 'Heating Oil (HO)'):
            for contract in data['contractHistory'][name][:4]:
                key = contract['symbol']
                s = pd.Series(contract['close'], index=pd.to_datetime(contract['dates']))
                s = s[(s.index >= '2026-08-31') & (s.index < asof)].round(4 if key.startswith('HO') else 2)
                if key in out:
                    assert (s - out[key]).dropna().eq(0).all()
                out[key] = s
    for key in ('BZG27.NYM', 'BZH27.NYM', 'HOF27.NYM', 'CLG27.NYM'):
        meta, s = quote(key, NY)
        s.index = s.index.normalize()
        s = s.round(4 if key.startswith('HO') else 2)
        assert (s - out[key]).dropna().eq(0).all()
        assert s.index.is_unique and meta['symbol'] == key
        out[key] = s
    return out


def symbol(asset, month):
    code = dict(HO='HO', WTI='CL', Brent='BZ')[asset]
    return f'{code}{LETTER[month.month-1]}{month.year % 100:02d}.NYM'


def monthly(dates):
    # Use the NYMEX session calendar. CL last trade proxy is three business
    # days before the 25th, counted from the prior business day if it is shut.
    # HO expires at month-end. A switch applies to the following session.
    x = pd.DataFrame(index=dates)
    m = dates.to_period('M')
    x['HO_delivery'] = m + 1
    last = pd.Series(dates, index=dates).where(dates.day <= 25).dropna().groupby(
        lambda d: d.to_period('M')).nth(-4)
    assert len(last) == len(m.unique())
    expiry = pd.Series(last.values, index=last.index.to_period('M')).reindex(m)
    x['WTI_delivery'] = m + 1 + (dates > expiry.to_numpy()).astype(int)
    return x


def tail(contracts, us):
    data = strip()
    prices = pd.concat([price(a).loc[LATE:] for a in INSTRUMENTS], axis=1)
    assert prices.notna().all().all()
    us_months = monthly(us.index.append(prices.index)).reindex(prices.index)
    months = us_months.copy()
    months['Brent_delivery'] = contracts.iloc[contracts.index.searchsorted(prices.index)].array
    assert str(months.iloc[-1].Brent_delivery) == '2027-02'
    for a in INSTRUMENTS:
        for i in (0, 1):
            marks = pd.Series({d: data.get(symbol(a, m+i), {}).get(d, np.nan)
                               for d, m in months[a+'_delivery'].items()})
            if not i:
                # With expired contracts, some early tail prices have only the
                # contemporaneous front. Corroborate all available named values.
                assert (marks-prices[a]).dropna().eq(0).all(), (a,(marks-prices[a]).dropna().abs().nlargest())
                assert marks.loc['2026-12-22':].notna().all()
            else:
                prices[a+'2'] = marks
    prices['delivery'] = months.Brent_delivery
    return prices


def panel():
    d08 = inputs()
    early, eia_dates = ny_early()
    us = pd.concat([early, ny_history()])
    assert us.loc[:'2006'].index.equals(eia_dates)
    uk, contracts = brent_history(d08)
    last = tail(contracts, us)
    ny = pd.concat([us, last[us.columns]])
    co = pd.concat([uk, last[uk.columns]])
    # The 13 remaining SPX-open blank slots per raw series all precede
    # 2007 and fall outside the complete EIA NYMEX session calendar.
    for a in ['HO', 'WTI']:
        raw = pd.read_csv(OUTPUT / (a + '_blank.csv'), parse_dates=['date']).date
        gaps = pd.DatetimeIndex(raw).difference(ny.index).intersection(price('SPX').index)
        assert len(gaps) == 13 and gaps.max().year == 2006 and not gaps.isin(eia_dates).any()
    for p in [ny, co]:
        assert p.index.is_unique and p.index.is_monotonic_increasing and p.index[-1] == END
    assert ny[['HO', 'WTI']].notna().all().all() and co[['Brent', 'Brent2']].gt(0).all().all()
    assert np.allclose(last.loc[END, ['HO', 'WTI', 'Brent', 'Brent2']].astype(float),
                       [3.16, 80.93, 90.80, 88.22])
    ny = ny.join(monthly(ny.index))
    # Roll at the outgoing close. The next day's change compares like delivery.
    co['Brent_delivery'] = co.pop('delivery')
    for a, p in [('Brent', co), ('WTI', ny), ('HO', ny)]:
        jump = p[a+'_delivery'].astype(int).diff().dropna()
        assert jump.isin([0,1]).all(), (a,jump[~jump.isin([0,1])])
        expires = p[a+'_delivery'].ne(p[a+'_delivery'].shift(-1)) & (p.index < END)
        p[a+'_expiry'] = expires
        p[a+'_move'] = (p[a] - p[a].mask(expires, p[a+'2']).shift()).round(4)
        assert p.loc[expires, a+'2'].notna().all(), (a,p.loc[expires & p[a+'2'].isna()])
    co['prior_brent'] = co.index.to_series().shift()
    co['Brent_cum'] = co.Brent_move.cumsum()
    x = ny.join(co)
    x.index.name = 'date'
    x['Brent_move'] = x.Brent_cum.diff().round(2)
    x['synchronous'] = x.prior_brent.eq(x.index.to_series().shift())
    x['spread'] = (x.Brent - x.Brent2).round(2)
    x['Crack'] = (42*x.HO - x.WTI).round(4)
    x['Crack_move'] = (42*x.HO_move - x.WTI_move).round(4)
    for a in INSTRUMENTS:
        x[a+'_switch'] = x[a+'_delivery'].ne(x[a+'_delivery'].shift())
    return x, co


if __name__ == '__main__':
    frame, curve = panel()
    print(frame.tail().T)
    print(frame.loc['2000':].isna().sum())
