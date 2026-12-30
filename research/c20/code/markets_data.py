"""Price clocks, raw-source checks and tape construction. No event outcomes."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
import zipfile

import numpy as np
import pandas as pd

from markets_sources import AUSSIE, CACHE, H, LAST, NY, PIN, TABLES, chart_rows

UTC = 'UTC'
BANDS = {'JPY': (40, 300), 'AUD': (.2, 2), 'CNH': (3, 15), 'Copper CFD': (.5, 15)}


@dataclass
class Tape:
    """Index = UTC bar end for intraday, local session label for daily."""
    name: str
    price: pd.Series
    minutes: int = 0
    contract: pd.Series | None = None

    def __post_init__(self):
        p = self.price
        assert p.index.is_monotonic_increasing and p.index.is_unique, self.name
        assert (p.dropna() > 0).all()
        if self.minutes:
            assert str(p.index.tz) == UTC and (p.index <= LAST).all(), self.name
        else:
            assert p.index.tz is None and p.index.equals(p.index.normalize())
            assert (p.index < LAST.tz_localize(None)).all(), self.name


def csv_out(df, name):
    df.to_csv(TABLES / ('market_' + name + '.csv'), index=False, float_format='%.9g')


def clock_test(symbol, x, other, ref, rows):
    """Same NY hours in EST and EDT. Zero-shift alignment must dominate.

    Adapted from D12b i2_sources.audit_futures. Use parallel, non-event-specific
    returns within a fixed midday span. Compare DX against inverse EUR futures.
    """
    a = x.between_time('11:00', '14:00')
    b = ref.between_time('07:00', '16:00').tz_localize(NY)
    a = (a.Close - a.Open).rename('main')
    b = ((b.close - b.open) * (-1 if symbol == 'DX' else 1)).rename('ref')
    for offset in (0, -5, 5, -60, 60):
        z = pd.concat([a, b.shift(freq=pd.Timedelta(minutes=offset))], axis=1, join='inner').dropna()
        for zone, g in z.groupby(z.index.strftime('%Z')):
            rows.append(dict(asset=symbol, reference=other, zone=zone, shift_unit='min',
                             shift=offset, n=len(g), corr=g.main.corr(g.ref)))
    tests = pd.DataFrame(rows).query('asset == @symbol')
    assert set(tests.zone) == {'EST', 'EDT'}
    for _, g in tests.groupby('zone'):
        assert g.loc[g['shift'] == 0, 'corr'].item() > max(.5, g.loc[g['shift'] != 0, 'corr'].abs().max())


def contracts(symbol, other, zone, rows):
    f = pd.read_csv(CACHE / (symbol + '-5minHLV.csv'))
    f = f.loc[f.Date.str[-4:] >= '2006'].copy()
    t = pd.to_datetime(f.Date + ' ' + f.Time, format='%m/%d/%Y %H:%M')
    t = pd.DatetimeIndex(t).tz_localize(zone).tz_convert(NY)
    assert t.is_unique and t.is_monotonic_increasing and (t.minute % 5 == 0).all()
    f.index = t - pd.Timedelta(minutes=5)  # input uses end labels, comparator open labels
    ref = pd.read_csv(CACHE / (other + '_5m.csv'), index_col='datetime', parse_dates=['datetime'])
    meta = json.loads((CACHE / (other + '_5m.json')).read_text())
    assert meta['symbol'] == other and meta['timeframe'] == '5m'
    assert ref.index.is_monotonic_increasing and ref.index.is_unique
    assert ref.index[0] == pd.Timestamp(meta['start_date']) and ref.index[-1] == pd.Timestamp(meta['end_date'])
    clock_test(symbol, f, '−6E' if symbol == 'DX' else 'ZN', ref, rows)
    # Early DX volume coverage is incomplete. Retain a zero volume bar only
    # where its high/low range proves activity, never assume a missing trade.
    valid = (f.Volume.gt(0) | f.High.gt(f.Low)) & f.Close.between(f.Low, f.High)
    price = pd.Series(f.Close.where(valid).values, index=t.tz_convert(UTC))
    main = Tape(symbol + ' 5m', price, 5)
    if symbol == 'DX':
        return main, None
    # TY regular hours start only ten minutes before claims. Supplement the
    # *drift diagnostic* using a complete ZN hour, never join price levels.
    ref = ref.between_time('06:00', '16:00').tz_localize(NY)
    q = ref.close.where(ref.volume.gt(0) & ref.close.between(ref.low, ref.high))
    q.index = q.index.tz_convert(UTC) + pd.Timedelta(minutes=5)
    return main, Tape('ZN 5m', q, 5)


def jgb(rows):
    cfg = pd.read_csv(CACHE / 'csvconfig_instrumentconfig.csv').set_index('Instrument')
    assert '10-Year Japanese Government Bond' in cfg.at['JGB', 'Description']
    q = pd.read_csv(CACHE / 'multiple_prices_csv_JGB.csv', index_col='DATETIME', parse_dates=True)
    q = q.loc[(q.index.hour == 23) & (q.index.minute == 0)].copy()  # end-of-day marker
    q.index = q.index.normalize()
    mof = pd.read_csv(CACHE / 'mof.csv', skiprows=1, na_values='-', index_col='Date',
                      parse_dates=True)['10Y'].dropna()
    q = q.reindex(mof.loc[q.index.min():q.index.max()].index)
    change = q.PRICE.diff().where(q.PRICE_CONTRACT.diff() == 0)
    for shift in (0, -1, 1):
        aligned = pd.concat([mof.diff(), change.shift(shift)], axis=1).dropna()
        r = aligned.corr().iloc[0, 1]
        rows.append(dict(asset='JGB', reference='MoF 10Y change', zone='Tokyo',
                         shift_unit='session', shift=shift, n=len(aligned), corr=r))
        assert r < -.5 if shift == 0 else abs(r) < .2
    return Tape('10Y JGB future', q.PRICE, contract=q.PRICE_CONTRACT)


def yahoo(symbol, freq):
    obj = json.loads((CACHE / (symbol + '_' + freq + '.json')).read_text())['chart']['result'][0]
    m = obj['meta']
    assert m['symbol'] == symbol and m['dataGranularity'] in {freq, '60m' if freq == '1h' else freq}
    t = pd.to_datetime(obj['timestamp'], unit='s', utc=True)
    bars = pd.DataFrame(obj['indicators']['quote'][0], index=t)
    bars = bars.loc[t < LAST].dropna(subset=['close'])
    t = bars.index
    assert t.is_unique and t.is_monotonic_increasing
    if freq == '1d':
        # Raw closes, not adjusted equity returns or midnight FX labels.
        idx = t.tz_convert(m['exchangeTimezoneName']).tz_localize(None).normalize()
        q = pd.Series(bars.close.values, index=idx)
        q = q.loc[(q.index.dayofweek < 5) & (q.index < LAST.tz_localize(None))]
        return Tape(symbol + ' daily', q)
    width = 5 if freq == '5m' else 60
    ok = bars.close.between(bars.low, bars.high) & (t.minute % width == 0) & (t.second == 0)
    if width == 60 and symbol.endswith('=X'):
        ok &= bars.high.gt(bars.low)
    close = pd.Series(bars.close.where(ok).values, index=t + pd.Timedelta(minutes=width))
    return Tape(symbol + ' ' + freq, close.loc[close.index <= LAST], width)


def fed(code):
    raw = (CACHE / f'h10_{code}.html').read_text()
    pat = r'<th id="r1" headers="a1">\s*([0-9]+-[A-Z]+-[0-9]+)\s*</th>\s*<td[^>]*>\s*([\d.]+)\s*</td>'
    dates, prices = zip(*re.findall(pat, raw, flags=re.I))
    values = pd.Series(np.array(prices, dtype=float), index=pd.to_datetime(dates, format='%d-%b-%y'))
    assert len(values) > 5000
    return Tape('Fed H.10 noon NY ' + code, values.loc[values.index < LAST.tz_localize(None)])


def duka(asset, width, jobs, audit):
    """Remove impossible prices, wrong-chart data and conflicting timestamps."""
    prefix = asset.split()[0] + f'_{width}m_'
    blocks = []
    for file in sorted(jobs):
        if not file.startswith(prefix) or not (CACHE / file).is_file():
            continue
        raw = chart_rows((CACHE / file).read_bytes())
        if not raw:
            continue
        b = np.asarray(raw, dtype=float)
        assert b.ndim == 2 and b.shape[1] == 6
        stamp, op, hi, lo, cl, vol = b.T
        floor, cap = BANDS[asset]
        valid = ((stamp % (width * 60000) == 0) & (op >= lo) & (op <= hi)
                 & (cl >= lo) & (cl <= hi) & (lo >= floor) & (hi <= cap)
                 & (hi <= 1.25 * lo) & ((vol > 0) | (hi > lo)))
        if not valid.all():
            bad = pd.to_datetime(stamp[~valid], unit='ms', utc=True)
            audit.append(dict(file=file, excluded=len(bad), first_utc=bad.min(), last_utc=bad.max(),
                              range_fail=int(((lo < floor) | (hi > cap)).sum())))
        if valid.any():
            blocks.append(np.column_stack([stamp[valid], cl[valid]]))
    if not blocks:
        return None
    stamps, prices = np.concatenate(blocks).T
    t = pd.to_datetime(stamps.astype('int64'), unit='ms', utc=True) + pd.Timedelta(minutes=width)
    x = pd.Series(prices, index=t)
    x = x.loc[t <= LAST]
    dup = x[x.index.duplicated(keep=False)]
    mismatch = dup.groupby(level=0).nunique()
    bad = mismatch.index[mismatch > 1]
    if len(bad):
        audit.append(dict(file=prefix + 'overlaps', excluded=len(bad), first_utc=bad.min(),
                          last_utc=bad.max(), range_fail=0))
    x = x.loc[~x.index.duplicated() & ~x.index.isin(bad)].sort_index()
    return Tape('Dukascopy ' + asset + f' {width}m', x, width)


def aud_archive():
    """Early BID backup. Read only known CSV members and explicit UTC offsets."""
    pieces = []
    with zipfile.ZipFile(CACHE / AUSSIE.replace('/', '_')) as archive:
        for year in range(2010, 2013):
            file = f'5M/AUDUSD_Candlestick_5_M_BID_01.01.{year}-31.12.{year}.csv'
            with archive.open(file) as handle:
                x = pd.read_csv(handle)
            ts = x.pop('Local time')
            assert ts.str[-8:].isin(['GMT-0400', 'GMT-0500']).all()
            wall = pd.to_datetime(ts.str[:19], format='%d.%m.%Y %H:%M:%S')
            opening = wall.dt.tz_localize('UTC') + pd.to_timedelta(ts.str[-4:-2].astype(int), unit='h')
            x.index = opening + pd.Timedelta(minutes=5)
            active = (x.Volume > 0) & x.Close.between(x.Low, x.High) & x.Close.between(*BANDS['AUD'])
            pieces.append(x.loc[active, 'Close'])
    p = pd.concat(pieces).sort_index()
    return p[~p.index.duplicated(keep=False)]


def five_second_archive(asset):
    """Gap cover only. Fold timestamped UTC bars to exact 5m end labels.

    A five-second observation at the release enters the post-print interval.
    Require observations in all 13 five-minute buckets in exact(). The vendor
    does not specify the quote side. Never mix levels across sources.
    """
    blocks = []
    for file in sorted(PIN):
        if not file.startswith('data/USD_' + asset + '/'):
            continue
        year = int(file[-8:-4])
        x = pd.read_csv(CACHE / file.replace('/', '_'), compression='zip',
                        usecols=['utc', 'low', 'high', 'close', 'volumn'])
        epoch = x.utc.to_numpy(dtype='int64')
        assert (x.utc == epoch).all() and (epoch % 5 == 0).all() and (np.diff(epoch) > 0).all()
        low, high = BANDS[asset]
        good = (x.close.between(x.low, x.high) & (x.low >= low) & (x.high <= high) & (x.volumn > 0))
        bucket = (epoch // 300 + 1) * 300
        last = np.r_[bucket[:-1] != bucket[1:], True]
        t = pd.to_datetime(bucket[last], unit='s', utc=True)
        c = pd.Series(x.close.where(good).to_numpy()[last], index=t)
        blocks.append(c.loc[(c.index - pd.Timedelta(minutes=5)).year == year])
    return pd.concat(blocks).sort_index()


def archive_check(asset, hourly, direct, rows):
    q = aud_archive() if asset == 'AUD' else five_second_archive(asset)
    # Hourly clock validation across the historical overlap. Check exact 5m
    # alignment against the denser later overlap as a second test.
    for width, ref in ((60, hourly), (5, direct)):
        delta = pd.Timedelta(minutes=width)
        local = q[q.index.minute % width == 0]
        results = {}
        for offset in (0, -width, width):
            sample = pd.concat([local.shift(freq=pd.Timedelta(minutes=offset)), ref.price],
                               join='inner', axis=1).dropna()
            change = sample.diff().loc[sample.index.to_series().diff().eq(delta)]
            rho = change.corr().iloc[0, 1]
            rows.append(dict(asset=asset + ' archive', reference='Dukascopy ' + str(width) + 'm',
                             zone='UTC', shift_unit='min', shift=offset, n=len(change), corr=rho))
            results[offset] = rho
        assert results[0] > .5 and results[0] > max(abs(results[-width]), abs(results[width]))
    name = 'BID archive AUD 5m' if asset == 'AUD' else 'UTC 5s archive ' + asset + ' to 5m'
    return Tape(name, q, 5)


def ny_close(tape):
    q = tape.price.tz_convert(NY)
    v = q.loc[(q.index.hour == 17) & (q.index.minute == 0) & (q.index.dayofweek < 5)]
    v.index = v.index.tz_localize(None).normalize()
    return Tape(tape.name + ' NY17', v)


def build(jobs):
    for k, (_, _, expected) in PIN.items():
        assert sha256((CACHE / k.replace('/', '_')).read_bytes()).hexdigest() == expected
    clocks, audit = [], []
    tapes = {}
    extra = None
    for symbol, ref, zone in [('TY', 'ZN', 'America/Chicago'), ('DX', '6E', NY)]:
        foot, previous = contracts(symbol, ref, zone, clocks)
        tapes[symbol, '60m'] = [foot]
        if previous:
            extra = previous
    tapes['JGB', 'close'] = [jgb(clocks)]
    for key, symbol in [('HSCEI', '^HSCE'), ('KOSPI', '^KS11'), ('Nifty', '^NSEI'),
                        ('US10Y', '^TNX'), ('DXY', 'DX-Y.NYB'), ('Copper', 'HG=F')]:
        tapes[key, 'close'] = [yahoo(symbol, '1d')]
        if key in ('US10Y', 'DXY', 'Copper'):
            tapes[key, '60m'] = [yahoo(symbol, '5m')]
            if key == 'Copper':
                tapes[key, '60m'].append(yahoo(symbol, '1h'))
    for key, code in [('KRW', 'ko'), ('INR', 'in')]:
        hourly = yahoo(key + '=X', '1h')
        tapes[key, '60m'] = [yahoo(key + '=X', '5m'), hourly]
        tapes[key, 'close'] = [ny_close(hourly)]
        tapes[key, 'noon NY'] = [fed(code)]
        if key == 'INR':
            # Supplement only. The 15:30 local mark coincides with the Nifty
            # cut and precedes a 16:00 IIP, so require the following session.
            mark = hourly.price.tz_convert('Asia/Kolkata')
            mark = mark[(mark.index.hour == 15) & (mark.index.minute == 30)
                        & (mark.index.dayofweek < 5)]
            mark.index = mark.index.tz_localize(None).normalize()
            tapes[key, '15:30 IST'] = [Tape('INR=X 1h India 15:30', mark)]
    for key in ('JPY', 'AUD', 'CNH', 'Copper CFD'):
        bars = [duka(key, n, jobs, audit) for n in (5, 1)]
        tapes[key, '60m'] = [x for x in bars if x is not None]
        if key != 'Copper CFD':
            hourly = duka(key, 60, jobs, audit)
            tapes[key, 'close'] = [ny_close(hourly)] if hourly is not None else []
            archive = archive_check(key, hourly, bars[0], clocks)
            tapes[key, '60m'].append(archive)
            tapes[key, 'close'].append(ny_close(archive))
            if key == 'CNH':
                # Separate complete windows only. Never bridge quote sources.
                tapes[key, 'close'].append(ny_close(yahoo('CNH=X', '1h')))
    csv_out(pd.DataFrame(clocks), 'clocks')
    csv_out(pd.DataFrame(audit), 'exclusions')
    coverage = []
    for (asset, horizon), sources in tapes.items():
        for src in sources:
            q = src.price.dropna()
            coverage.append(dict(asset=asset, horizon=horizon, tape=src.name, n=len(q),
                                 first=q.index.min(), last=q.index.max()))
    csv_out(pd.DataFrame(coverage), 'coverage')
    return tapes, extra
