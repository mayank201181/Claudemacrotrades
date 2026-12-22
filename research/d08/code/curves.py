"""Additional public reference marks for D08.

The pinned C12 parsers determine which tenors, units and dates to read. A
source change can affect a monthly change even if the two series overlap.
"""
from hashlib import sha256
import sys

import numpy as np
import pandas as pd

from sources import CACHE, CODE, OUTPUT, WORK, C12, END, verify

sys.path.insert(0, str(C12))
import rates as c12

c12.CACHE = CACHE
c12.END = END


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
    result = WORK / 'reference_coverage.csv'
    pd.DataFrame(rows).to_csv(result, index=False, float_format='%.12g')
    saved = CODE / result.name
    if saved.exists():
        assert saved.read_bytes() == result.read_bytes(), 'A source changed. Check the normalized reference marks.'


if __name__ == '__main__':
    build()
