"""Independent offline check for D04 §4. Use --raw after caching the public files.

No scan code is imported. The raw pass reads the two calendars separately,
re-screens prices and recomputes states using slices stopped before day 0.
"""
import argparse
import csv
import json
from datetime import datetime
from io import TextIOWrapper
from pathlib import Path
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

import numpy as np
import pandas as pd

CODE = Path(__file__).resolve().parent
CACHE = CODE.parent / 'work' / 'public_us'
CUT = pd.Timestamp('2026-12-17')
H = (1, 5, 20)


def check_ledger(events):
    h, t = events.iloc[:-1], events.iloc[-1]
    assert events.index.is_unique and events.index.is_monotonic_increasing
    assert t.name == CUT and len(h) == 64
    assert events.jump.ge(2.5).all() and events.dy.ge(8).all()
    assert h.loc[h.pre.ne(h.prior_y)].index.tolist() == [pd.Timestamp('2002-10-15')]
    assert (round(t.jump, 2), t.dy, t.y_high_gap) == (3.19, 9, 32)
    assert (t.sp_fx_5d_start, t.pre, t.prior_y) == ('2026-12-09', '2026-12-16', '2026-12-16')
    assert (round(t.sp_fx_5d_pct, 2), round(t.sp_rv_ratio, 2)) == (-3.91, 2.29)
    assert pd.isna(t.hy_bp) and pd.isna(t.first_touch)
    for p, pre in [('sp', 'pre'), ('ty', 'prior_y')]:
        assert events[p + '_pre_date'].equals(events[pre])
        assert (pd.to_datetime(events[pre]) < events.index).all()
        assert (events[p + '_y2_date'] <= events[pre]).all()
        pos = events.dropna(subset=[p + '_tff_net'])
        assert len(pos) == 18 and (pos[p + '_tff_date'] < pos[p + '_tff_release']).all()
        assert (pos[p + '_tff_release'] <= pos[pre]).all()
        assert t[p + '_tff_date'] == '2026-12-14' and t[p + '_tff_release'] == '2026-12-16'
        assert (t[p + '_y2_5_bp'], t[p + '_y2_21_bp']) == (-7, -12)
    assert (t.sp_tff_net, t.ty_tff_net) == (-158377, -2583067)
    assert (round(t.sp_tff_pctile, 1), round(t.ty_tff_pctile, 2)) == (99.7, .96)
    for p in ('', 'y'):
        for k in H:
            end = p + 'end' + str(k)
            assert (pd.to_datetime(h[end]) > h.index).all() and h[end].max() < t.pre
            assert pd.isna(t[end]) and pd.isna(t[p + 'f' + str(k)])
    for k in (5, 20):
        assert (h.first_touch.le(k) == h[f'touch{k}']).all() and pd.isna(t[f'touch{k}'])
    assert [h[f'end{k}'].ne(h[f'yend{k}']).sum() for k in H] == [2, 4, 11]
    outcomes = [f'{p}f{k}' for p in ('', 'y') for k in H]
    # n, full retracements by +5/+20 and the six day-0 anchored medians.
    assert h[outcomes].notna().all().all()
    for g, expected in [
        (h, (64, 19, 29, -.11, .21, 1.72, -1, -4, -4.5)),
        (h[h.y_high_gap <= 50], (8, 2, 4, -.85, -.88, .09, -1, -2, -23.5)),
        (h[h.y_high_gap > 50], (56, 17, 25, .04, .32, 1.72, -.5, -4, -3.5)),
        (h[h.hy_bp < 0], (55, 15, 23, -.17, .67, 2.44, -1, -1, -1)),
        (h[h.hy_bp > 0], (9, 4, 6, .53, -2.73, -2.29, 2, -18, -39)),
    ]:
        actual = [len(g), g.touch5.sum(), g.touch20.sum(), *np.median(g[outcomes], axis=0)]
        np.testing.assert_allclose(actual, expected, rtol=0, atol=.005)
    assert sum((h.index.year == 2008) & (h.hy_bp > 0)) == 6
    assert round(h.f20.mean(), 2) == -.24 and round(h.f20.min(), 2) == -25.06
    assert (h.f20.idxmin(), h.loc[h.f20.idxmin(), 'end20']) == (pd.Timestamp('2008-09-19'), '2008-10-17')


def daily_marks():
    data, = json.loads((CACHE / 'SPX.json').read_bytes())['chart']['result']
    assert data['meta']['symbol'] == '^GSPC'
    date = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    sp = pd.Series(data['indicators']['quote'][0]['close'], index=pd.to_datetime(date.date))
    sp = (100 * sp.loc[:CUT]).round().astype(int)  # cents
    assert sp.index.is_unique and sp.index.is_monotonic_increasing
    assert sp.iloc[-2:].tolist() == [697408, 719660]

    # Parse SDMX observations by series and attribute name, ignoring missing marks.
    marks = {'Y2': {}, 'Y10': {}}
    with ZipFile(CACHE / 'h15.zip') as archive, archive.open('H15_data.xml') as stream:
        for _, el in iterparse(stream):
            if not el.tag.endswith('}Series'):
                continue
            tenor = el.get('MATURITY')
            if tenor in marks and el.get('INSTRUMENT') == 'TCMNOM' and el.get('FREQ') == '9':
                marks[tenor] = {x.get('TIME_PERIOD'): float(x.get('OBS_VALUE'))
                                for x in el if x.get('OBS_STATUS') == 'A'}
            el.clear()
    rates = pd.DataFrame(marks)
    rates.index = pd.to_datetime(rates.index)
    official = pd.read_csv(CACHE / 'treasury.csv', index_col='Date', parse_dates=['Date'], date_format='%m/%d/%Y')
    rates = rates.reindex(rates.index.union(official.index)).sort_index()
    rates.loc[official.index] = official[['2 Yr', '10 Yr']].to_numpy()
    rates = (100 * rates.loc['1988':CUT]).round().astype(int)  # bp
    assert rates.Y10.tail(2).tolist() == [490, 499] and rates.Y2.tail(2).tolist() == [471, 481]
    oas = {r['date']: round(float(r['value']) * 100)
           for r in json.loads((CACHE / 'hy_archive.json').read_bytes()) if r['value'] != '.'}
    with (CACHE / 'hy_update.csv').open() as stream:
        for row in csv.DictReader(stream):
            if not row['BAMLH0A0HYM2']:
                continue
            k, v = row['observation_date'], round(float(row['BAMLH0A0HYM2']) * 100)
            assert k not in oas or v == oas[k]
            oas[k] = v
    assert max(oas) == '2026-12-16' and oas[max(oas)] == 389
    return sp, rates.Y10, rates.Y2, oas


def funds():
    release = pd.read_csv(CACHE.parent / 'c12' / 'code' / 'tff_calendar.csv',
                          index_col='position_date').usable_ny.to_dict()
    codes = {'13874A': 'sp', '043602': 'ty'}
    records = {}
    for name in ['back.zip', *[f'tff{y}.zip' for y in range(2010, 2027)]]:
        with ZipFile(CACHE / name) as z, TextIOWrapper(z.open(z.namelist()[0]), encoding='latin-1') as f:
            for row in csv.DictReader(f):
                code = row['CFTC_Contract_Market_Code'].strip()
                if code not in codes:
                    continue
                day = datetime.strptime(row['As_of_Date_In_Form_YYMMDD'].strip(), '%y%m%d').date().isoformat()
                if day > '2026-12-14':
                    continue
                gate = '2010-12-03' if day < '2010-07-20' else release[day]
                net = int(float(row['Lev_Money_Positions_Long_All']) - float(row['Lev_Money_Positions_Short_All']))
                records.setdefault(day, {'gate': gate})[codes[code]] = net
    return pd.DataFrame.from_dict(records, orient='index').sort_index()


def check_state(row, prefix, series, two, net):
    # Both legs use only information through their own previous observation.
    prev = series[series.index < row.name].tail(316)
    x = prev.to_numpy(float)
    pre = row[prefix + '_pre_date']
    assert pre == prev.index[-1].date().isoformat()
    v = row.filter(like=prefix + '_').rename(index=lambda key: key[len(prefix) + 1:])
    is_rate = prefix == 'ty'
    front = two.loc[:pre]
    assert v.y2_date == front.index[-1].date().isoformat()
    for k in (5, 21, 63):
        move = x[k:] - x[:-k] if is_rate else 100 * (x[k:] / x[:-k] - 1)
        hist = move[-253:-1]
        z = (move[-1] - hist.mean()) / hist.std(ddof=1)
        np.testing.assert_allclose([move[-1], z], [v[f'fx_{k}d_pct'], v[f'z_{k}d']], atol=1e-8)
        if k != 63:
            assert v[f'fx_{k}d_start'] == prev.index[-k-1].date().isoformat()
            assert v[f'y2_{k}_bp'] == front.iloc[-1] - front.iloc[-1-k]
    for k in (50, 200):
        assert v[f'above_{k}'] == (x[-1] > x[-k:].mean())
    assert v.mom_20_sign == np.sign(x[-1] - x[-21])
    for key, extreme in [('high', max(x[-252:])), ('low', min(x[-252:]))]:
        move = x[-1] - extreme if is_rate else 100 * (x[-1] / extreme - 1)
        np.testing.assert_allclose(v[f'from_{key}_pct'], move, atol=1e-8)
    diff = np.diff(x if is_rate else np.log(x))
    rv = np.std(np.lib.stride_tricks.sliding_window_view(diff[-272:], 20), axis=1, ddof=1)
    np.testing.assert_allclose(v.rv_ratio, rv[-1] / np.median(rv[:-1]), atol=1e-8)

    available = net.loc[net.gate.le(pre), prefix]
    if available.empty:
        assert v[['tff_date', 'tff_release', 'tff_net', 'tff_pctile', 'tff_change']].isna().all()
        return
    assert v.tff_date == available.index[-1] and v.tff_release == net.at[v.tff_date, 'gate']
    assert v.tff_net == available.iloc[-1] and v.tff_change == available.iloc[-1] - available.iloc[-2]
    lower = (pd.Timestamp(v.tff_date) - pd.DateOffset(years=3)).date().isoformat()
    window = available[available.index > lower]
    rank = 50 * ((window < v.tff_net).sum() + (window <= v.tff_net).sum()) / len(window)
    if len(window) >= 52:
        assert abs(rank - v.tff_pctile) < 1e-6
    else:
        assert pd.isna(v.tff_pctile)


def check_sources(events):
    sp, ty, two, oas = daily_marks()
    net = funds()
    # Compare in integer cents and bp, before intersecting the two calendars.
    days = sp.index[(sp.index.year >= 1990) & (40 * sp.diff() >= sp.shift())]
    assert days.intersection(ty.index[ty.diff() >= 8]).equals(events.index)
    for day, row in events.iterrows():
        i, j = sp.index.get_loc(day), ty.index.get_loc(day)
        assert row.dy == ty.iloc[j] - ty.iloc[j-1]
        assert abs(row.jump - 100 * (sp.iloc[i] / sp.iloc[i-1] - 1)) < 1e-8
        assert row.y_high_gap == ty.loc[day - pd.Timedelta(days=363):day].max() - ty.at[day]
        check_state(row, 'sp', sp, two, net)
        check_state(row, 'ty', ty, two, net)
        if day == CUT:
            continue
        assert row.hy_bp == oas[day.date().isoformat()] - oas[row.pre]
        path = sp.iloc[i+1:i+21].to_numpy()
        hit = np.flatnonzero(path <= sp.iloc[i-1])
        assert (row.first_touch == hit[0] + 1) if len(hit) else pd.isna(row.first_touch)
        for k in H:
            assert row[f'end{k}'] == sp.index[i+k].date().isoformat()
            assert row[f'yend{k}'] == ty.index[j+k].date().isoformat()
            assert row[f'yf{k}'] == ty.iloc[j+k] - ty.iloc[j]
            assert abs(row[f'f{k}'] - 100 * (path[k-1] / sp.iloc[i] - 1)) < 1e-8


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', action='store_true', help='Verify all event and state calculations from the local cache')
    args = parser.parse_args()
    data = pd.read_csv(CODE / 't04_events.csv', parse_dates=['day0'], index_col='day0')
    check_ledger(data)
    if args.raw:
        check_sources(data)
    print('D04 §4 verified · 64 historical events + 17 Dec marker ·', 'raw and ledger' if args.raw else 'ledger')
