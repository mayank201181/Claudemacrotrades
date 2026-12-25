"""Build early 17:00 New York marks from public minute bars. See early_sources.md.

Run from research/c12 with python code/early_fx.py. Pass --offline for local
source replay and --overlap to check the D03 daily clock using fx.py's cache.
These checks rely on quote times and prices, independent of the event panel.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import struct
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests
import zstandard as zstd

from fx import BANKS, CACHE as D03_CACHE, NY, YAHOO, sources

CACHE = Path('work/upcoming')
FEEDS = {'ECB': 'MT5', 'BoJ': 'MT5', 'BoE': 'MT4', 'BoC': 'MT4',
         'RBA': 'MT4', 'RBNZ': 'MT4'}
H10 = {'ECB': 'RXI$US_N.B.EU', 'BoJ': 'RXI_N.B.JA', 'BoE': 'RXI$US_N.B.UK',
       'BoC': 'RXI_N.B.CA', 'RBA': 'RXI$US_N.B.AL', 'RBNZ': 'RXI$US_N.B.NZ'}
FIRST = {'BoC': '2002-05-08', 'RBNZ': '2002-09-24'}
HOLE = pd.Timestamp('2004-10-29')
TEST_YEARS = (2002, 2003, 2004, 2005, 2006, 2018)


def acquire(offline, overlap):
    CACHE.mkdir(parents=True, exist_ok=True)
    with open('code/early_sources.csv') as f:
        for row in csv.DictReader(f):
            if row['role'] == 'overlap' and not overlap:
                continue
            file = CACHE / row['input']
            if not file.exists():
                if offline:
                    raise FileNotFoundError(f'missing offline source: {file.name}')
                r = requests.get(row['url'], timeout=90, allow_redirects=False,
                                 headers={'User-Agent': 'C12-public-markets-research/1.0'})
                if r.status_code != 200:
                    raise RuntimeError(f'{file.name} unavailable, HTTP {r.status_code}')
                file.write_bytes(r.content)
            # Unversioned control series refresh. Compare their clock statistics
            # to the checked-in diagnostics, and enforce byte hashes on all archives.
            if row['pinned'] == 'yes' and sha256(file.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError(f'source changed: {file.name}')


def mt4(pair, years):
    """Read documented QHS4 index and 1,440 GMT minutes × four uint32.

    Use only the numeric zstd dictionary from the source header. Never run
    vendor code. Zero price slots denote missing bars.
    """
    data = (CACHE / f'qhs_{pair}.qhs4').read_bytes()
    header = (CACHE / 'qhs_xquotes_dictionary_candles.hpp').read_text()
    dictionary = bytes(int(c, 16) for c in re.findall(r'0x([0-9A-Fa-f]{2})', header))
    assert len(dictionary) == 102400
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset, = struct.unpack_from('<I', data)
    n, = struct.unpack_from('<I', data, offset)
    assert offset + 8 + n * 10 == len(data)
    times, closes = [], []
    for day, size, start in struct.iter_unpack('<HII', data[offset + 4:-4]):
        if pd.Timestamp(day, unit='D').year not in years:
            continue
        assert start >= 4 and start + size <= offset
        buf = reader.decompress(data[start:start + size])
        bars = np.frombuffer(buf, dtype='<u4').reshape(1440, 4)
        k = np.flatnonzero(bars[:, 3] > 0)
        b = bars[k]
        assert (b > 0).all() and (b[:, 1] == b.max(axis=1)).all() and (b[:, 2] == b.min(axis=1)).all()
        times.append(day * 1440 + k)
        closes.append(b[:, 3])
    utc = pd.to_datetime(np.concatenate(times), unit='m', utc=True)
    clock = utc.tz_convert(NY).tz_localize(None)
    return pd.Series(np.concatenate(closes) / 100000, index=clock)


def minute_prices(bank, overlap):
    pair = BANKS[bank]
    # NZDUSD QHS4 prior to 2000 consists of single daily observations.
    years = {1999, 2000, 2001, 2002} if bank != 'RBNZ' else {2000, 2001, 2002}
    if bank == 'BoJ':
        years.add(2004)
    if overlap:
        years.update(TEST_YEARS)
    if FEEDS[bank] == 'MT4':
        x = mt4(pair, years)
    else:
        frames = [pd.read_csv(CACHE / f'{pair}_PS_M1_{yr}.csv.gz',
                              usecols=['ts', 'close', 'tick_volume']) for yr in sorted(years)]
        df = pd.concat(frames, ignore_index=True)
        assert df.tick_volume.gt(0).all()
        # Stored MT5 wall clock is seven hours ahead of NY local in these files.
        clock = pd.to_datetime(df.ts, unit='s') - pd.Timedelta(hours=7)
        x = pd.Series(df.close.to_numpy(), index=clock)
    x = x[(x.index.weekday < 5) & x.index.year.isin(years)]
    assert x.index.is_monotonic_increasing and x.index.is_unique
    assert x.index.second.max() == 0 and x.gt(0).all() and np.isfinite(x).all()
    return x


def summary(bank, feed, x, reference, hours, max_minutes):
    """Median absolute gap in bp on the same dates at all three cuts."""
    errors = pd.DataFrame(index=reference.index)
    for hour in hours:
        t = reference.index + pd.Timedelta(hours=hour)
        j = x.index.searchsorted(t) - 1
        valid = (j >= 0) & (t - x.index[j] <= pd.Timedelta(minutes=max_minutes))
        errors[hour] = (1e4 * (x.iloc[j].to_numpy() / reference - 1)).abs().where(valid)
    errors = errors.dropna()
    dst = [bool(t.dst()) for t in errors.index.tz_localize(NY)]
    rows = []
    for (year, summer), group in errors.groupby([errors.index.year, dst]):
        med = group.median()
        winners = med.index[med.round(4) == med.round(4).min()]
        rows.append(dict(bank=bank, source=feed, year=year, ny='EDT' if summer else 'EST',
                         first=group.index.min(), last=group.index.max(), common_n=len(group),
                         **{f'median_abs_{hour}_bp': med[hour] for hour in med.index},
                         closest_hour='|'.join(map(str, winners))))
    return rows


def noon(bank, xml, years):
    body = xml.split(f'SERIES_NAME="{H10[bank]}"')[1].split('SERIES_NAME=')[0]
    obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    return pd.Series({pd.Timestamp(d): float(v) for v, d in obs if int(d[:4]) in years})


def check_clock(bank, x, xml):
    """Use independent noon NY reference for all years supplying marks."""
    years = set(range(2000 if bank == 'RBNZ' else 1999, 2003))
    if bank == 'BoJ':
        years.add(2004)
    h = noon(bank, xml, years)
    rows = summary(bank, FEEDS[bank], x, h, (11, 12, 13), 45)
    assert len(rows) == 2 * len(years)
    assert all(r['common_n'] >= 40 and r['closest_hour'] == '12' for r in rows)
    return rows


def yahoo_hourly(file, pair):
    quote, = json.loads(file.read_text())['chart']['result']
    assert quote['meta']['symbol'] == YAHOO[pair]
    ts = pd.to_datetime(quote['timestamp'], unit='s', utc=True).tz_convert(NY)
    y = pd.Series(quote['indicators']['quote'][0]['close'], index=ts.tz_localize(None)).dropna()
    assert y.index.is_monotonic_increasing and y.index.is_unique and y.index.minute.max() == 0
    return y


def compare_oanda(bank, x, xml):
    """Diagnostic only. OANDA bar labels and closes remain as used in D03."""
    pair = BANKS[bank]
    parts = []
    for name, url in sources():
        if not name.startswith('OANDA_' + pair + '_') and name != f'{pair}.json':
            continue
        file = D03_CACHE / name
        receipt = json.loads(file.with_suffix('.meta').read_text())
        assert receipt['url'] == url and receipt['sha256'] == sha256(file.read_bytes()).hexdigest()
        if name.endswith('.parquet'):
            parts.append(pd.read_parquet(file, columns=['time', 'close']))
        else:
            tail = yahoo_hourly(file, pair)
    raw = pd.concat(parts, ignore_index=True).sort_values('time')
    t = pd.to_datetime(raw.time, unit='s', utc=True).dt.tz_convert(NY)
    assert (t.dt.hour == 17).all() and (t.dt.minute == 0).all()
    dates = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    p = pd.Series(raw.close.to_numpy(), index=dates).dropna()
    p = p[p.index.weekday < 5]
    assert p.index.is_unique
    early = p[p.index.year.isin(TEST_YEARS)]
    rows = summary(bank, FEEDS[bank], x, early, (16, 17, 18), 60)
    y = yahoo_hourly(CACHE / f'{pair}_2026H1.json', pair)
    rows.extend(summary(bank, 'Yahoo H1', y, p.loc['2026-01-01':'2026-12-01'], (16, 17, 18), 60))
    rows.extend(summary(bank, 'Yahoo H1', tail, p.loc['2026-12-02':'2026-12-16'], (16, 17, 18), 60))
    # A shifted comparison feed can masquerade as a shift in the daily close.
    controls = summary(bank, FEEDS[bank], x, noon(bank, xml, TEST_YEARS), (11, 12, 13), 45)
    controls.extend(summary(bank, 'Yahoo H1', y, noon(bank, xml, [2026]), (11, 12, 13), 60))
    passed = {(r['year'], r['ny']): r['closest_hour'] == '12' and r['common_n'] >= 40
              for r in controls}
    for row in rows:
        row['reference_passes_noon_check'] = passed[row['year'], row['ny']]
    return rows, controls


def marks(bank, x, reference=False):
    """Only positive prints inside the final hour. No prior-hour carry."""
    bars = x[x.index.hour == 16]
    last = bars[~bars.index.normalize().duplicated(keep='last')]
    dates = last.index.normalize()
    if reference:
        keep = dates <= pd.Timestamp('2005-03-31')
    else:
        keep = dates < pd.Timestamp(FIRST.get(bank, '2002-05-07'))
        if bank == 'BoJ':
            keep |= dates == HOLE
    last = last[keep]
    lag = 59 - last.index.minute
    notes = [f'{FEEDS[bank]} M1 {ts:%H:%M} NY | end_lag={m}m | stale_gt5={int(m > 5)}'
             for ts, m in zip(last.index, lag)]
    values = 1 / last if BANKS[bank].startswith('USD') else last
    out = pd.DataFrame(dict(bank=bank, date=last.index.normalize(), home_value=values.to_numpy(),
                            mark_note=notes, lag=lag))
    if bank == 'BoJ':
        assert out.date.eq(HOLE).sum() == 1 and out.loc[out.date == HOLE, 'lag'].item() == 0
    return out


def save_panel(table, filename):
    assert not table.duplicated(['bank', 'date']).any()
    assert table.lag.between(0, 59).all() and table.home_value.gt(0).all()
    staged = CACHE / f'{filename}.partial'
    table.drop(columns='lag').to_csv(staged, index=False, date_format='%Y-%m-%d', lineterminator='\n')
    staged.replace(Path('work') / filename)


def run(offline=False, overlap=False):
    acquire(offline, overlap)
    with ZipFile(CACHE / 'h10.zip') as z:
        xml = z.read('H10_data.xml').decode()
    checks, tables, diagnostics, controls, reference = [], [], [], [], []
    for bank in FEEDS:
        x = minute_prices(bank, overlap)
        checks.extend(check_clock(bank, x, xml))
        tables.append(marks(bank, x))
        if overlap:
            rows, tests = compare_oanda(bank, x, xml)
            reference.append(marks(bank, x, reference=True))
            diagnostics.extend(rows)
            controls.extend(tests)
    output = pd.concat(tables, ignore_index=True)
    coverage = []
    for k, g in output[output.date != HOLE].groupby('bank'):
        days = g.date
        full = pd.bdate_range(days.min(), days.max())
        missing = '|'.join(full.difference(days).strftime('%Y-%m-%d'))
        coverage.append(dict(bank=k, source=FEEDS[k], start=days.min(), end=days.max(),
                             n=len(days), weekdays=len(full), fridays=days.dt.weekday.eq(4).sum(),
                             lag_gt5=g.lag.gt(5).sum(), max_lag_min=g.lag.max(),
                             max_gap_days=int(days.diff().dt.days.max()), missing_weekdays=missing))
    reports = [('coverage', coverage), ('clocks', checks)]
    if overlap:
        reports.extend([('overlap', diagnostics), ('controls', controls)])
    for name, rows in reports:
        csv_name = f'early_{name}.csv'
        output_path = Path('work') / csv_name
        pd.DataFrame(rows).to_csv(output_path, index=False, float_format='%.4f', lineterminator='\n')
        if (Path('code') / csv_name).read_text() != output_path.read_text():
            raise ValueError(f'early FX input or diagnostics changed: {csv_name}')
    if overlap:
        assert all(r['closest_hour'] == '12' for r in controls if r['year'] <= 2005)
        save_panel(pd.concat(reference, ignore_index=True), 'early_reference.csv')
    save_panel(output, 'early.csv')
    print(pd.DataFrame(coverage).to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='require previously downloaded files')
    parser.add_argument('--overlap', action='store_true', help='verify fx.py cache and save 17 NY reference prices through 2005 Q1')
    args = parser.parse_args()
    run(args.offline, args.overlap)
