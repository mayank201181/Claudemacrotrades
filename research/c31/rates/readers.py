"""Daily domestic 10Y marks. Dates and bp are checked before any flow joins.

The XLS parser adapts C32 sources.xls_close. The OHLC reader shared with
C31 equities follows C28 other_yields.quotes. No provider code is downloaded
or executed, and each input is addressed by both commit and content hash.
"""
from __future__ import annotations

import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import holidays
import numpy as np
import pandas as pd
import requests

from ..markets.cash import csv_archive
from ..markets.instruments import OHLC


HERE = Path(__file__).resolve().parent
START, END = '2000-01-01', '2026-12-25'
# These are conservative ordering conventions, not observed release timestamps.
CLOCK = {
    'KR10': '17:00 Asia/Seoul', 'TW10': '17:00 Asia/Taipei',
    'IN10': '17:00 Asia/Kolkata', 'HK10': '17:00 Asia/Hong_Kong',
    'VN10': '17:00 Asia/Ho_Chi_Minh', 'PH10': '17:00 Asia/Manila',
    'FR10': '18:00 Europe/Paris',
}
VENUES = {'TW10': 'XTAI', 'IN10': 'XNSE', 'HK10': 'XHKG', 'VN10': 'XSTC', 'FR10': 'XPAR'}


class Capture:
    """Dated public mirrors only. Never turn an HTML or rate-limit reply into a tape."""
    def __init__(self, folder, offline=False):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        with (HERE / 'sources.csv').open(newline='') as source:
            rows = list(csv.DictReader(source))
        self.files = {row['id']: row for row in rows}
        if len(self.files) != len(rows):
            raise ValueError('Duplicate 10Y source keys')

    def __call__(self, key):
        meta = self.files[key]
        url = urlsplit(meta['url'])
        if (url.scheme != 'https' or url.netloc != 'raw.githubusercontent.com'
                or url.query or url.fragment
                or not re.match(r'^/[\w.-]+/[\w.-]+/[0-9a-f]{40}/.+', url.path)
                or not re.fullmatch('[a-z0-9_]+', key)):
            raise ValueError(f'Unpinned source {key}')
        path = self.folder / key
        if path.exists():
            body = path.read_bytes()
        else:
            if self.offline:
                raise FileNotFoundError(path)
            response = requests.get(meta['url'], timeout=90, allow_redirects=False)
            if response.status_code != 200:
                raise OSError(f'{key} HTTP {response.status_code}')
            body = response.content
        if len(body) != int(meta['bytes']) or sha256(body).hexdigest() != meta['sha256']:
            raise ValueError(f'Digest mismatch for {key}')
        if not path.exists():
            tmp = path.with_suffix('.partial')
            tmp.write_bytes(body)
            tmp.replace(path)
        return body


def dates(frame, fmt='%Y-%m-%d'):
    frame = frame.copy()
    frame.index = pd.to_datetime(frame.index, format=fmt)
    if not frame.index.is_unique or frame.index.hasnans:
        raise ValueError('Missing or duplicate rate date')
    if frame.index.tz is not None or not frame.index.equals(frame.index.normalize()):
        raise ValueError('Expected local rate dates without time components')
    return frame.sort_index().loc[START:END]


def close_only(series):
    """A fixing only supplies a close. Never back out a range or a market open."""
    return series.dropna().astype(float).to_frame('close').reindex(columns=OHLC)


def bars(read, key):
    """Read archived OHLC in percent, on the original market date."""
    if key in ('tw_early', 'tw_late', 'vn_revised'):
        x = pd.read_csv(BytesIO(read(key)), index_col=0)
        taiwan = key.startswith('tw_')
        expected = ['收市', '開市', '高', '低'] if taiwan else ['Lần cuối', 'Mở', 'Cao', 'Thấp']
        if x.columns[:4].tolist() != expected:
            raise ValueError('Yield OHLC order changed')
        x = x.iloc[:, :4].copy()
        x.columns = ['close', 'open', 'high', 'low']
        return dates(x[OHLC].astype(float), '%Y-%m-%d' if taiwan else '%d/%m/%Y')
    return dates(csv_archive(read, key, '%Y-%m-%d' if key == 'in_cash' else '%m/%d/%Y'))


def generic_fr(raw):
    book = pd.read_excel(BytesIO(raw), header=None)
    if (book.iloc[0, 1] != 'GFRN10 Index' or book.iloc[3, 1] != 'D'
            or list(book.iloc[5, :2]) != ['Date', 'PX_LAST']):
        raise ValueError('Wrong generic France 10Y file')
    return dates(book.iloc[6:, :2].dropna().infer_objects(copy=False).set_index(0)[1].astype(float))


def append_verified(early, late):
    """Join mirrors of one BoK item only if the entire overlap matches."""
    past = early.loc[late.index[0]:]
    if len(past) < 100 or not past.equals(late.loc[:early.index[-1]]):
        raise ValueError('Inconsistent BoK ECOS 10Y archives')
    return pd.concat([early, late.loc[late.index > early.index[-1]]], verify_integrity=True)


def local_days(ticker, frame):
    """Remove weekend artifacts and known home closures from vendor bars."""
    x = frame.loc[frame.index.dayofweek < 5]
    if ticker not in VENUES:
        return x
    calendar = holidays.financial_holidays(VENUES[ticker], years=set(x.index.year))
    closed = set(calendar)
    # Supplements when the exchange calendar begins after the first quote.
    if ticker in ('TW10', 'VN10'):
        years = [y for y in set(x.index.year) if not calendar or y < min(calendar).year]
        if years:
            closed.update(holidays.country_holidays(ticker[:2], years=years))
    if ticker == 'FR10':
        closed.update(d.date() for d in x.index if d.strftime('%m-%d') in ('01-01', '12-25', '12-26'))
    return x.loc[~np.isin(x.index.date, list(closed))]


def block(ticker, source, frame, *, vendor=True, release=None):
    """Convert percent to bp exactly once. Keep genuine negative yields."""
    x = dates(frame)[OHLC]
    if vendor:
        x = local_days(ticker, x)
    if x.empty or (x.index.weekday > 4).any():
        raise ValueError(f'No usable weekday stream in {source}')
    x = x.astype(float).mul(100).round(7)
    if not x.close.between(-200 if ticker == 'FR10' else 0, 2500).all():
        raise ValueError(f'Invalid ten-year yield or scale in {source}')
    valid = (x.high.gt(x.low) & x.close.between(x.low, x.high) & x.open.between(x.low, x.high)
             & x.high.sub(x[['open', 'close']].max(axis=1)).le(50)
             & x[['open', 'close']].min(axis=1).sub(x.low).le(50))
    x.loc[~valid, ['open', 'high', 'low']] = np.nan
    # Unchanged unbounded vendor quotes can be indicative repeats.
    x['stale'] = (vendor & ~valid & x.close.eq(x.close.shift())).astype(int)
    stamps = x.index.to_series() if release is None else published(x, release.reindex(x.index))
    return x.assign(clock=CLOCK[ticker], source=source, available=stamps.dt.strftime('%Y-%m-%d'))


def tw_benchmark(trades, issues):
    """Tenors are issued tenors, never guesses based on remaining maturity.

    Match only the newest large 10Y central bond outstanding at that trade.
    Drop pre-issue deals, off-the-run trades, OTC reports and zero lots.
    """
    ids = issues.loc[issues.tenor.eq(10) & issues.amount.ge(100), ['code', 'issue']].copy()
    ids['issue'] = pd.to_datetime(ids.issue)
    if ids.code.duplicated().any() or ids.issue.duplicated().any():
        raise ValueError('Ambiguous CBC benchmark issue')
    x = trades.loc[trades.mk.eq('等殖成交系統') & trades.face.gt(0)].copy()
    x['d'] = pd.to_datetime(x.d)
    tagged = pd.merge_asof(x.sort_values('d'), ids.sort_values('issue'),
                           left_on='d', right_on='issue', direction='backward',
                           suffixes=('', '_current'))
    selected = tagged.loc[tagged.code.eq(tagged.code_current)].set_index('d')
    if not selected.rem.between(9, 10.01).all():
        raise ValueError('Unexpected Taiwan remaining tenor')
    if not selected.yavg.between(selected.ylo, selected.yhi).all():
        raise ValueError('Taiwan market average outside traded range')
    return dates(selected[['yavg', 'code']])


def published(frame, stamps):
    """A T+1 public bulletin reports the previous mark. Check both dates."""
    stamp = pd.to_datetime(stamps, format='%Y-%m-%d')
    if not (stamp.gt(frame.index) & stamp.le(pd.Timestamp(END))).all():
        raise ValueError('Missing, premature or out-of-window publication')
    return stamp


def first_india_vintage(frame, revisions):
    """Undo a correction only when the superseded vintage follows its trade."""
    if not frame.note.str.startswith('benchmark ', na=False).all():
        raise ValueError('Unexpected Indian benchmark')
    frame = frame.copy()
    for rev in revisions.itertuples():
        day = rev.Index
        if frame.at[day, 'vintage'] != rev.new_vintage or frame.at[day, 'value'] != rev.new_value:
            raise ValueError('RBI revision does not match the observation')
        if day < pd.Timestamp(rev.old_vintage) < pd.Timestamp(rev.new_vintage):
            frame.at[day, 'value'] = rev.old_value
            frame.at[day, 'vintage'] = rev.old_vintage
    return frame


def read_10y(read):
    """Return each outcome series and comparisons for the optional QA ledger."""
    marks, refs = {}, {}
    generic = generic_fr(read('fr_generic'))
    tec = dates(pd.read_csv(BytesIO(read('fr_tec')), index_col='date').taux_france_10ans_pct.dropna())
    marks['FR10'] = pd.concat([
        block('FR10', 'GFRN10', close_only(generic.loc[generic.index < tec.index[0]])),
        block('FR10', 'BdF_TEC10', close_only(tec), vendor=False)
    ], verify_integrity=True)

    early = dates(pd.read_csv(BytesIO(read('kr_early')), index_col='date').ktb_10y_yield.dropna(), '%Y%m%d')
    late = dates(pd.read_csv(BytesIO(read('kr_late')), index_col='date').KTB10Y.dropna())
    kr = append_verified(early, late)
    marks['KR10'] = block('KR10', 'ECOS_817Y002_010210000', close_only(kr), vendor=False)
    refs['KR10'] = (early, late)

    tw = pd.concat([bars(read, key) for key in ('tw_early', 'tw_late')], verify_integrity=True)
    ebts = tw_benchmark(pd.read_csv(BytesIO(read('tw_ebts'))), pd.read_csv(BytesIO(read('tw_issues'))))
    refs['TW10'] = ebts.yavg
    tail = ebts.loc[ebts.index > tw.index[-1]]
    sparse = block('TW10', 'TPEx_EBTS_sparse', close_only(tail.yavg), vendor=False)
    sparse['source'] += '_' + tail.code
    marks['TW10'] = pd.concat([block('TW10', 'TW_benchmark', tw), sparse], verify_integrity=True)
    marks['HK10'] = block('HK10', 'HK_benchmark', bars(read, 'hk_cash'))
    php = pd.read_csv(BytesIO(read('ph_bval')), index_col='Date')
    if php.columns.tolist() != '1M 3M 6M 1Y 2Y 3Y 4Y 5Y 7Y 10Y 20Y 25Y'.split():
        raise ValueError('Unexpected PDEx curve')
    marks['PH10'] = block('PH10', 'PDEx_BVAL', close_only(php['10Y']), vendor=False)

    india = bars(read, 'in_cash')
    rbi = dates(pd.read_csv(BytesIO(read('in_rbi')), index_col='period'))
    rev = dates(pd.read_csv(BytesIO(read('in_revisions')), index_col='period'))
    rbi = first_india_vintage(rbi, rev)
    marks['IN10'] = pd.concat([
        block('IN10', 'IN_benchmark', india),
        block('IN10', 'RBI_benchmark', close_only(rbi.value), vendor=False, release=rbi.vintage)
    ], verify_integrity=True)

    first, recent = bars(read, 'vn_cash'), bars(read, 'vn_revised')
    vn = json.loads(read('vn_vira'))['govt_bond_yield_10y']
    if vn['unit'] != '%' or vn['auto_source'] != 'vira':
        raise ValueError('Unexpected VIRA item')
    vira = dates(pd.DataFrame(vn['series']).set_index('period'))
    if not vira.source_url.str.startswith('https://vira.org.vn/', na=False).all():
        raise ValueError('Unverified bulletin')
    stamps = vira.source_url.str.extract(r'(\d{1,2}-\d{1,2}-\d{4})', expand=False)
    release = published(vira, pd.to_datetime(stamps, format='%d-%m-%Y'))
    refs['VN10'] = (local_days('VN10', first).close, local_days('VN10', recent).close, vira.value)
    secondary = vira.value.loc[vira.index > recent.index[-1]]
    marks['VN10'] = pd.concat([
        block('VN10', 'VN_legacy', first.loc[first.index < recent.index[0]]),
        block('VN10', 'VN_benchmark', recent),
        block('VN10', 'VIRA_10Y', close_only(secondary), vendor=False, release=release)
    ], verify_integrity=True)
    return marks, refs
