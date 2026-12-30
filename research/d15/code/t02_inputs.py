"""Freeze the Japan closure and yen-purchase lists before joining any FX outcomes."""
from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import urllib.request
from zipfile import ZipFile

import holidays
import numpy as np
import pandas as pd

from common import D, INPUTS, blob

T = pd.Timestamp
DAY = pd.Timedelta(days=1)
TMP = D / '.cache/t02'
TMP.mkdir(parents=True, exist_ok=True)
MOF = 'https://www.mof.go.jp/english/policy/'
OPS = MOF + 'international_policy/reference/feio/'
JPY = '4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5'
SOURCES = {
    'mof.csv': OPS + 'foreign_exchange_intervention_operations.csv',
    'oct.html': OPS + 'monthly/20261030e.html',
    'nov.html': OPS + 'monthly/20261130e.html',
    'jgb.csv': MOF + 'jgbs/reference/interest_rate/jgbcme.csv',
    'USDJPY.zip': 'https://codeload.github.com/bunqii/OANDA_USDJPY_USDJPY/zip/' + JPY,
    'jp.json': 'https://query1.finance.yahoo.com/v8/finance/chart/JPY=X?period1=1793491200&period2=1798502400&interval=1h',
    'usdja.html': 'https://www.federalreserve.gov/releases/h10/hist/dat00_ja.htm',
    'rba.html': 'https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html'
}
SAM = 'jp/mof_jgb_yields.csv'


def raw(name):
    p = TMP / name
    if not p.exists():
        req = urllib.request.Request(SOURCES[name], headers={'Accept': '*/*', 'User-Agent': 'D15 public study / 2026-12-29'})
        with urllib.request.urlopen(req, timeout=90) as f:
            assert f.status == 200
            p.write_bytes(f.read())
    return p.read_bytes()


def receipts():
    rows = [{'source': url, 'sha256': hashlib.sha256(raw(name)).hexdigest()}
            for name, url in SOURCES.items()]
    rows.append({'source': f'git:{INPUTS}:{SAM}', 'sha256': hashlib.sha256(blob(INPUTS, SAM)).hexdigest()})
    pd.DataFrame(rows).to_csv(D / 't02_sources.csv', index=False)


def jgb(data):
    df = pd.read_csv(io.BytesIO(data), skiprows=1, encoding='cp932', na_values=['-'])
    df = df[df.Date.fillna('').str.fullmatch(r'\d{4}/\d+/\d+')]
    return df.set_index(pd.to_datetime(df.Date))['2Y'].astype(float)


def sessions():
    sample = jgb(blob(INPUTS, SAM))
    assert sample.index[-1] == T('2026-11-30')
    public = holidays.JP(years=range(1989, 2028), language='en_US')
    cal = pd.bdate_range('1989-01-01', '2027-02-01')
    closed = {d: public.get(d) or 'New Year bank closure' for d in cal
              if d in public or d.strftime('%m-%d') in {'01-02', '01-03', '12-31'}}
    open_days = cal.difference(list(closed))
    checked = open_days[(open_days.year >= 1990) & (open_days <= sample.index[-1])]
    assert checked.equals(sample.loc['1990':].index)
    # A public holiday falling at the weekend can also be near an intervention.
    actual_holidays = {T(d): name for d, name in public.items()}
    actual_holidays.update(closed)
    return open_days, closed, actual_holidays


def purchases(open_days, holidays_jp):
    content = raw('mof.csv').decode('cp932')
    quarters, bought, quarter = [], [], []
    year = month = 0
    for row in list(csv.reader(io.StringIO(content)))[14:]:
        if row[8]:
            year = int(row[3]) if row[3] else year
            month = list(calendar.month_abbr).index(row[4]) if row[4] else month
            when = T(year, month, int(row[5]))
            value = int(row[6].replace(',', ''))
            quarter.append((when, value))
            if 'Japanese yen (bought)' in row[8]:
                assert 'US dollar (sold)' in row[8]
                bought.append((when, value))
        elif row[6] and re.search(r'\d{4}$', row[3].strip()):
            name = row[3].strip()
            key = T(int(name[-4:]), list(calendar.month_name).index(name.split("-")[0].strip()), 1)
            quarters.append(key)
            assert all(d.to_period('Q') == key.to_period('Q') for d, v in quarter)
            assert abs(sum(v for d, v in quarter) - int(row[6].replace(',', ''))) <= (1 + len(quarter)) / 2
            quarter = []
    assert pd.DatetimeIndex(quarters).equals(pd.date_range('1991-04-01', '2026-07-01', freq='QS'))
    assert not quarter and len(set(bought)) == len(bought)
    for name in ['oct.html', 'nov.html']:
        assert re.search(r'&yen;\s*0</p>', raw(name).decode())
    result = []
    for d, v in bought:
        nearby = []
        for h, name in sorted(holidays_jp.items()):
            if abs(h-d) > 16*DAY:
                continue
            # Count open Tokyo days, including the intervention day if open.
            a, b = sorted((d, h))
            k = open_days.searchsorted(b, side='right') - open_days.searchsorted(a)
            if d == h or 1 <= k <= 3:
                sign = '+' if d > h else '-' if d < h else ''
                nearby.append(f'{h:%Y-%m-%d} {name} ({sign}{k})')
        result.append(dict(date=d, JPY_100mn=v, holiday=d in holidays_jp,
                           near=bool(nearby), holidays=' / '.join(nearby)))
    return pd.DataFrame(result)


def freeze():
    """Enumerate all closures from dates only. Ordinary controls use identical elapsed days and weekday."""
    op, closed, public = sessions()
    ops = purchases(op, public)
    events, controls = [], []
    for i, d in enumerate(op):
        if not 1990 <= d.year <= 2026:
            continue
        e = op[i+1]
        shut = pd.bdate_range(d+DAY, e-DAY)
        if not len(shut):
            continue
        if d.year != e.year:
            family = 'Turn'
        elif any('04-29' <= x.strftime('%m-%d') <= '05-06' for x in shut):
            family = 'Golden'
        elif any(x.month == 9 for x in shut):
            family = 'September'
        else:
            continue
        if family != 'Turn' and (e-d).days < 4:
            continue
        split = T(d.year, 12, 31) if family == 'Turn' else None
        if split and split.weekday() >= 5:
            split -= pd.offsets.BDay()
        row = dict(family=family, start=d, split=split, reopen=e, next1=op[i+2], next2=op[i+3])
        events.append(row)
        # Pre-enumerate all same-year, same-weekday, equal-duration windows with no Japanese closures.
        # Require the two subsequent dates to be ordinary open days as well.
        for c in op[(op.year == d.year) & (op.weekday == d.weekday())]:
            u = c + (e-d)
            last = u + 2*pd.offsets.BDay()
            if last.year != c.year or any(x in closed or x.strftime('%m-%d') == '12-25'
                                           for x in pd.bdate_range(c, last)):
                continue
            controls.append(dict(event=d, family='Ordinary', start=c, split=c+(split-d) if split else None,
                                 reopen=u, next1=u+pd.offsets.BDay(), next2=last))
    ev = pd.DataFrame(events)
    assert ev.loc[ev.family == 'Turn', 'start'].dt.year.to_list() == list(range(1990, 2027))
    assert not ev.start.duplicated().any()
    ev.to_csv(D/'t02_calendar.csv', index=False)
    ops.to_csv(TMP/'op_list.csv', index=False)
    pd.DataFrame(controls).to_csv(TMP/'controls.csv', index=False)
    return ev, pd.DataFrame(controls), ops


def market():
    """Minute time is the bar open in UTC. Exclude bad records before choosing fixings and extremes."""
    z = ZipFile(io.BytesIO(raw('USDJPY.zip')))
    frames = []
    for name in sorted(z.namelist()):
        if '/1/' not in name or not name.endswith('.parquet'):
            continue
        q = pd.read_parquet(io.BytesIO(z.read(name)))
        if len(q) < 1000:
            continue
        valid = ((q.time % 60 == 0) & q.volume.gt(0) & q.low.gt(0)
                 & q.open.between(q.low, q.high) & q.close.between(q.low, q.high))
        frames.append(q.loc[valid, ['time', 'open', 'close', 'high', 'low']])
    q = pd.concat(frames).sort_values('time')
    assert q.time.is_unique and q.time.is_monotonic_increasing
    q.index = pd.to_datetime(q.pop('time'), unit='s')
    assert q.index[0].year == 2005 and q.index[-1].date() == T('2026-12-11').date()
    return q


if __name__ == '__main__':
    events, controls, ops = freeze()
    print(events.groupby('family').size(), len(controls), len(ops))
    print(ops[ops.near].to_string(index=False))
    print(events.query('family=="Turn"').tail(14))
