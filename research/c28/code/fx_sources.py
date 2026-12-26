"""Rebuild C28 FX and spot bullion input tapes and audit clocks before analysis.

Run from the repo root with C28_WORK outside the checkout. The normalized
OHLC and H1 grids go to scratch. The CSVs in git contain no price histories.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

import fx_fetch as f
from fx_bars import (END, EVENTS, MINUTE_CLOCK, NY, OHLC, START, assemble, days, ecb,
                     independent_minutes, yahoo_raw, yh_hours)

# Only complete BI5 months read from the publisher for this edition.
CN_MONTHS = pd.date_range('2012-06-01', '2014-04-01', freq='MS')
DIAGNOSTICS = []
ARCHIVE = []
COVERAGE = []
ANNUAL = []
ORIGINAL = {}


@lru_cache(None)
def h10():
    """Same-source reference conversions, adapted from C23 sources.h10."""
    out = {}
    with ZipFile(BytesIO(f.get(f.H10))) as archive, archive.open('H10_data.xml') as body:
        for _, node in ET.iterparse(body):
            if not node.tag.endswith('}Series'):
                continue
            name = node.get('SERIES_NAME', '')
            if name.startswith(('RXI_N.B.', 'RXI$US_N.B.')):
                ccy = node.get('CURRENCY')
                cells = {o.get('TIME_PERIOD'): float(o.get('OBS_VALUE')) for o in node
                         if o.tag.endswith('}Obs') and o.get('OBS_STATUS') == 'A'}
                s = pd.Series(cells, dtype=float).rename(index=pd.Timestamp).sort_index().loc[START:END]
                out[ccy] = (1 / s if name.startswith('RXI$US') else s)
            node.clear()
    return out


def reference(symbol):
    a, b = symbol[:3], symbol[3:]
    if b in ('PHP', 'IDR'):
        return 'ECB EXR', (ecb(b) / ecb(a)).dropna()
    fed = h10()
    return 'Fed H10', (fed.get(b, 1.) / fed.get(a, 1.)).dropna()


def corr_shift(a, b, mask):
    """Corr(a[t], b[t+j]). Preserve the calendar, not the order after dropna."""
    row = {}
    for lag, key in [(-1, 'prior'), (0, 'same'), (1, 'next')]:
        pairs = pd.concat([a, b.shift(-lag)], axis=1).loc[mask].dropna()
        row['n_' + key] = len(pairs)
        row['r_' + key] = (pairs.iloc[:, 0].corr(pairs.iloc[:, 1])
                           if len(pairs) >= 30 else np.nan)
    return row


def archive_clock(symbol, direct, archived, start, end):
    """Check alternatives for US summer time and standard time separately."""
    if symbol == 'AUDUSD':
        spot = direct.close.loc[direct.index.tz_convert(NY).hour == 16]
        ORIGINAL[symbol] = spot.set_axis(days(spot.index))
    lo, hi = max(direct.index.min(), archived.index.min()), min(direct.index.max(), archived.index.max())
    if lo >= hi:
        return
    idx = pd.date_range(lo, hi, freq='h')
    a = np.log(archived.close.reindex(idx)).diff().clip(-.005, .005)
    b = np.log(direct.close.reindex(idx)).diff().clip(-.005, .005)
    early = idx < pd.Timestamp('2003-08-04', tz='UTC')
    is_summer = idx.tz_convert(NY).hour == ((idx.hour - 4) % 24)
    for period, time in [('pre_Aug_2003', early), ('Aug_2003_plus', ~early)]:
        for season, dst in [('EDT', is_summer), ('EST', ~is_summer)]:
            row = corr_shift(a, b, time & dst)
            if row['n_same'] >= 30:
                ARCHIVE.append(dict(symbol=symbol, archive_start=start, archive_end_exclusive=end,
                                    period=period, zone=season, **row))


def audit_daily(symbol, tape):
    if symbol in f.METALS:
        return
    raw = yahoo_raw(symbol, False)
    idx = pd.bdate_range(START, END)
    if raw.empty:
        DIAGNOSTICS.append(dict(symbol=symbol, field='no_daily_history', reference='none',
                                period='all', n_same=0))
        if symbol == 'USDCNH':
            paired = yh_hours(symbol)
            repaired = [pd.Timestamp(r['date']) for r in EVENTS
                        if r['symbol'] == symbol and r['action'] == 'whole-session replacement']
            direct = tape.loc[tape.clock.eq('NY17') & ~tape.index.isin(repaired)]
            a = np.log(paired.close.loc[paired.clock.eq('NY17')].reindex(idx)).diff().clip(-.05, .05)
            b = np.log(direct.close.reindex(idx)).diff().clip(-.05, .05)
            DIAGNOSTICS.append(dict(symbol=symbol, field='Yahoo H1 NY17 close',
                                    reference='Duka NY17 excluding replacements', period='2019-26',
                                    **corr_shift(a, b, idx.year >= 2019)))
        return
    source, official = reference(symbol)
    midpoint = (raw.high + raw.low) / 2.
    duka = tape.loc[tape.segment.eq('DukaH') & tape.clock.eq('NY17')]
    fields = [('Yahoo close', raw.close, official, source),
              ('Yahoo open', raw.open, official, source),
              ('Yahoo HL midpoint', midpoint, official, source)]
    if not duka.empty:
        fields += [('Yahoo close', raw.close, duka.close, 'Duka NY17'),
                   ('Yahoo HL midpoint', midpoint, (duka.high + duka.low) / 2., 'Duka NY17 HL midpoint')]
    if symbol in f.ONSHORE:
        paired = tape.loc[tape.segment.eq('YahooH')]
        fields += [('Yahoo HL midpoint', midpoint, (paired.high + paired.low) / 2.,
                    'Yahoo H1 NY grid midpoint'),
                   ('Yahoo H1 last', paired.close, official, source),
                   ('Yahoo H1 HL midpoint', (paired.high + paired.low) / 2., official, source)]
    for field, v, benchmark, label in fields:
        a = np.log(v.reindex(idx).where(lambda x: x > 0)).diff().clip(-.05, .05)
        b = np.log(benchmark.reindex(idx).where(lambda x: x > 0)).diff().clip(-.05, .05)
        for span, mask in [('2000-09', idx.year < 2010), ('2010', idx.year == 2010),
                           ('2011-18', (idx.year > 2010) & (idx.year < 2019)),
                           ('2019-26', idx.year >= 2019)]:
            row = corr_shift(a, b, mask)
            if row['n_same'] >= 30:
                DIAGNOSTICS.append(dict(symbol=symbol, field=field, reference=label, period=span, **row))

    valid = raw.dropna(subset=['open', 'high', 'low', 'close'])
    prior_fix = official.shift().reindex(valid.index)
    raw_width = np.log(valid.high / valid.low).where(valid.low.gt(0)) * 1e4
    raw_gap = np.log(valid.open / prior_fix).abs() * 1e4
    end = valid.open.shift(-1)
    outside = np.maximum(np.log(end / valid.high), np.log(valid.low / end)) * 1e4
    for year, part in valid.groupby(valid.index.year):
        selected = tape.loc[(tape.index.year == year) & tape.segment.str.startswith('YahooD')]
        ANNUAL.append(dict(symbol=symbol, year=year, n=len(part), chosen_daily_proxy=len(selected),
                           observed_HL=int(selected.high.notna().sum()),
                           median_raw_width_bp=raw_width.loc[part.index].median(),
                           median_abs_open_vs_prior_fix_bp=raw_gap.loc[part.index].median(),
                           raw_close_outside=int((~part.close.between(part.low, part.high)).sum()),
                           next_open_outside_50bp=int((outside.loc[part.index] > 50).sum()),
                           next_open_outside_200bp=int((outside.loc[part.index] > 200).sum())))


def audit_crosses(tapes):
    """Same-roll discrepancies. Never use a synthetic quote to fill a bar."""
    tape = {s: v.loc[v.clock.eq('NY17')] for s, v in tapes.items()}
    rows = []
    for name in ['EURJPY', 'AUDJPY', 'EURCHF', 'EURGBP', 'EURNOK', 'EURSEK']:
        x = tape[name]
        a = tape[name[:3] + 'USD']
        if name == 'EURGBP':
            b = tape['GBPUSD']
            top, bottom, spot = a.high / b.low, a.low / b.high, a.close / b.close
        else:
            b = tape['USD' + name[3:]]
            top, bottom, spot = a.high * b.high, a.low * b.low, a.close * b.close
        mismatch = np.maximum(np.log(x.high / top), np.log(bottom / x.low)) * 1e4
        for year, part in x.groupby(x.index.year):
            check = {'selected': spot}
            if name == 'AUDJPY' and 2006 <= year <= 2011:
                check['original_Duka_AUDUSD'] = ORIGINAL['AUDUSD'] * b.close
            for version, ref in check.items():
                gap = np.log(part.close / ref.reindex(part.index)).abs().dropna() * 1e4
                wick = mismatch.reindex(part.index).dropna() if version == 'selected' else []
                rows.append(dict(symbol=name, year=year, version=version, n=len(gap),
                                 max_abs_gap_bp=gap.max(), n_over_50bp=(gap > 50).sum(),
                                 n_over_100bp=(gap > 100).sum(), n_hl=len(wick),
                                 n_outside_100bp=(wick > 100).sum() if len(wick) else np.nan))
    return rows


def store(x, filename, columns):
    filename.parent.mkdir(parents=True, exist_ok=True)
    tmp = filename.with_suffix('.partial')
    x[columns].to_csv(tmp, index_label='date', date_format='%Y-%m-%d', float_format='%.15g')
    digest = sha256(tmp.read_bytes()).hexdigest()
    tmp.replace(filename)
    return digest


def publish(symbol, tape):
    """Market data stay outside git, including paired sampled extrema."""
    path = f.ROOT / 'bars' / (symbol + '.csv')
    digest = store(tape, path, [*OHLC, 'segment', 'clock'])
    q = tape[['hh', 'll']].dropna().rename(columns={'hh': 'high', 'll': 'low'})
    hourly = store(q, f.ROOT / 'hours' / (symbol + '.csv'), ['high', 'low'])
    blocks = (tape.segment.ne(tape.segment.shift())
              | tape.index.to_series().diff().gt(pd.Timedelta(days=7))).cumsum()
    for i, x in tape.groupby(blocks):
        COVERAGE.append(dict(symbol=symbol, block=i, source=x.segment.iloc[0],
                             start=x.index[0].date(), end=x.index[-1].date(), n=len(x),
                             n_high_low=x.high.count(), n_ny17=x.clock.eq('NY17').sum(),
                             n_ny17_hl=(x.clock.eq('NY17') & x.high.notna()).sum(),
                             n_hourly_grid=x.hh.count(), n_suspect=x.suspect.sum(),
                             n_sparse_hl=(x.high.notna() & x.n.gt(0) & ~x.complete).sum(),
                             terminal_clock=x.clock.iloc[-1],
                             clocks=' | '.join(f'{k}={v}' for k, v in x.clock.value_counts().sort_index().items()),
                             symbol_file_sha256=digest, symbol_grid_sha256=hourly))


def run():
    for seq in (DIAGNOSTICS, ARCHIVE, COVERAGE, ANNUAL, EVENTS, ORIGINAL, MINUTE_CLOCK):
        seq.clear()
    f.RECEIPTS.clear()
    for getter in (h10, ecb, independent_minutes):
        getter.cache_clear()
    tapes = {}
    for symbol in f.PAIRS:
        x = assemble(symbol, CN_MONTHS, archive_clock)
        tapes[symbol] = x
        audit_daily(symbol, x)
        publish(symbol, x)
        print(symbol, x.index[0].date(), x.index[-1].date(), len(x), x.high.count(),
              x.clock.eq('NY17').sum(), x.clock.iloc[-1], flush=True)
    for label, rows in [('dates', DIAGNOSTICS), ('archive_clock', ARCHIVE),
                        ('minute_clock', MINUTE_CLOCK),
                        ('triangles', audit_crosses(tapes)),
                        ('sources', COVERAGE), ('provider_audit', ANNUAL), ('exceptions', EVENTS),
                        ('receipts', [f.RECEIPTS[k] for k in sorted(f.RECEIPTS)])]:
        pd.DataFrame(rows).to_csv(f.OUT / f'fx_{label}.csv', index=False, float_format='%.7g')


if __name__ == '__main__':
    run()
