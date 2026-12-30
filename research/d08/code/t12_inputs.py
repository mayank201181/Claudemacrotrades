"""D08 12 · Price clocks, public BI decisions, market reports and historical coverage.

Extends the D07 topic 7 public-source work at f580dbf. No article links are followed.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
from openpyxl import load_workbook
import pandas as pd
import requests

from common import price
from sources import CACHE, CODE, END, WORK, verify

HOME = WORK / 't12'
CUTOFF = (END + pd.Timedelta(hours=17)).tz_localize('America/New_York')
TIMEZONE = 'Asia/Jakarta'
START = pd.Timestamp('2005-07-05')
HIGH = pd.Timestamp('2026-12-17')
MONTHS = 'Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember'.split()
GITHUB = {'api.github.com', 'raw.githubusercontent.com', 'codeload.github.com'}
ROLLOVER = {'query1.finance.yahoo.com', 'www.rba.gov.au', 'stats.bis.org'}


def read(name):
    return json.loads((HOME / name).read_text())


def save(d, name):
    d.to_csv(CODE / ('t12_' + name + '.csv'), index=False, float_format='%.10g', date_format='%Y-%m-%d')


def inputs():
    verify()
    HOME.mkdir(parents=True, exist_ok=True)
    rows = pd.read_csv(CODE / 't12_sources.csv')
    assert rows.file.is_unique

    def one(row):
        path = HOME / row.file
        u = urlsplit(row.url)
        assert path.parent == HOME and u.scheme == 'https' and u.hostname in GITHUB | ROLLOVER
        if u.hostname in GITHUB:
            assert re.search(r'/[a-f0-9]{40}(/|$)', u.path)
        if not path.exists():
            r = requests.get(row.url, timeout=300, allow_redirects=False,
                             headers={'User-Agent': 'D08-public-research/1.0'})
            if r.status_code != 200:
                raise ValueError(f'{row.file} HTTP {r.status_code}')
            path.write_bytes(r.content)
        with path.open('rb') as stream:
            if file_digest(stream, 'sha256').hexdigest() != row.sha256:
                assert u.hostname in ROLLOVER, row.file
                print(f'{row.file} changed, verifying dated observations')

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, rows.itertuples()))
    return rows


def daily(path, field):
    d = pd.read_csv(HOME / path, parse_dates=[field])
    return d.set_index(field, verify_integrity=True).sort_index()


def rba_cross(files):
    out = []
    for name in files:
        if name.endswith('.xls'):
            a = pd.read_excel(HOME / name, header=None).iloc[1:].reset_index(drop=True)
            fmt = None
        else:
            a = pd.read_csv(HOME / name, header=None, skiprows=1, skip_blank_lines=False)
            fmt = '%d-%b-%Y'
        assert a.iat[0, 1] == 'A$1=USD' and a.iat[0, 14] == 'A$1=IDR'
        assert a.iat[9, 0] == 'Series ID' and a.iat[9, 14] == 'FXRIR'
        rows = a.iloc[10:, [0, 1, 14]].copy()
        rows[0] = pd.to_datetime(rows[0], format=fmt, errors='coerce')
        rows = rows.dropna(subset=[0]).set_index(0).apply(pd.to_numeric, errors='coerce')
        out.append((rows[14] / rows[1]).dropna())
    x = pd.concat(out).sort_index().loc[:END]
    assert x.index.is_unique and x.index[0] == pd.Timestamp('1983-12-13')
    assert x.loc[:'2012'].idxmax() == pd.Timestamp('1998-06-17')
    return x


def timed(name, interval):
    q, = read(name)['chart']['result']
    assert q['meta']['symbol'] == 'IDR=X' and q['meta']['currency'] == 'IDR'
    assert q['meta']['dataGranularity'] == interval
    t = pd.to_datetime(q['timestamp'], unit='s', utc=True)
    bars = pd.DataFrame(q['indicators']['quote'][0], index=t)
    return bars[t < CUTOFF]


def prices(receipts):
    a = read('jisdor.json')
    assert a['source'] == 'Bank Indonesia' and a['pair'] == 'USD/IDR'
    assert pd.Timestamp(a['last_bi_sync']) <= CUTOFF
    j = pd.DataFrame(a['rows'], columns=['date', 'fix'])
    j.index = pd.to_datetime(j.date)
    j = j.fix.loc[:END]
    assert j.index[0] == pd.Timestamp('2013-05-20') and (j.index.weekday < 5).all()
    d = daily('bis_d.csv', 'TIME_PERIOD')
    assert d.COLLECTION.eq('A').all() and d.REF_AREA.eq('ID').all() and d.CURRENCY.eq('IDR').all()
    b = d.OBS_VALUE.dropna().loc[:'2026-12-15']
    e = price('USDIDR')
    gap = (b - e).dropna().abs()
    assert len(gap) == 7158 and gap.max() < .000001
    assert b.index[0] == pd.Timestamp('1988-01-01')
    old = pd.read_csv(HOME / 'bis_m.csv')
    assert old.TIME_PERIOD.min() == '1967-01'
    assert old[old.TIME_PERIOD < '1983-12'].OBS_VALUE.max() < 1100
    r = rba_cross([f for f in receipts.file if f.startswith('rba_')])

    # Do not use the daily chart's close field. An invalid daily OHLC tuple
    # does not affect a separately dated intraday quote.
    y = timed('idr_yahoo.json', '1d').tz_convert('Europe/London').loc['2026':str(END.date())]
    y = y[['low', 'high', 'close']].dropna()
    bad = y[~y.close.between(y.low, y.high)]
    assert len(bad) > 0 and any(bad.index.strftime('%Y-%m-%d') == '2026-11-18')
    intraday = timed('idr_1h.json', '1h').tz_convert(TIMEZONE)
    t = intraday.index
    intraday = intraday[(t.hour == 15) & (t.minute == 0)]
    intraday.index = intraday.index.tz_localize(None).normalize()
    assert intraday.index.is_unique
    bars = intraday.reindex(j.loc['2025':].index)
    z = bars.close
    assert len(z) == 471 and z.count() == 432
    assert z.dropna().between(bars.low[z.notna()], bars.high[z.notna()]).all()
    error = (z / j - 1).dropna().abs() * 1e4
    assert error.max() < 72
    for s in [z, j, e, r]:
        assert s.index[-1] == END and s.index.is_monotonic_increasing and s.index.is_unique
        assert s.dropna().gt(0).all() and s.idxmax() == HIGH
    assert z.at[HIGH] == 18425 and z.at[END] == 18393 and j.at[HIGH] == 18448 and j.at[END] == 18426

    # Bridge the high watermark only. Never mix return legs from different clocks.
    old_windows = [(r, 'RBA USD cross'), (b, 'BIS daily'), (e, 'ECB USD cross'), (j, 'BI JISDOR')]
    caps = {}
    rows = []
    for year in [1998, 2012, 2024]:
        values = []
        for x, desc in old_windows:
            y0 = x.loc[:str(year)]
            if y0.empty:
                continue
            values.append(y0.max())
            rows.append(dict(clock=desc, first=y0.index[0], end=y0.index[-1], n=len(y0),
                             peak=y0.max(), peak_date=y0.idxmax()))
        caps[year] = max(values)
    assert caps[1998] == caps[2012] and caps[2024] == 16741
    save(pd.DataFrame(rows), 'history')
    detail = dict(gap_n=len(gap), src_n=len(y), bad=len(bad), median_gap=error.median(), max_gap=error.max())
    return {'Jakarta': z, 'BI': j, 'ECB': e, 'RBA': r}, caps, detail


def policy():
    # The BIS policy regime starts in July 2005. Nothing earlier is treated as a hold.
    p = daily('rates.csv', 'TIME_PERIOD').OBS_VALUE.dropna().loc[:'2026-12-15']
    assert p.index[0] == START and p.iat[-1] == 6
    m = pd.read_csv(HOME / 'EthanC100_em-macro_rate_decisions_tr_id.csv', parse_dates=['announce_date'])
    m = m[m.iso3.eq('IDN')].set_index('announce_date', verify_integrity=True)
    hikes = m.loc[m.change_bp.gt(0), ['rate_before_pct', 'rate_after_pct', 'change_bp']].copy()
    hikes['source'] = 'em-macro'
    cal, = [i for i in read('finnews-cal.json')['items'] if i['id'] == 'capital:1179641']
    assert cal['date'] == '2026-12-16' and cal['history'][0]['date'] == '11/18'
    for day, item in [('2026-11-18', cal['history'][0]), ('2026-12-16', cal)]:
        before, after = (float(item[k].strip('% ')) for k in ('previous', 'actual'))
        assert before == hikes.rate_after_pct.iat[-1] and after - before == .25
        hikes.loc[pd.Timestamp(day)] = [before, after, (after - before) * 100, 'Capital 1179641']
    rises = p[p.diff() > 0].index
    assert set(hikes.index.difference(rises)) == set(pd.to_datetime(['2005-08-30', '2026-12-16']))
    assert list(rises.difference(hikes.index)) == [pd.Timestamp('2014-12-01')]
    hikes['bis_bp'] = (p.diff() * 100).reindex(hikes.index)
    assert len(hikes) == 38
    a = hikes.loc['2015':'2026-12-15']
    np.testing.assert_allclose(a.change_bp, a.bis_bp)
    for stage in ['before', 'after']:
        key = f'fxstreet-{stage}-2026-12-16'
        item, = [r for r in read(key+'.json') if r['id'] == '69736a30-14c5-44ea-ba51-da03883c5795']
        clock = read(key+'-time.json')
        captured = pd.Timestamp(clock['committer']['date'])
        assert item['name'] == 'Bank Indonesia Rate' and item['previous'] == '6.0'
        if stage == 'before':
            assert captured < pd.Timestamp(item['date_utc']) and item['consensus'] == '6.0' and not item['actual']
        else:
            assert captured > pd.Timestamp(item['date_utc']) and item['actual'] == '6.25'
    poll = (HOME / 'indo-17.md').read_text()
    assert 'BIG Consensus' in poll and '57.14%(4명)' in poll and '42.86%(3명)' in poll
    save(hikes.rename_axis('event').reset_index(), 'hikes')
    hold = daily_positions()
    return hikes.index, hold


def daily_positions():
    f = pd.read_csv(HOME / 'id_sbn.csv', parse_dates=['date'])
    f = f.loc[f.freq == 'D'].set_index('date', verify_integrity=True).sort_index()
    assert f.index[-1] == pd.Timestamp('2026-12-16')
    np.testing.assert_allclose(f.foreign / f.total * 100, f.foreign_share, atol=.0001)
    for file in [CACHE / 'back.zip', *sorted(CACHE.glob('tff*.zip'))]:
        with ZipFile(file) as z:
            for name in z.namelist():
                with z.open(name) as h:
                    assert not any(re.search(rb'INDONES|RUPIAH|\bIDR\b', r.split(b',', 1)[0], re.I) for r in h)
    return f


def y2():
    """IBPA sovereign curve, using only dated government yield observations."""
    out = {}
    with ZipFile(HOME / 'ibpa.zip') as z:
        for name in sorted(z.namelist()):
            path = Path(name)
            if not path.name.startswith('Yield-Curve-') or path.suffix != '.xlsx':
                continue
            tag = path.stem.removeprefix('Yield-Curve-')
            dd, mm, yyyy = tag.split('-')
            stamp = pd.Timestamp(int(yyyy), MONTHS.index(mm)+1, int(dd))
            assert path.parent.name == stamp.strftime('%Y-%m-') + mm
            wb = load_workbook(BytesIO(z.read(name)), read_only=True, data_only=True)
            rows = list(wb[tag].iter_rows(max_col=2, max_row=8, values_only=True))
            wb.close()
            assert rows[0] == ('Tenor Year', 'IBPA Yield')
            value = round(dict(rows[1:])[2] * 100, 4)
            if stamp in out:
                assert out[stamp] == value
            out[stamp] = value
        # 2 Dec is missing as a standalone file. D07's transcription of the
        # "Yesterday" column in the 3 Dec PDF is pinned by its byte hash.
        doc, = [i for i in z.namelist() if i.endswith('/pdf/03-Desember-2026.pdf')]
        assert sha256(z.read(doc)).hexdigest() == 'df962610c05f4b3428bef7e77c91a8e7aa46d1d5e8a59a26e1c68e8ad9d0f3e2'
        assert pd.Timestamp('2026-12-02') not in out
        out[pd.Timestamp('2026-12-02')] = 7.1012
    s = pd.Series(out).sort_index()
    assert s.index[0] == pd.Timestamp('2023-10-23') and s.index[-1] == END
    assert s.between(2, 15).all() and (s.index.weekday < 5).all()
    return s
