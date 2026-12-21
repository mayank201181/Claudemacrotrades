"""Additional public reference marks for topics 6 through 12.

The pinned C12 parsers determine which tenors, units and dates to read. A
source change can affect a monthly change even if the two series overlap.
"""
from hashlib import sha256
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, CODE, OUTPUT, WORK, C12, END, NY, verify
from markets import h10

sys.path.insert(0, str(C12))
import rates as c12

c12.CACHE = CACHE
c12.END = END


def real_yield():
    """Treasury real par yield, preceded by the Fed staff's fitted par series."""
    xml = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    block = xml.split(b'SERIES_NAME="RIFLGFCY10_XII_N.B"', 1)[1].split(b'</kf:Series>', 1)[0]
    assert b'10-year inflation indexed Treasury constant maturity' in block
    data = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', block)
    h15 = pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in data}).sort_index().loc[:END]
    final = pd.read_csv(CACHE / 'tips2026.csv', index_col=0, parse_dates=[0], date_format='%m/%d/%Y')
    final = final['10 YR'].dropna().sort_index().loc[:END]
    delta = (h15 - final).dropna().abs()
    assert len(delta) >= 200 and delta.max() < .011
    treasury = final.combine_first(h15)
    fit = pd.read_csv(CACHE / 'tips.csv', skiprows=18, index_col=0, parse_dates=[0]).TIPSPY10
    fit = fit.dropna().sort_index().loc[:END]
    assert treasury.index[0] == pd.Timestamp('2003-01-02')
    diff = ((fit - treasury) * 100).dropna().abs()
    return pd.concat([fit[fit.index < treasury.index[0]], treasury]), diff


def jp():
    panels = []
    for f in ('jgb.csv', 'jgbcur.csv'):
        p = pd.read_csv(CACHE / f, skiprows=1, na_values='-', encoding='cp932', index_col='Date')
        p.index = pd.to_datetime(p.index, format='%Y/%m/%d', errors='coerce')
        panels.append(p['2Y'][p.index.notna()].dropna().astype(float))
    return c12.cleaned(panels[1].combine_first(panels[0]))


def aus():
    main = c12.cleaned(c12.australia(2).FCMYGBAG2D)
    ref = pd.read_csv(CACHE / 'AGBBenchmarks.csv', index_col=0, parse_dates=[0])['GACGB2 Index']
    ref = ref.loc[ref.index.weekday < 5].dropna().sort_index()
    gap = (main - ref).dropna().abs() * 100
    assert len(gap) >= 4300 and gap.median() < 2
    # Only the prolonged RBA F2 gap. Do not use the archive to fill normal holidays.
    add = ref.loc['2013-05-20':'2013-08-30']
    assert main.index.intersection(add.index).empty and len(add) > 60
    return main.combine_first(add), gap


def other_asia(cc):
    name = 'USD' + cc
    j, = json.loads((CACHE / (name + '.json')).read_text())['chart']['result']
    assert j['meta']['symbol'] == cc + '=X' and j['meta']['currency'] == cc
    t = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert(NY)
    y = pd.Series(j['indicators']['quote'][0]['close'], index=t).dropna()
    y = y[(y.index.hour < 17) & (y.index.minute == 0) & (y.index.weekday < 5)]
    y = y.loc['2026-12-14':'2026-12-18']
    y = y.groupby(y.index.normalize()).tail(1)
    times = '/'.join(str(int(i) + 1) for i in y.index.hour)
    y.index = y.index.tz_localize(None).normalize()
    assert y.index.equals(pd.bdate_range('2026-12-14', END)) and times.endswith('17')
    if cc == 'PHP':
        def eur(f):
            frame = pd.read_csv(CACHE / f, parse_dates=['TIME_PERIOD'])
            return frame.set_index('TIME_PERIOD').OBS_VALUE.dropna().sort_index()
        base = (eur(name) / eur('ECB_USD.csv')).dropna()
        assert base.index[-1] == END
        # Preserve the local historical reference through the penultimate day.
        return pd.concat([base[base.index < END], y.tail(1)]), 'ECB PHP and USD per EUR cross, 18 Dec Yahoo 17 NY'
    base = h10({'THB': 'TH', 'MYR': 'MA'}[cc]).loc[:'2026-12-11']
    assert base.index[-1] == pd.Timestamp('2026-12-11')
    return pd.concat([base, y]), f'H.10 noon then Yahoo {cc}=X bars ending {times} NY, 14–18 Dec 2026'


def build():
    verify()
    rows = []

    def save(name, x, description, gap=None):
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max() <= END
        assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
        target = OUTPUT / f'{name}.csv'
        x.rename_axis('date').rename('value').to_csv(target, float_format='%.12g')
        row = dict(asset=name, source=description, start=x.index.min().date(), end=x.index.max().date(),
                   n=len(x), last=x.iloc[-1], stale_days=(END - x.index.max()).days,
                   overlap_n=None if gap is None else len(gap),
                   median_gap_bp=None if gap is None else gap.median(),
                   sha256=sha256(target.read_bytes()).hexdigest())
        print(name, row['n'], row['start'], row['end'], row['last'], flush=True)
        rows.append(row)

    gilt = c12.uk_curve('GLC Nominal', ['ukglc.zip', 'uknew.zip'], {4: 2})[4]
    save('UK2Y', c12.cleaned(gilt), 'BoE daily nominal spot gilt zero, 2 years, %')
    save('JP2Y', jp(), 'Japan MoF JGB 2-year reference, %')
    e = pd.read_csv(CACHE / 'eu2.csv', index_col='TIME_PERIOD', parse_dates=['TIME_PERIOD'])
    eu = c12.cleaned(e.OBS_VALUE)
    d = pd.read_csv(CACHE / 'wt3401.csv', skiprows=5, header=None, na_values='.', index_col=0,
                    parse_dates=[0])
    de = c12.cleaned(d[1])
    gap = (de - eu).dropna().abs() * 100
    save('EU2Y', pd.concat([de.loc[:'2004'], eu.loc['2005':]]),
         'Bundesbank WT3401 through 2004, ECB 2y AAA spot from 2005, %', gap)
    ca = pd.read_csv(CACHE / 'ca2latest.csv', parse_dates=['Date'], index_col='Date')
    assert ca.Source.tail(10).str.contains('BD.CDN.2YR', regex=False).all()
    save('CA2Y', c12.cleaned(ca.Value), 'BoC BD.CDN.2YR.DQ.YLD, public G8 macro archive, %')
    au, gap = aus()
    save('AU2Y', au, 'RBA F2, GACGB2 on business dates 20 May–30 Aug 2013, %', gap)
    real, gap = real_yield()
    save('US10R', real, 'US real 10y, Fed staff TIPSPY10 through 2002, H.15 indexed CMT then 2026 Treasury, %', gap)
    for cc in ('MYR', 'THB', 'PHP'):
        save('USD' + cc, *other_asia(cc))
    result = WORK / 'reference_coverage.csv'
    pd.DataFrame(rows).to_csv(result, index=False, float_format='%.12g')
    saved = CODE / result.name
    if saved.exists():
        assert saved.read_bytes() == result.read_bytes(), 'A source changed. Check the normalized reference marks.'


if __name__ == '__main__':
    build()
