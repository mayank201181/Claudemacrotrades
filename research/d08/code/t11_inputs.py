"""D08 India. Reconstruct VRR allotments, deficit clocks and FBIL panels from pinned public files.

The RBI index and FBIL par checks build on D07 topic 9 (f580dbf). Public source
scripts are read for methodology only. Only the downloaded data files enter the scan.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import time
from urllib.parse import unquote, urlsplit
import warnings
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from sources import CACHE, CODE, END, WORK, verify

ROOT = WORK / 't11'
START = pd.Timestamp('2022-04-08')  # Standing Deposit Facility begins
DAY = pd.Timedelta(days=1)
LIMIT = 200_000  # ₹ crore
RBI = 'https://raw.githubusercontent.com/imsovikde/rbi-regulatory-archive-1991-2026/'
PIN = '6cbe73bc2837691c20b4d2bcf648e7839908bc26'


def sources():
    verify()
    ROOT.mkdir(parents=True, exist_ok=True)
    rows = pd.read_csv(CODE / 't11_sources.csv', parse_dates=['date']).set_index('file', verify_integrity=True)
    assert rows.date.dropna().le(END).all() and rows.url.is_unique

    def read(pair):
        name, r = pair
        url = urlsplit(r.url)
        assert url.scheme == 'https' and url.hostname in {'api.github.com', 'raw.githubusercontent.com'}
        assert name == Path(name).name and name not in {'.', '..'}
        path = ROOT / name
        if not path.exists():
            time.sleep(.35)
            response = requests.get(r.url, timeout=90, allow_redirects=False,
                                    headers={'User-Agent': 'D08-public-research/1.0'})
            if response.status_code != 200:
                raise ValueError(f'{name} HTTP {response.status_code}')
            assert sha256(response.content).hexdigest() == r.sha256, name
            path.write_bytes(response.content)
        assert sha256(path.read_bytes()).hexdigest() == r.sha256, name

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(read, rows.iterrows()))

    # Do not assign USD, Treasury or a different currency's speculative net to INR.
    for year in range(2010, END.year + 1):
        with ZipFile(CACHE / f'tff{year}.zip') as z:
            text = z.read(z.namelist()[0]).decode('latin1')
            names = {l.split(',', 1)[0] for l in text.splitlines()}
            assert not any(re.search(r'\bINR\b|RUPEE|\bINDIA[N]?\b', x, re.I) for x in names)
    return rows


def load(name):
    return json.loads((ROOT / name).read_bytes())


def doc(i):
    return (ROOT / f'rbi{i}.md').read_text().split('PAGE 1 -->', 1)[1]


def release_index(src):
    """Read complete annual listings. Verify each selected transcript against its Git tree."""
    year_urls = {int(x['name']): x['git_url'] for x in load('rbi-index.json') if x['name'].isdigit()}
    fetched = {int(m[1]) for name in src.index if (m := re.fullmatch(r'rbi(\d+)\.md', name))}
    rows = []
    validated = set()
    for year in range(START.year, END.year + 1):
        name = f'{year}-index.json'
        assert src.loc[name, 'url'] == year_urls[year]
        tree = load(name)
        assert not tree['truncated']
        for f in tree['tree']:
            if '_Press-Release_' not in f['path']:
                continue
            date, _, code, title = f['path'][:-3].split('_', 3)
            i, released = int(code), pd.Timestamp(date)
            if not START <= released <= END:
                continue
            if i in fetched:
                file = f'rbi{i}.md'
                assert unquote(src.loc[file, 'url']) == RBI + PIN + f'/data/Press-Releases/{year}/' + f['path']
                assert src.loc[file, 'date'] == released and i not in validated
                blob = (ROOT / file).read_bytes()
                assert sha1(f'blob {len(blob)}\0'.encode() + blob).hexdigest() == f['sha']
                validated.add(i)
            if re.search('money market oper', title, re.I):
                stamp = re.sub('.*?as (?:on|at) ', '', title.split(' (')[0], flags=re.I)
                role = 'MMO'
            elif re.search('result.*(?:repo|vrr)', title, re.I) and not re.search('reverse|vrrr', title, re.I):
                assert re.search('variable rate repo', title, re.I), title
                stamp = re.sub('.*?held on ', '', title, flags=re.I)
                role = 'VRR'
            else:
                continue
            d = pd.to_datetime(stamp, format='%B %d, %Y')
            assert (released == d if role == 'VRR' else d < released <= d + 7 * DAY)
            if i in fetched:
                text = doc(i)
                assert d.strftime('%B %d, %Y') in text or d.strftime('%B %-d, %Y') in text
                assert 'crore' in text.lower()
            rows.append(dict(id=i, role=role, released=released, date=d))
    assert validated == fetched
    return pd.DataFrame(rows).sort_values(['date', 'id']).set_index('id', verify_integrity=True)


def liquidity(i):
    """RBI MMO line F in crore. F = today's net operations + outstanding net."""
    text = doc(i)
    if i == 61817:
        # In this page conversion the rupee amounts precede their labels.
        assert '-1,82,755.19' in text and '-1,64,386.00' in text and '-18,369.19' in text
        return -164386.00 - 18369.19
    assert text.count('Net liquidity injected (outstanding including') == 1
    section = text.split('outstanding including')[1].split('RESERVE POSITION')[0]
    # If columns have merged, a single-digit policy rate can follow the rupee amounts.
    nums = re.findall(r'[-+]?\d[\d,]+[.]\d{1,2}', section)
    return float(nums[-1].replace(',', ''))


def amount(text, field):
    row, = [x for x in text.splitlines() if re.search(field, x, re.I)]
    token, = re.findall(r'\d[\d,]*(?:[.]\d+)?', row)
    return float(token.replace(',', ''))


def seed(name, file):
    meta, = [r for r in load('data_seed_manifest.json')['series'] if r['file'] == name]
    assert sha256((ROOT / file).read_bytes()).hexdigest() == meta['sha256']
    s = pd.read_csv(ROOT / file, parse_dates=['date'], index_col='date').value
    assert s.index.is_unique and s.index.is_monotonic_increasing and len(s) == meta['rows']
    assert s.index[-1] == pd.Timestamp(meta['end'])
    return s


def operation_days(src):
    assert 'will now be the floor of the LAF corridor' in doc(53537)
    index = release_index(src)
    mmo = index.loc[index.role.eq('MMO')]
    assert mmo.date.is_unique
    vrr = index.loc[index.role.eq('VRR')].copy()
    assert len(vrr) == src.role.eq('RBI VRR result').sum()
    vrr['award'] = [amount(doc(i), 'Amount (?:allotted|accepted)') for i in vrr.index]
    vrr['tenor'] = [int(re.search(r'Tenor[\s|]+(\d+)-day', doc(i), re.I)[1]) for i in vrr.index]
    vrr = vrr.loc[vrr.award.gt(0)].reset_index()
    days = vrr.groupby('date').agg(results=('id', lambda s: ' '.join(map(str, s))),
                                   auctions=('id', 'size'), max_tenor=('tenor', 'max'),
                                   gross_crore=('award', 'sum'))
    days.index.name = 'event'
    dates = days.index
    # Separate the previous date, the last already published by D−1, and the
    # same-day post-auction balance. The latter is never part of the prior state.
    for key, frame, left, right in [
        ('prior', mmo, dates - DAY, 'date'),
        ('known', mmo, dates - DAY, 'released'),
        ('same', mmo, dates, 'date'),
    ]:
        ref = frame.reset_index().sort_values([right, 'id'] if right == 'date' else ['released', 'date'])
        item = pd.merge_asof(pd.DataFrame({'asof': left}), ref, left_on='asof', right_on=right,
                             tolerance=(4 * DAY if key == 'known' else pd.Timedelta(0)))
        days[key + '_id'] = pd.array(item.id, dtype='Int64')
        days[key + '_date'] = item.date.to_numpy()
        days[key + '_published'] = item.released.to_numpy()
    assert (days.prior_date == dates - DAY).all() and (days.prior_published == dates).all()
    assert days.known_published.lt(dates).all()
    assert (days.same_published.dropna().index < days.same_published.dropna()).all()

    chosen = {int(n) for k in ('prior', 'known', 'same') for n in days[k + '_id'].dropna()}
    chosen.add(64226)  # Friday balance, also reported on Monday 21 December
    assert chosen == {int(n[3:-3]) for n in src.index[src.role == 'RBI MMO']}
    parsed = {i: liquidity(i) for i in chosen}
    check = seed('rbi/mmo/net_liquidity.csv', 'data_seed_rbi_mmo_net_liquidity.csv')
    values = pd.Series({mmo.at[k, 'date']: v for k, v in parsed.items()})
    common = values.index.intersection(check.index)
    np.testing.assert_allclose(values.loc[common], check.loc[common], rtol=0, atol=.001)
    for key in ('prior', 'known', 'same'):
        days[key + '_crore'] = days[key + '_id'].map(parsed)
    days['qualifies'] = days.prior_crore.gt(LIMIT)
    return days, len(common)


def check_awards(days):
    """Separate LAF ledger used only to inspect missed auction days and transcription differences."""
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Workbook contains no default style.*')
        tab = pd.read_excel(ROOT / 'laf.xlsx', skiprows=6, header=None, usecols=[1, 17],
                            names=['date', 'accepted'])
    tab.date = pd.to_datetime(tab.date, errors='coerce', format='mixed')
    tab.accepted = pd.to_numeric(tab.accepted, errors='coerce')
    accept = tab.loc[(tab.date >= START) & (tab.accepted > 0)].groupby('date').accepted.sum()
    award = days.gross_crore.loc[:tab.date.max()]
    assert not len(accept.index.difference(award.index))
    diffs = award.ne(accept.reindex(award.index))
    assert diffs[diffs].index.strftime('%Y-%m-%d').tolist() == ['2023-03-10', '2024-03-07', '2024-12-09']
    assert not days.loc[diffs[diffs].index, 'qualifies'].any()
    for d in diffs[diffs].index:
        text = doc(days.at[d, 'same_id']).replace(',', '')
        assert f'{award[d]:.2f}' in text
    return len(award)


def markets(src):
    """Local reference-only panels, no carried quotes. Compare overlapping archives."""
    spot = seed('fbil/usdinr.csv', 'fbil_usdinr.csv')
    recent = pd.read_csv(ROOT / 'imf_data_series_usdinr_ref.csv', index_col='period',
                         parse_dates=['period']).value
    assert '1:00 pm IST' in load('imf_data_meta_usdinr_ref.json')['source']['dataset']
    overlap = spot.index.intersection(recent.index)
    np.testing.assert_allclose(spot.loc[overlap], recent.loc[overlap], rtol=0, atol=1e-9)
    spot = pd.concat([spot, recent.loc[recent.index > spot.index[-1]]], verify_integrity=True)

    assert '17:45 IST' in (ROOT / 'fetch_fbil_ois.py').read_text()
    history = pd.read_csv(ROOT / 'ois_daily.csv', parse_dates=['date'])
    ois = history[history.tenor.eq('1Y')].set_index('date', verify_integrity=True).rate
    short = [r for r in load('ois-test.json') if r['tenorName'] == '1Y']
    for r in short:
        assert r['displayTime'].endswith('17:45:00')
        assert ois.loc[pd.Timestamp(r['processRunDate'])] == r['rate']

    assert 'semi-annual' in (ROOT / 'backend_app_data_sources_fbil_gsec.py').read_text()
    tail = {}
    for name, r in src[src.role.eq('FBIL 2y and 10y par')].iterrows():
        m, = [c for c in load(name)['countries'] if c['code'] == 'IN']
        assert m['source'] == 'Financial Benchmarks India G-Sec par yield curve'
        assert m['method'] == 'Par yield, semi-annual YTM, percent per annum'
        assert pd.Timestamp(m['asOf']) == r.date
        point = {t: m['yields'][t] for t in ['2Y', '10Y']}
        assert tail.setdefault(r.date, point) == point

    for name, r in src[src.role.eq('FBIL DTR par')].iterrows():
        m = load(name)['sections']['india_yields']
        assert m['via'] == 'FBIL par yield (semi-annual)' and not m['stale']
        assert pd.Timestamp(m['as_of']) == r.date and r.date not in tail
        tail[r.date] = {t: m['yields'][t] for t in ['2Y', '10Y']}
    assert 'annualised column' in (ROOT / 'par_extension.py').read_text()
    raw = pd.read_parquet(ROOT / 'extension.parquet')
    raw.date = pd.to_datetime(raw.date)

    def par(tenor):
        x = seed(f'fbil/gsec/par/{tenor}.csv', f'data_seed_fbil_gsec_par_{tenor}.csv')
        # The earlier seed data are scattered policy-day observations. Use the
        # daily annual-effective column, converted to bond basis through 10 Feb.
        ann = raw[raw.tenor_years == int(tenor[:-1])].set_index('date').par_yield
        early = 200 * (np.sqrt(1 + ann.loc[:'2023-02-10']) - 1)
        same = early.index.intersection(x.index)
        assert len(same) == 18
        np.testing.assert_allclose(early.loc[same], x.loc[same], rtol=0, atol=1e-10)
        y = pd.Series({d: v[tenor] for d, v in tail.items()}).sort_index()
        assert x.index[-1] == y.index[0] and x.iloc[-1] == y.iloc[0]
        return pd.concat([early, x.loc['2023-02-13':], y.iloc[1:]], verify_integrity=True)

    y2, y10 = par('2Y'), par('10Y')
    secondary = pd.Series({pd.Timestamp(k): v['10'] for k, v in load('india_curve.json').items()})
    assert len(secondary) == 330
    np.testing.assert_allclose(secondary, y10.loc[secondary.index], rtol=0, atol=1e-9)
    assert y2.index.equals(y10.index) and y10.index[-1] == END
    assert spot.index.equals(y10.loc[spot.index[0]:].index)
    assert ois.index.equals(y10.loc[:ois.index[-1]].index)
    assert spot.index[-1] == END and ois.index[-1] == pd.Timestamp('2026-12-09')
    for s in (spot, ois, y2, y10):
        assert s.index.is_monotonic_increasing and s.index.is_unique and s.index[-1] <= END
        assert (s > 0).all() and s.index.to_series().diff().max() <= 6 * DAY
    policy = seed('rbi/mpc/repo.csv', 'rbi_mpc_repo.csv')
    assert 'by 50 bps to 6.00 per cent' in doc(64116) and 'calibrated tightening' in doc(64116)
    policy.loc[src.at['rbi64116.md', 'date']] = 6.
    for k in (59692, 60176):
        d = src.at[f'rbi{k}.md', 'date']
        assert f'by 25 basis points to {policy.at[d]:.2f} per cent' in doc(k)
    return {'USDINR': spot, 'INR1Y OIS': ois, 'India 10y': y10}, y2, policy, len(overlap), len(short)
