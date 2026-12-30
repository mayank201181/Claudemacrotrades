"""Local event-day tags. The retrospective calendar never selects a forecast."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import subprocess

import numpy as np
import pandas as pd

from definitions import BANK
from public import AS_OF, INPUTS, REPO, ROOT, get
from research.c14 import calendar_events, meetings_sources

# C20 inputs.py and krin.py. The Investing mirror uses a fixed UTC-4 clock.
FF = ('https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/'
      '708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv')
INVEST = ('https://api.github.com/repos/omarbesbes/Economic-Calendar-Scraper-Investing.com/'
          'contents/complete_direct_js_scraper_139237_events_20250816_174328.csv'
          '?ref=6e6b463ef1b3db163203d3d8ea08e0676de7f8ff')
WEILAND = ('https://raw.githubusercontent.com/henryrweiland/Central-Bank-Meeting-Dates/'
           '944e8194ca42e0a3026c7fafffef737976799d22/individual_central_banks/{}_meeting_dates.csv')
SCOPE = (r'(?i)\b(?:CPI|GDP|PMI|consumer price\w*|industrial production|retail sales|'
         r'exports|trade balance|balance of trade|employment change|unemployment rate|'
         r'inflation rate|interest rate decision|policy rate|cash rate|monetary policy statement|'
         r'loan prime rate|BOJ outlook report|BOJ policy rate|rate statement|Tankan)\b')
ZONES = dict(JP='Asia/Tokyo', AU='Australia/Sydney', KR='Asia/Seoul', CN='Asia/Shanghai',
             TW='Asia/Taipei', HK='Asia/Hong_Kong', IN='Asia/Kolkata', ID='Asia/Jakarta',
             PH='Asia/Manila', MY='Asia/Kuala_Lumpur', TH='Asia/Bangkok', SG='Asia/Singapore')
CCY = dict(JPY='JP', AUD='AU', KRW='KR', CNY='CN', INR='IN', HKD='HK', SGD='SG')


def checked(raw, digest):
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Changed public calendar input')
    return BytesIO(raw)


def localize(t, name):
    frames = []
    for cc, group in t.loc[t.title.str.contains(SCOPE, na=False)].groupby('country'):
        if cc not in ZONES:
            continue
        rows = group[['country', 'ts']].copy()
        rows['day'] = rows.ts.dt.tz_convert(ZONES[cc]).dt.tz_localize(None).dt.normalize()
        rows['source'] = name
        frames.append(rows)
    return pd.concat(frames, ignore_index=True)


def build():
    ff = pd.read_csv(checked(get(FF, timeout=90),
        'bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5'),
        header=None, names=['ts', 'ccy', 'impact', 'title', 'a', 'f', 'p'])
    ff['country'] = ff.ccy.map(CCY)
    ff['ts'] = pd.to_datetime(ff.ts, utc=True)
    iv = pd.read_csv(checked(get(INVEST, headers={'Accept': 'application/vnd.github.raw+json'}, timeout=90),
        'e13d1480f2a855b9c823c0854e08f06edfdc5799456237be22d0924fec9741af'), low_memory=False)
    iv['country'] = iv.Currency.map(CCY)
    iv['ts'] = pd.to_datetime(iv.DateTime, utc=True) + pd.Timedelta(hours=4)
    tv = subprocess.check_output(['git', 'show', INPUTS + ':us_surveys/nonus_calendar_tradingview_20261226.csv'],
                                 cwd=REPO)
    tv = pd.read_csv(checked(tv, 'dfaea09cc501479a96d4c908cb94781d0a1bf954e4d426eff971d3de22437831'))
    tv['ts'] = pd.to_datetime(tv.date, utc=True)
    sets = [localize(ff, 'Forex Factory'), localize(iv.rename(columns={'Event': 'title'}), 'Investing'),
            localize(tv, 'TradingView')]
    # Pull publication clocks only. No surprise or return field enters this builder.
    pin = pd.read_csv(meetings_sources.PINS).set_index('name').loc['c03.csv']
    c = pd.read_csv(checked(get(pin.url), pin.sha256), usecols=['release_local_date', 'event', 'release_utc'])
    c['country'] = c.event.str[:2]
    c['ts'] = pd.to_datetime(c.release_utc, utc=True, format='mixed')
    c['day'] = pd.to_datetime(c.release_local_date)
    c['source'] = 'C03 published release census'
    sets.append(c.loc[c.country.isin(ZONES), ['country', 'day', 'ts', 'source']])
    for code, name in {'JP': 'boj', 'AU': 'rba', 'KR': 'bok', 'TH': 'bot', 'IN': 'rbi'}.items():
        early = pd.read_csv(BytesIO(get(WEILAND.format(name))))
        days = pd.to_datetime(early.loc[early.iloc[:, 1].eq(1), 'date'])
        sets.append(pd.DataFrame(dict(country=code, day=days, source='Weiland & Yeo', ts=pd.NaT)))
    cal = pd.concat(sets, ignore_index=True)
    cal['ts'] = pd.to_datetime(cal.ts, utc=True)
    cal = cal.loc[cal.day.between('2000-01-01', AS_OF)].drop_duplicates()
    cal = cal.sort_values(['country', 'day', 'source', 'ts'])
    cal.to_csv(ROOT / 'local_events.csv', index=False)
    return cal


@lru_cache(None)
def archive():
    cal = pd.read_csv(ROOT / 'local_events.csv', parse_dates=['day'])
    cal['ts'] = pd.to_datetime(cal.ts, utc=True, format='mixed')
    return cal, calendar_events.load()


def open_utc(symbol, dates):
    # The earliest possible ordinary opening time is conservative for a
    # pre-open flag. No exact-on-the-bell release is considered known.
    if symbol in ('JPY', 'CNH', 'THB', 'AUD', 'SGD', 'KRW', 'MYR'):
        return dates.tz_localize('UTC')
    if symbol in ('IDR', 'TWD', 'PHP', 'INR'):
        return dates.tz_localize('UTC') + pd.Timedelta(minutes=210 if symbol == 'INR' else 60)
    cc = BANK[symbol]
    minute = {'CN': 570, 'HK': 570, 'IN': 555, 'AU': 600}.get(cc, 540)
    if symbol == 'JGB_F':
        minute = 540
    return (dates + pd.Timedelta(minutes=minute)).tz_localize(ZONES[cc]).tz_convert('UTC')


def flags(symbol, dates):
    """1 = in calendar, 0 = monitored and absent, -1 = insufficient coverage."""
    bank = BANK[symbol]
    events, (monitored, index) = archive()
    t = events.loc[events.country == bank]
    pre = t.groupby('day').ts.min().reindex(dates)
    before = (pre < open_utc(symbol, dates)).to_numpy()
    announced = np.zeros(len(dates), bool)
    monitored_both = np.zeros(len(dates), bool)
    for i, d in enumerate(dates):
        prior = (d - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
        day = d.strftime('%Y-%m-%d')
        keys = [(bank, k, prior) for k in ['meeting', 'data']]
        announced[i] = any(value == day for k in keys for value, _ in index.get(k, ()))
        monitored_both[i] = all(k in monitored for k in keys)
    # Past support only. A calendar with too few observations cannot
    # establish a recorded quiet day. Keep the retrospective split separate.
    stamps = pd.DatetimeIndex(t.day.unique()).sort_values()
    n = stamps.searchsorted(dates) - stamps.searchsorted(dates - pd.Timedelta(days=90))
    active = (n >= 3) & (stamps.searchsorted(dates) > stamps.searchsorted(dates - pd.Timedelta(days=40)))
    known = np.where(announced | before, 1, np.where(active | monitored_both, 0, -1))
    realized = np.where(dates.isin(stamps) | announced, 1, np.where(active | monitored_both, 0, -1))
    return pd.DataFrame({'known': known, 'news': realized}, index=dates)


if __name__ == '__main__':
    build()
