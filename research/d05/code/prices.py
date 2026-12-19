"""Dated, unfilled close panels and CFTC position reports for D05."""
from datetime import date
from hashlib import sha256
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from inputs import CACHE, END, OUTPUT, SRC, YAHOO

sys.path.insert(0, str(SRC.resolve()))
import early_fx  # C12 archive reader
import fx
import tff

NY = 'America/New_York'
MARKETS = {'USDJPY': '097741', 'EURUSD': '099741', 'AUDUSD': '232741', 'DXY': '098662',
           'US2Y': '042601', 'US10Y': '043602', 'SPX': '13874A', 'NDX': '209742', 'SOFR1M': '134742'}
LAST = date(2026, 12, 16)


def cmt():
    body = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    tsy = pd.read_csv(CACHE / 'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END]
    for n in [2, 10]:
        key = f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"'.encode()
        raw = body.split(key, 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                           raw.decode())
        h15 = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc['1998':END]
        recent = tsy[f'{n} Yr'].dropna()
        cross = recent.index.intersection(h15.index)
        assert len(cross) >= 200 and np.allclose(recent[cross], h15[cross], atol=.01)
        yield f'US{n}Y', recent.combine_first(h15)


def yahoo(name):
    record, = json.loads((CACHE / f'{name}.json').read_text())['chart']['result']
    assert record['meta']['symbol'] == YAHOO[name]
    idx = pd.to_datetime(record['timestamp'], unit='s', utc=True).tz_convert(NY)
    s = pd.Series(record['indicators']['quote'][0]['close'], index=idx).dropna()
    if YAHOO[name].endswith('=X'):
        s = s[(s.index.hour == 16) & (s.index.minute == 0)]
    s.index = s.index.tz_localize(None).normalize()
    return s[s.index.weekday < 5].loc[:END]


def ny_fx(name, bank):
    early_fx.CACHE = CACHE
    minute = early_fx.minute_prices(bank, overlap=False)
    last = minute[minute.index.hour == 16].resample("D").last().dropna()
    parts = [pd.read_parquet(f, columns=['time', 'close'])
             for f in sorted(CACHE.glob('OANDA_' + name + '_*.parquet'))]
    assert len(parts) == 3
    frame = pd.concat(parts, ignore_index=True).sort_values('time')
    t = pd.to_datetime(frame.time, unit='s', utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    index = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    broker = pd.Series(frame.close.to_numpy(), index=index).dropna()
    broker = broker[broker.index.weekday < 5].loc[:END]
    # Reuse C12's date labels and fills for missing early sessions only.
    last = last[(last.index < broker.index.min()) | (last.index == early_fx.HOLE)]
    y = yahoo(name).loc['2026-12-02':]
    assert y.index.equals(pd.bdate_range('2026-12-02', END))
    cross = y.index.intersection(broker.index)
    gap = (broker[cross] / y[cross] - 1).abs().max()
    assert len(cross) >= 7 and gap < .005
    combined = pd.concat([broker.loc[broker.index < y.index[0]], y])
    c12 = combined.loc[:fx.END]
    if name == 'USDJPY':
        c12 = 1 / c12
    validate_c12(bank, c12)
    x = combined.combine_first(last)
    # Discard thin Christmas/New Year's Day placeholders as trading sessions.
    x = x[~x.index.strftime('%m-%d').isin(['12-25', '01-01'])]
    return x, len(cross), gap * 10000


def validate_c12(bank, x):
    pin = pd.read_csv(SRC / 'fx_series.csv').set_index('series').loc[bank]
    digest = sha256(x.to_csv(header=False, date_format='%Y-%m-%d',
                              float_format='%.12g', lineterminator='\n').encode()).hexdigest()
    assert len(x) == pin.n
    assert digest == pin.sha256, (bank, digest, pin.sha256)


def krw():
    rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)',
                      (CACHE / 'ko.htm').read_text())
    days, prices = zip(*rows)
    h10 = pd.Series(np.asarray(prices, float), index=pd.to_datetime(days, format='%d-%b-%y'))
    h10 = h10.sort_index().loc['1998-01-01':'2026-11-30']
    y = yahoo('USDKRW').loc['2026-12-01':]
    assert y.index.equals(pd.bdate_range('2026-12-01', END))
    return pd.concat([h10, y])


def brent(x):
    """Earlier, nearby Brent futures. Use the actual quote with the matching delivery month."""
    data = pd.read_csv(CACHE / 'BRENT_W.csv', parse_dates=[0], index_col=0)
    data = data[(data.index.hour == 23) & (data.index.weekday < 5)].loc['1998':'2011']
    data.index = data.index.normalize()
    y = data.CARRY.copy()
    # Near-leg archive retained an expired month in these two runs. Use the
    # following observed contract through the roll, not that leg's stale last print.
    for start, end, month in [('2002-12-17', '2002-12-27', 20030200),
                              ('2003-08-15', '2003-08-18', 20031000)]:
        assert data.loc[start:end, 'PRICE_CONTRACT'].eq(month).all()
        y.loc[start:end] = data.loc[start:end, 'PRICE']
    assert y.loc[:x.index.min()].notna().all()
    delta = (x - y).dropna().abs()
    window = delta[((delta.index.month == 12) & (delta.index.day >= 21)) |
                   ((delta.index.month == 1) & (delta.index.day <= 10))]
    assert len(window) == 60 and window.max() < .011
    assert len(delta) == 1082 and (delta < .011).sum() == 1042
    # These are observed ICE near-leg quotes on dates absent from the US series.
    # Keep BZ=F where available. Stop the cross-fill at the 2011 boundary,
    # before the two sources diverge. No last-sale carry-forward.
    extra = y[y.index >= x.index[0]].loc[lambda s: ~s.index.isin(x.index)]
    assert len(extra) == 62
    for day in ('2009-01-15', '2011-01-14'):
        neighbors = pd.concat([delta.loc[:day].tail(5), delta.loc[day:].head(5)])
        assert len(neighbors) == 10 and neighbors.max() < .011
        assert data.at[pd.Timestamp(day), 'CARRY_CONTRACT'] == int(day[:4] + '0200')
    supplement = data.loc[extra.index, ['CARRY', 'CARRY_CONTRACT']]
    supplement.to_csv(OUTPUT / 'brent_supplement.csv')
    # Two overlapping archived exports of the same nearby future. Restrict
    # the supplement to actual sessions. No-range, no-volume 1 Jan 2014 and
    # 2 Jan 2017 placeholders fail both checks.
    bars = []
    for file, fmt in [('Brent05.csv', '%m/%d/%Y'), ('Brent16.csv', '%d/%m/%Y')]:
        panel = pd.read_csv(CACHE / file, index_col=0, parse_dates=[0], date_format=fmt).sort_index()
        assert panel.index.is_unique and (panel.index.weekday < 5).all()
        bars.append(panel)
    shared = (bars[0].Price - bars[1].Price).dropna()
    assert len(shared) == 2166 and shared.eq(0).all()
    alt = bars[0].combine_first(bars[1])
    active = alt['Vol.'].notna() & alt.High.gt(alt.Low)
    assert list(alt.loc['2012':].index[~active.loc['2012':]]) == list(
        pd.to_datetime(['2014-01-01', '2017-01-02']))
    tradable = alt.Price[active]
    tradable.rename_axis('date').rename('value').to_csv(OUTPUT / 'BrentAlt.csv')
    extra = tradable[(tradable.index.year >= 2012) & (~tradable.index.isin(x.index))]
    assert len(extra) == 115
    assert np.allclose(extra.loc[['2012-12-17', '2012-12-18', '2013-12-18', '2021-12-24']],
                       [107.64, 108.84, 109.63, 76.14])
    extra.to_csv(OUTPUT / 'brent_supplement_2012.csv')
    return x.combine_first(y).combine_first(extra)


def position_reports():
    # Revalidate the C12 clock and selections (the new release is excluded by C12.LAST).
    tff.CACHE = CACHE
    c12 = tff.archives(True)
    tff.publication_dates(c12, True, False)
    # Add the E-minis and Treasury futures, retaining the C12 currency publication gates.
    tff.MARKETS.update(MARKETS)
    tff.LAST = LAST
    panel = {}
    for f in sorted(CACHE.glob('tff*.zip')):
        panel.update(tff.annual(f))
    panel.update({k: v for k, v in tff.annual(CACHE / 'back.zip').items() if k[0] < tff.FIRST})
    assert all(panel[key] == value for key, value in c12.items())
    # Confirm Friday's release against its separate official weekly table.
    weekly = CACHE / 'financial_lf121626.htm'
    assert tff.weekly(weekly, LAST, panel) == END.date()
    tff.CUT = END.date()
    publication = pd.read_csv(SRC / 'tff_calendar.csv', index_col=0)
    events = []
    for (d, code), (long, short, _) in sorted(panel.items()):
        if code not in MARKETS.values():
            continue
        if d < tff.FIRST:
            released = tff.BACKFILL
        elif d == LAST:
            released = END.date()
        else:
            column = 'usable_dxy_ny' if code == MARKETS['DXY'] else 'usable_ny'
            released = date.fromisoformat(publication.loc[d.isoformat(), column])
        events.append((code, d, released, long-short))
    df = pd.DataFrame(events, columns=['code', 'report', 'released', 'net'])
    out = []
    for asset, code in MARKETS.items():
        s = df.loc[df.code == code].copy().sort_values('report')
        assert s.report.is_unique and s.iloc[-1].report == LAST
        for c in ['report', 'released']:
            s[c] = pd.to_datetime(s[c])
        s = s.set_index('report')
        for release in sorted(s.released.unique()):
            subset = s[s.released <= release]
            d = subset.index[-1]
            if d.date() < tff.FIRST:
                continue
            pool = subset[subset.index > d - pd.DateOffset(years=3)]
            # Wednesday replaces Monday within the same week for the trailing weekly
            # rank and change only. Never discard Monday from an earlier as-of state.
            if d == pd.Timestamp(LAST):
                pool = pool[pool.index != pd.Timestamp('2026-12-14')]
            values = pool.net.tolist()
            prev = len(pool) >= 2 and 4 <= (d - pool.index[-2]).days <= 10
            out.append(dict(asset=asset, contract=code, report=d, released=release,
                            net=values[-1], pctile=tff.percentile(values),
                            change=values[-1] - values[-2] if prev else None))
    result = pd.DataFrame(out)
    assert (result.report <= result.released).all()
    assert result.released.max() == END
    result.to_csv(OUTPUT / 'positions.csv', index=False)
    return result


def build():
    OUTPUT.mkdir(exist_ok=True, parents=True)
    coverage = []
    def save(name, x, source, overlap=None, gap=None):
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max() <= END
        assert x.notna().all() and (x.index.weekday < 5).all() and x.gt(0).all()
        target = OUTPUT / (name + '.csv')
        x.rename_axis('date').rename('value').to_csv(target, float_format='%.12g')
        coverage.append(dict(asset=name, source=source, start=x.index[0].date(),
                             end=x.index[-1].date(), n=len(x), last=x.iloc[-1],
                             stale_days=(END-x.index[-1]).days, ny_overlap_n=overlap,
                             max_gap_bp=gap, sha256=sha256(target.read_bytes()).hexdigest()))
        print(name, len(x), x.index[0].date(), x.index[-1].date(), x.iloc[-1], flush=True)
    for name, x in cmt():
        save(name, x, 'Federal Reserve H.15 + US Treasury 2026, %')
    for name in ['SPX', 'NDX', 'SOX', 'DXY', 'Gold', 'Brent']:
        x = yahoo(name)
        if name == 'DXY':
            validate_c12('Fed', x.loc[:fx.END])
        if name == 'Brent':
            save(name, brent(x), 'Yahoo BZ=F + BRENT_W nearby before 30 Jul 2007 and 62 missing dates to 2011 + 115 archived nearby quotes 2012–26')
        else:
            save(name, x, 'Yahoo ' + YAHOO[name] + ' daily unadjusted close')
    save('USDKRW', krw(), 'H.10 noon NY to Nov 2026, Yahoo KRW=X hourly to 17 NY in Dec 2026')
    spot = pd.read_excel(CACHE / 'RBRTEd.xls', sheet_name=1, skiprows=2, index_col=0)
    save('BrentSpot', spot.iloc[:, 0].loc['1998':'2026-12-15'].dropna(), 'EIA Europe Brent FOB')
    for name, bank in [('USDJPY', 'BoJ'), ('EURUSD', 'ECB'), ('AUDUSD', 'RBA')]:
        x, n, gap = ny_fx(name, bank)
        save(name, x, 'C12 early minute + OANDA + Yahoo 16-17 NY from 2 Dec 2026', n, gap)
    t = position_reports()
    print(t.groupby('asset').tail(1))
    coverage.append(dict(asset='TFF', source='CFTC futures-only / C12 publication gates',
                         start=t.report.min().date(), end=t.report.max().date(), n=len(t),
                         sha256=sha256((OUTPUT / 'positions.csv').read_bytes()).hexdigest()))
    panel = pd.DataFrame(coverage)
    panel.to_csv(OUTPUT / 'coverage.csv', index=False, float_format='%.12g')
    expected = pd.read_csv('code/market_coverage.csv').set_index('asset')
    actual = panel.set_index('asset')
    assert actual.index.equals(expected.index)
    assert (actual.sha256 == expected.sha256).all(), actual.index[actual.sha256 != expected.sha256]


if __name__ == '__main__':
    build()
