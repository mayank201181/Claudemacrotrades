"""Offline audit of §5. Add --raw to re-screen the local public cache.

No scan or report code is used. The raw pass shares only §4's audit reader for
SPX, Treasuries and HY. All pre-state windows below stop before the SOX jump.
"""
import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

CODE = Path(__file__).resolve().parent
CUT = '2026-12-17'
H = (5, 20, 60)


def check_ledger(s, p):
    h, t = s.iloc[:-1], s.iloc[-1]
    assert s.index.is_monotonic_increasing and s.index.is_unique and s.index[0] >= '2000'
    assert len(h) == 62 and (h.index < '2003').sum() == 44 and t.name == CUT
    assert s.jump.ge(7).all() and s.prior_dd.le(0).all()
    assert s.pre.equals(s.so_pre_date) and (s.pre < s.index).all() and (s.so_y2_date <= s.pre).all()
    assert (s.so_fx_21d_start < s.so_fx_5d_start).all() and (s.so_fx_5d_start < s.pre).all()
    assert (t.pre, round(t.jump, 2), round(t.prior_dd, 2), round(t.so_rv_ratio, 2)) == (
        '2026-12-16', 8.65, -6.32, 2.21)
    assert (t.so_above_50, t.so_above_200, t.so_y2_5_bp, t.so_y2_21_bp) == (0, 0, -7, -12)
    assert h.hy_bp.notna().all() and pd.isna(t.hy_bp) and h.hy_bp.eq(0).sum() == 1
    for k in H:
        valid = s.index < (CUT if k == 5 else '2026-11-23')
        end = s[f'end{k}']
        assert (end.notna() == valid).all() and (s[f'f{k}'].notna() == valid).all()
        assert (end[valid] > s.index[valid]).all() and (end[valid] <= CUT).all()

    joint = h[h.also_spx]
    assert (s.also_spx == s.index.isin(p.index)).all() and (p.also_sox == p.index.isin(s.index)).all()
    sp = p.loc[joint.index]
    assert joint.end20.equals(sp.end20) and joint.hy_bp.equals(sp.hy_bp)
    ratio = 100 * (joint.f20 - sp.f20) / (100 + sp.f20)
    assert (ratio.gt(0).sum(), round(ratio.median(), 2), round(ratio.mean(), 2)) == (9, 1.01, .01)
    assert (joint.prior_dd.gt(-10).sum(), joint.hy_bp.lt(0).sum(), round(joint.f20.min(), 2)) == (3, 14, -23.92)
    # Counts at +5/+20/+60, +20 advances, then the three SOX medians.
    for group, expected in [
        (h, (62, 61, 61, 32, 1.45, .35, -.09)),
        (h[h.hy_bp < 0], (43, 42, 42, 24, 2.25, 2.73, 5.34)),
        (h[h.hy_bp >= 0], (19, 19, 19, 8, -2.60, -2, -7.33)),
        (h[h.prior_dd > -10], (18, 18, 18, 9, 1.69, .31, 3.87)),
        (h[(h.prior_dd > -20) & (h.prior_dd <= -10)], (19, 19, 19, 9, -2.89, -1.03, -7.33)),
        (h[h.prior_dd <= -20], (25, 24, 24, 14, 2.96, 4.19, 3.88)),
        (joint, (16, 16, 16, 10, 2.70, 6.63, 17.79)),
        (h[~h.also_spx], (46, 45, 45, 22, -.84, -.08, -4.18)),
    ]:
        y = group[['f5', 'f20', 'f60']]
        assert (*y.count(), y.f20.gt(0).sum(), *y.median().round(2)) == expected


def check_raw(s, p):
    from t04_verify import daily_marks
    sp, ty, two, oas = daily_marks()
    raw = CODE.parent / 'work' / 'public_us' / 'SOX.json'
    data, = json.loads(raw.read_bytes(), parse_float=Decimal)['chart']['result']
    assert data['meta']['symbol'] == '^SOX'
    dates = [datetime.fromtimestamp(x, ZoneInfo('America/New_York')).date().isoformat()
             for x in data['timestamp']]
    prices = data['indicators']['quote'][0]['close']
    assert len(dates) == len(prices) and dates == sp.loc[dates[0]:].index.strftime('%Y-%m-%d').tolist()
    # Require exactly the same jump dates before and after rounding prices to cents.
    cents = np.array([round(100 * price) for price in prices])
    for values in (prices, cents):
        hits = [dates[i] for i in range(1, len(dates)) if dates[i] >= '2000'
                and 100 * values[i] >= 107 * values[i-1]]
        assert hits == list(s.index)
    assert list(cents[-2:]) == [936993, 1018003]

    for day, r in s.iterrows():
        i = dates.index(day)
        prev = cents[i-316:i]
        assert dates[i-1] == r.pre
        assert abs(100 * (cents[i] / prev[-1] - 1) - r.jump) < 1e-8
        assert abs(100 * (prev[-1] / max(prev[-21:]) - 1) - r.prior_dd) < 1e-8
        if day != CUT:
            assert oas[day] - oas[r.pre] == r.hy_bp
        else:
            assert day not in oas
        joint = 40 * (sp[day] - sp[r.pre]) >= sp[r.pre] and day in ty.index and ty[day] - ty.loc[:day].iloc[-2] >= 8
        assert r.also_spx == joint
        for k in H:
            if i+k >= len(dates):
                assert pd.isna(r[f'f{k}'])
                continue
            assert dates[i+k] == r[f'end{k}']
            assert abs(100 * (cents[i+k] / cents[i] - 1) - r[f'f{k}']) < 1e-8
            if k == 20 and joint:
                assert abs(100 * (sp[dates[i+k]] / sp[day] - 1) - p.at[day, 'f20']) < 1e-8

        front = two.loc[:r.pre]
        assert front.index[-1].date().isoformat() == r.so_y2_date
        for k in (5, 21, 63):
            move = 100 * (prev[k:] / prev[:-k] - 1)
            hist = move[-253:-1]
            z = (move[-1] - hist.mean()) / hist.std(ddof=1)
            assert abs(move[-1] - r[f'so_fx_{k}d_pct']) < 1e-8 and abs(z - r[f'so_z_{k}d']) < 1e-8
            if k != 63:
                assert dates[i-k-1] == r[f'so_fx_{k}d_start']
                assert front.iloc[-1] - front.iloc[-1-k] == r[f'so_y2_{k}_bp']
        for k in (50, 200):
            assert (prev[-1] > prev[-k:].mean()) == r[f'so_above_{k}']
        assert np.sign(prev[-1] - prev[-21]) == r.so_mom_20_sign
        for key, extreme in [('low', min(prev[-252:])), ('high', max(prev[-252:]))]:
            assert abs(100 * (prev[-1] / extreme - 1) - r[f'so_from_{key}_pct']) < 1e-8
        changes = np.diff(np.log(prev[-273:]))
        rv = np.lib.stride_tricks.sliding_window_view(changes, 20).std(axis=1, ddof=1)
        assert abs(rv[-1] / np.median(rv[:-1]) - r.so_rv_ratio) < 1e-8


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', action='store_true', help='Also verify against public files in work/public_us')
    args = parser.parse_args()
    sox, spx = (pd.read_csv(CODE / f't0{i}_events.csv', index_col='day0') for i in (5, 4))
    check_ledger(sox, spx)
    if args.raw:
        check_raw(sox, spx)
    print('D04 §5 verified · 62 historical events + 17 Dec marker ·', 'raw and ledger' if args.raw else 'ledger')
