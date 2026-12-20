"""T08 public input audit. Only files in the dated register and T02's wire archive."""
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from io import BytesIO
import json
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import requests

from common import CODE, END, WORK
from t02_sources import wires

RAW = WORK / 't08' / 'raw'
SG = 'Asia/Singapore'
CUT = END.tz_localize('America/New_York') + pd.Timedelta(hours=17)
RECEIPTS = pd.read_csv(CODE / 't08_sources.csv').set_index('file', verify_integrity=True)


def source(name):
    row = RECEIPTS.loc[name]
    path = RAW / name
    url = urlsplit(row.url)
    vendor = name.startswith('yahoo-')
    assert path.name == name and url.scheme == 'https'
    assert url.hostname == ('query1.finance.yahoo.com' if vendor else 'raw.githubusercontent.com')
    assert vendor or re.search(r'/[0-9a-f]{40}/', url.path)
    if not path.is_file():
        r = requests.get(row.url, timeout=120, allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f'{name} returned HTTP {r.status_code}')
        if not vendor:
            assert sha256(r.content).hexdigest() == row.sha256, name
        path.write_bytes(r.content)
    if not vendor:
        assert sha256(path.read_bytes()).hexdigest() == row.sha256, name
    return path


def prepare():
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(source, RECEIPTS.index[RECEIPTS.use != 'check only']))


def read(name):
    return json.loads((RAW / name).read_text())


def sgs():
    """MAS domestic 2-year benchmark, including changes in the archive's column order."""
    values = {}
    with (RAW / 'sgs.csv').open() as f:
        for cols in csv.reader(f):
            idx = [j for j, h in enumerate(cols) if h.endswith(' 2-Year Bond Yield')]
            if idx:
                column, = idx
                continue
            if len(cols) < 4:
                continue
            if cols[0]:
                year = cols[0]
            if cols[1]:
                month = cols[1]
            if cols[column]:
                values[f'{year}-{month}-{cols[2]}'] = float(cols[column])
    hist = pd.Series(values)
    hist.index = pd.to_datetime(hist.index, format='%Y-%b-%d')
    obj = read('sgs_tail.json')
    assert pd.Timestamp(obj['generated']) <= CUT
    tail = pd.Series(dict(obj['series']['SGS2Y']['data'])).rename(index=pd.Timestamp)
    overlap = hist.index.intersection(tail.index)
    assert len(overlap) == 706 and hist.loc[overlap].equals(tail.loc[overlap])
    assert tail.index[-1] == END
    return tail.combine_first(hist).sort_index()


def decisions():
    m = pd.read_csv(RAW / 'decisions.csv', parse_dates=['date']).set_index('date').loc['2006':END]
    # Only use stated classifications and actual policy dates in the source.
    dates = [x['release_date'] for y, records in read('mas_meta.json').items()
             if '2006' <= y <= '2024' for x in records]
    assert m.loc[:'2024'].index.equals(pd.to_datetime(dates, dayfirst=True).sort_values())
    calendar = (RAW / 'macrodrive.txt').read_text()
    check = re.findall(r'MAS Monetary Policy Statement", date: "([0-9-]+)"', calendar)
    assert m.loc['2026'].index.equals(pd.to_datetime(check))
    future = read('mas_next.json')
    assert pd.Timestamp(future['generated']) <= CUT
    deadline, = [row for row in future['events'] if row['concept'] == 'rate_decision']
    assert deadline['date'] == '2027-01-29' and 'no later' in deadline['name']
    assert m.index.is_unique and len(m) == 51 and m.off_cycle.sum() == 3
    return m[['stance', 'off_cycle', 'slope_change', 'centre_change', 'width_change']]


def reuters():
    """Validate dated headline fragments, never fetch article links."""
    rows = []
    with ZipFile(wires()) as archive:
        for path in archive.namelist():
            if re.search(r'/headlines/provider=reuters/publication_year=(2024|2026)/.*parquet$', path):
                fields = ['publication_day', 'headline', 'article_id']
                d = pq.read_table(BytesIO(archive.read(path)), columns=fields).to_pandas()
                rows.append(d[d.headline.str.contains('Singapore', na=False)])
    items = pd.concat(rows)
    for key, date, terms in [('e130a5d58331', '2024-04-23', ['3.1%', 'below forecast']),
                             ('c6f1096a78e0', '2026-03-23', ['1.4%', 'higher than expected']),
                             ('4706c6c038b7', '2026-07-23', ['1.6%', 'as expected'])]:
        hit, = items.loc[items.article_id.str.startswith(key)].itertuples(index=False)
        assert str(hit.publication_day)[:10] == date
        assert all(s in hit.headline for s in terms + ['core inflation'])


def te(name, day):
    doc = read('te_' + name + '.json')
    asof = pd.Timestamp(doc['generatedAt'])
    assert asof <= CUT
    row, = [r for r in doc['sheets']['Recent'] if r['Country'] == 'Singapore'
            and r['Event'] == 'Core Inflation Rate YoY' and r['Date'] == day]
    assert row['Timezone'] == 'UTC' and row['Time'] == '05:00 AM'
    assert (asof < pd.Timestamp(day + ' 05:00Z')) == (row['Actual'] == '')
    return row


def check_reports():
    reuters()
    # Dated archive fragments identify each reported comparison. A match implies
    # equality only to published precision. A direction alone never supplies a level.
    for name, terms in [
        ('sina0425.txt', ['3月份核心CPI', '0.5%，预估0.7%']),
        ('analysts1125.txt', ['10月份核心CPI', '1.2%，此前分析师预期为上涨0.7%', '3788714']),
        ('reuters0126.txt', ['12月份核心CPI', '1.2%，与此前路透社预测一致', '3871784']),
        ('fastbull0826.txt', ['7月份核心CPI', '2.0%，预估2.2%', '4239417']),
        ('cna0926.html', ['8月核心通膨率年增2.2%', '符合彭博（Bloomberg）調查預期']),
        ('alt0926.jsonl', ['2.2% in August, above forecast', '2026-09-23T11:31']),
        ('wire1126.jsonl', ['1.5% in October, below forecast', 'Reuters'])]:
        assert any(all(term in line for term in terms) and ('新加坡' in line or 'Singapore' in line)
                   for line in (RAW / name).read_text().splitlines()), name

    pre, post = (te('oct_' + key, '2026-10-23') for key in ('pre', 'post'))
    assert pre['Consensus'] == post['Consensus'] == '2.3%' and post['Actual'] == '2%'
    assert pre['Forecast'] == '2.4%'
    nov, dec = te('nov', '2026-11-23'), te('dec', '2026-12-23')
    assert nov['Consensus'] == dec['Consensus'] == '' and nov['Actual'] == dec['Previous'] == '1.5%'
    assert dec['Forecast'] == '1.6%'
    schedule = read('schedule.json')['groups']['sg_cpi']
    assert schedule['time_sgt'] == '13:00' and any(
        r['ref'] == '2026-11' and r['date'] == '2026-12-23' for r in schedule['dates'])


def releases():
    check_reports()
    assert 'GMT+08:00 (Singapore' in (RAW / 'clock.txt').read_text()
    cal = pd.concat([pd.read_csv(RAW / f'{y}.csv', parse_dates=['Date']) for y in range(2022, 2027)])
    cal = cal[cal['Cur.'] == 'SGD']

    def series(label):
        x = cal[cal.Event.str.startswith(label)].set_index('Date')
        assert x.index.is_unique and (x.Time == '13:00').all()
        assert (x.Event.str[-4:-1] == (x.index - pd.DateOffset(months=1)).strftime('%b')).all()
        return x[['Actual', 'Forecast']].apply(lambda v: v.str.rstrip('%').astype(float))

    d = series('Core CPI (YoY)').rename(columns={'Actual': 'core_yoy', 'Forecast': 'estimate'})
    # Six dated checks on the last archived 2026 calendar before each print.
    vintage = {}
    for day in d.loc['2026-01':'2026-06'].index:
        name = f'xa-{day:%m-%d}-pre.csv'
        stamp = pd.Timestamp(RECEIPTS.at[name, 'calendar_commit_utc'])
        release = day.tz_localize(SG) + pd.Timedelta(hours=13)
        assert pd.Timedelta(0) < release - stamp < pd.Timedelta(days=1)
        files = pd.read_csv(RAW / name, parse_dates=['Date'])
        source_row = files[(files.Date == day) & (files['Cur.'] == 'SGD')
                           & files.Event.str.startswith('Core CPI (YoY)')]
        assert len(source_row) == 1 and source_row.Actual.isna().all()
        vintage[day] = source_row.Forecast.iloc[0]
    assert [v for v in vintage.values() if pd.notna(v)] == ['1.70%']
    assert vintage[pd.Timestamp('2026-05-25')] == '1.70%' and d.at['2026-05-25', 'estimate'] == 1.7
    h = series('CPI (YoY)')
    d['headline_gap_pp'] = (h.Actual - h.Forecast).round(4)
    assert d.core_yoy.count() == 47 and d.estimate.count() == 39
    d['basis'] = np.where(d.estimate.isna(), 'No comparator', 'Calendar forecast')
    signs = {}
    for date, actual, estimate, direction, basis in [
        ('2024-04-23', 3.1, None, -1, 'Reuters e130a5d58331 · sign'),
        ('2025-04-23', 0.5, 0.7, -1, 'Sina estimate'),
        ('2025-11-24', 1.2, 0.7, 1, 'FastBull analysts'),
        ('2026-01-23', 1.2, 1.2, 0, 'FastBull Reuters match'),
        ('2026-03-23', 1.4, None, 1, 'Reuters c6f1096a78e0 · sign'),
        ('2026-07-23', 1.6, 1.6, 0, 'Reuters 4706c6c038b7 match'),
        ('2026-08-24', 2.0, 2.2, -1, 'FastBull estimate'),
        ('2026-09-23', 2.2, 2.2, 0, 'CNA Bloomberg survey match'),
        ('2026-10-23', 2.0, 2.3, -1, 'TE pre-release consensus'),
        ('2026-11-23', 1.5, None, -1, 'Reuters via Watch · sign')]:
        day = pd.Timestamp(date)
        if day in d.index:
            assert pd.isna(d.loc[day, 'estimate'])
            assert pd.isna(d.loc[day, 'core_yoy']) or d.loc[day, 'core_yoy'] == actual
        d.loc[day, ['core_yoy', 'estimate', 'basis']] = actual, estimate, basis
        signs[day] = direction
    d['vintage'] = 'Unverified'
    d.loc[list(vintage), 'vintage'] = 'Prior calendar blank'
    d.loc[['2026-05-25', '2026-10-23'], 'vintage'] = 'Observed pre-release'
    d['gap_pp'] = (d.core_yoy - d.estimate).round(4)
    d['sign'] = np.sign(d.gap_pp).fillna(pd.Series(signs))
    assert all(d.loc[day, 'sign'] == direction for day, direction in signs.items())
    d['group'] = d.sign.map({-1: 'Below', 0: 'In line', 1: 'Above'}).fillna('Unknown')
    d['reference'] = d.index.to_period('M') - 1
    check = pd.read_csv(RAW / 'rebased.csv', parse_dates=['date'])
    cpi = check[check.series == 'core'].set_index('date').yoy
    d['rebased_delta_pp'] = (d.reference.dt.to_timestamp().map(cpi) - d.core_yoy).round(4)
    assert d.reference.tolist() == list(pd.period_range('2022-07', '2026-10', freq='M'))
    assert d.rebased_delta_pp.notna().all() and (d.rebased_delta_pp != 0).sum() == 7
    assert d.sign.count() == 49 and d.estimate.count() == 46
    return d
