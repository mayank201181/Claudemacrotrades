"""Observed adverse closes and same-clock FX cross-checks for the two holiday leans.

No stops or intraday paths are inferred. The base date is included so an adverse
excursion of zero means no close was against the direction. Keep raw USDKRW
percentage change separate from a KRW investor's long-won USD return. The basket
is the equal-USD-weight arithmetic mean of the simple dollar returns of the three
other national currencies requested in the holiday panel, with no rebalancing.
"""
import re

import numpy as np
import pandas as pd

from common import price
from inputs import CACHE


def noon(tag):
    payload = (CACHE / (tag + '.htm')).read_text()
    units = dict(ko='South Korean won per U.S. dollar', ja='Japanese yen per U.S. dollar',
                 eu='U.S. dollars per EU euro', al='U.S. dollars per Australian dollar')
    assert units[tag] in payload
    days, values = zip(*re.findall(
        r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)', payload))
    s = pd.Series(np.asarray(values, float), index=pd.to_datetime(days, format='%d-%b-%y'))
    s = s.sort_index().loc['2000-01-01':'2026-12-11']
    assert s.index.is_unique and s.gt(0).all()
    return 1 / s if tag in ('ko', 'ja') else s


def build():
    h = pd.read_csv('code/holiday_windows.csv', parse_dates=['pre', 'j1_date', 'j10_date'])
    krw = price('USDKRW')
    fx = pd.concat({c: noon(k) for c, k in [('KRW','ko'), ('JPY','ja'), ('EUR','eu'), ('AUD','al')]}, axis=1)
    fx = fx.loc[:'2026-01-31']
    assert np.allclose(1 / fx.KRW.dropna(), krw.loc[:'2026-01-31'])
    checks = []
    for name in ('USDKRW', 'Gold'):
        prices = price(name)
        if name == 'Gold':
            prices = prices.drop(pd.Timestamp('2007-01-02'))
        for r in h[(h.asset == name) & (h.dec_year < 2026)].itertuples():
            base = r.pre
            end = r.j1_date if name == 'USDKRW' else r.j10_date
            moves = (prices.loc[base:end] / prices.at[base] - 1) * 100
            assert np.isclose(moves.iloc[-1], r.j1 if name == 'USDKRW' else r.j10)
            adverse = moves if name == 'USDKRW' else -moves
            row = dict(asset=name, dec_year=r.dec_year, pre=base, end=end, horizon=1 if name == 'USDKRW' else 10,
                       sessions=len(moves) - 1, ma50=r.ma50, ma200=r.ma200, mtd=r.mtd,
                       move_pct=moves.iloc[-1], adverse_pct=adverse.max(), adverse_date=adverse.idxmax(),
                       favorable_pct=-adverse.min(), favorable_date=adverse.idxmin())
            if name == 'USDKRW':
                # Civil dates, not backdated CPI release times. The 30 Dec NY
                # noon observation precedes the scheduled 31 Dec 2026 Korea CPI.
                cutoff = prices.loc[base:f'{r.dec_year}-12-30'].index[-1]
                last = prices.loc[str(r.dec_year)].index[-1]
                row['to30_date'] = cutoff
                row['to30_pct'] = moves.loc[cutoff]
                row['lastdec_date'] = last
                row['lastdec_pct'] = moves.loc[last]
                row['lastdec_to_jan1_pct'] = 100 * (prices[end] / prices[last] - 1)
                levels = fx.loc[[base, end]]
                assert levels.notna().all().all()
                change = 100 * (levels.iloc[1] / levels.iloc[0] - 1)
                row.update({k + '_usd_pct': change[k] for k in change.index})
                row['peer_mean_pct'] = change.drop('KRW').mean()
                row['krw_less_peers_pp'] = change.KRW - row['peer_mean_pct']
                assert abs((change.KRW / 100 + 1) * (1 + row['move_pct']/100) - 1) < 1e-8
            checks.append(row)
    out = pd.DataFrame(checks)
    assert len(out) == 52
    out.to_csv('code/holiday_paths.csv', index=False, float_format='%.10g')
    return out


if __name__ == '__main__':
    p = build()
    for key, group in p.groupby('asset'):
        own = group.ma50 if key == 'Gold' else group.ma200
        for side in [0, 1]:
            g = group[own == side]
            print(key, side, len(g), 'median', g.move_pct.median(),
                  'adverse closes, median / worst', g.adverse_pct.median(), g.adverse_pct.max(),
                  'adverse >=1%', sum(g.adverse_pct >= 1))
            if key == 'USDKRW':
                print('KRW outperformed', sum(g.krw_less_peers_pp > 0),
                      'median pp', g.krw_less_peers_pp.median())
