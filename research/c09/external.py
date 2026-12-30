"""Download public OECD survey and BIS currency inputs to the private workspace."""
from __future__ import annotations

import argparse
import pandas as pd
import requests

from protocol import HERE, REF, WORK, digest


AREAS = dict(zip('AU BR CA CH CL CN DE ES FR GB HK ID IN IT JP KR MX MY NL NO NZ PH SE SG TH TW US VN ZA XM'.split(),
                 ('AUS BRA CAN CHE CHL CHN DEU ESP FRA GBR HKG IDN IND ITA JPN KOR MEX MYS NLD NOR '
                  'NZL PHL SWE SGP THA TWN USA VNM ZAF EMU').split(), strict=True))
URL = {
    'bci': 'https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,4.1/.M.BCICP......?format=csvfile',
    'bisall': 'https://stats.bis.org/api/v1/data/WS_EER/D.N.B.' + '+'.join(AREAS) + '?format=csv',
}
CUT = pd.Timestamp('2026-12-16')


def source(key, fetch):
    p = WORK / 'sources' / (key + '.csv')
    if not p.exists() and fetch:
        p.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(URL[key], timeout=180)
        r.raise_for_status()
        p.write_bytes(r.content)
    return pd.read_csv(p, float_precision='round_trip'), digest(p)


def run(fetch):
    target = WORK / 'inputs'
    target.mkdir(parents=True, exist_ok=True)
    rows = []
    b, bs = source('bci', fetch)
    countries = pd.read_csv(REF / 'market_map.csv').economy
    b = b[(b.MEASURE == 'BCICP') & (b.UNIT_MEASURE == 'IX') & (b.FREQ == 'M') &
          (b.ADJUSTMENT == 'AA') & (b.TRANSFORMATION == 'IX') & (b.METHODOLOGY == 'H') &
          b.REF_AREA.isin(countries) & b.OBS_VALUE.notna()].copy()
    months = pd.PeriodIndex(b.TIME_PERIOD, freq='M')
    out = pd.DataFrame(dict(series='BCI_'+b.REF_AREA, date=months.to_timestamp('M'),
                            available=(months + 4).to_timestamp(), value=b.OBS_VALUE, eligible=0))
    out = out[out.available <= CUT].sort_values(['series', 'date'])
    assert not out.duplicated(['series', 'date']).any()
    assert {'BCI_'+k for k in ['DEU','JPN','GBR','KOR','CHN']} <= set(out.series)
    out.to_csv(target / 'bci.csv', index=False)
    for key, q in out.groupby('series'):
        rows.append(dict(series=key, first=q.date.min().date(), last=q.date.max().date(), n=len(q),
                         clock='Revised, three full months then day one', url=URL['bci'], sha256=bs))

    f, fs = source('bisall', fetch)
    assert set(f.FREQ) == {'D'} and set(f.EER_TYPE) == {'N'} and set(f.EER_BASKET) == {'B'}
    assert set(f.REF_AREA) <= AREAS.keys()
    f['date'] = pd.to_datetime(f.TIME_PERIOD)
    f['iso'] = f.REF_AREA.map(AREAS)
    panel = f.pivot(index='date', columns='iso', values='OBS_VALUE').sort_index().loc[:CUT]
    assert ((panel > 0) | panel.isna()).all().all()
    assert {'AUS', 'CAN', 'JPN', 'GBR', 'EMU', 'USA'} <= set(panel.columns)
    # Retain observed weekday index fixings. A weekend does not create a synthetic bar.
    panel = panel[panel.index.weekday < 5]
    panel.to_csv(target / 'neer.csv')
    for key, q in panel.items():
        q = q.dropna()
        rows.append(dict(series='NEER_'+key, first=q.index.min().date(), last=q.index.max().date(),
                         n=len(q), clock='BIS broad nominal daily index, reference day', url=URL['bisall'], sha256=fs))
    ledger = HERE / 'external_sources.csv'
    body = pd.DataFrame(rows).to_csv(index=False).encode()
    if ledger.exists() and ledger.read_bytes() != body:
        raise ValueError('Archive changed. Recover pinned captures for this historical study.')
    ledger.write_bytes(body)
    print('OECD panel', out.series.nunique(), len(out), 'BIS currencies', panel.shape[1], 'dates', len(panel))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fetch', action='store_true')
    run(ap.parse_args().fetch)
