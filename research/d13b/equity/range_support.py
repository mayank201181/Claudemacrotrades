"""Extra checks on the *scale* of excursions. Frozen cases and paths stay fixed.

Run after study.py. Only the two Shanghai archives supply a missing prior bar.
The two SX5E archives document a conflict, not a replacement for the D13 tape.
"""
import json
import numpy as np
import pandas as pd

import panel
from sources import CACHE, ROOT, URLS, acquire

EXTRA = {
    'sh_c.csv': 'https://raw.githubusercontent.com/hlzuo/DRL-for-QT/e11aae18f0a39d380e3637568a45e5b1e69ed080/data/train/SSE.csv',
    'sh_d.csv': 'https://raw.githubusercontent.com/stevenchen521/quant_ml/f7d5efc49c934724f97fcafacc560f4a35b24551/data/SH_index.csv',
    'stoxx_b.csv': 'https://raw.githubusercontent.com/NExTplusplus/4EBaseMetal/c7a5d74dd1ab954043595c3f9bce99b5ac163779/data/Financial%20Data/Indices/SX5E%20Index.csv',
    'stoxx_e.csv': 'https://raw.githubusercontent.com/GrayMan124/Nauczanie_maszynowe/645ae9ca8d4cd34f362947051fcf740d8662fbe0/Projekt/data/SX5E.csv',
}


def supplement(local):
    URLS.update(EXTRA)
    records = []
    for key in EXTRA:
        assert acquire(key)
        records.append(json.loads((CACHE/(key+'.metadata')).read_text()))
    panel.export(pd.DataFrame(records), 'range_sources')
    china = local['Shanghai']
    t = pd.Timestamp('2010-12-20')
    a = pd.read_csv(CACHE/'sh_c.csv', dtype={'trade_date':str})
    a.index = pd.to_datetime(a.trade_date, format='%Y%m%d')
    b = pd.read_csv(CACHE/'sh_d.csv', index_col='date', parse_dates=['date'])
    cols = ['close', 'high', 'low']
    assert pd.isna(china.loc[t, 'close'])
    assert np.allclose(a.loc[t, cols].astype(float), b.loc[t, cols].astype(float), atol=.001, rtol=0)
    # Verify instrument and clock using the nearest closes on both sides.
    for d in ('2010-12-17','2010-12-21'):
        for src in (a, b):
            assert abs(src.loc[d,'close'] - china.loc[d,'close']) < .005
    china.loc[t,cols] = b.loc[t,cols]
    sx = pd.read_csv(CACHE/'stoxx_b.csv', index_col='Index',parse_dates=['Index'])
    rolled = pd.read_csv(CACHE/'stoxx_e.csv', skipinitialspace=True, index_col=0)
    assert sx.loc['2009-12-31', 'SX5E'] == rolled.loc['01/01/10','Close']
    assert abs(local['Euro Stoxx 50'].loc['2009-12-31','close'] - sx.loc['2009-12-31','SX5E']) > 1
    assert abs(local['Euro Stoxx 50'].loc['2009-12-30','close'] - sx.loc['2009-12-30','SX5E']) < .01


def tape_set():
    h = panel.calendars()
    local = {k: panel.tape(s,v,h) for k,(s,v) in panel.EQUITY.items()}
    etfs = {s: panel.tape(s,'XNYS',h,adj=True) for s in panel.ETFS}
    supplement(local)
    fx, _, _ = panel.rates()
    usd = panel.dollarize(local, fx)
    # This is a reference-fix scale. There is no synchronous FX intraday bar.
    for name, src in local.items():
        if name in panel.FX:
            rate = usd[name].close / src.close
            usd[name][['high','low']] = src[['high','low']].mul(rate,axis=0)
    return {'D13':local,'Early 3+':local,'USD':usd,'ETFs':etfs}


def episode(e, legs, data):
    k = len(legs) // 2
    assert k > 0 and len(legs) == 2*k
    gaps, daily, last_valid, signed = [], [], [], []
    for leg in legs.itertuples():
        z = data[leg.asset].loc[:leg.last_dec].tail(101)
        assert z.index[-1] == pd.Timestamp(leg.last_dec) and len(z) >= 21
        px = z.close.iloc[-1]
        hl = ((z.high - z.low) / px * 100)
        window = hl.tail(20)
        daily.append(window.to_numpy())
        for d in window[window.isna()].index:
            gaps.append(dict(test=e.test, year=e.year, asset=leg.asset, date=d))
        # A different, explicitly labelled scale with a longer history when needed.
        v = hl.dropna().tail(20)
        last_valid.append(v.mean() if len(v) == 20 else np.nan)
        # Only an adjacent two-mark difference can enter. Skip any incomplete
        # pair, never drop a close before differencing. Require all names at k.
        direction = 1 if leg.side == 'worst' else -1
        chg = (z.close.diff() / px * 100 * direction).where(z.index.to_series().diff().dt.days <= 14)
        j = chg.iloc[1:].to_numpy()[::-1]
        signed.append(np.pad(j, (0,100-len(j)), constant_values=np.nan))
    prior = np.sum(signed, axis=0) / k
    paired = np.flatnonzero(np.isfinite(prior))[:20]
    close20 = np.mean(np.abs(prior[paired])) if len(paired) == 20 else np.nan
    assert close20 > 0
    # Each unavailable H-L contribution is nonnegative. Omitting it from
    # the sum, with the original divisor unchanged, gives a rigorous floor
    # for the same leg-range envelope. No bound on a simultaneous price.
    floor = np.nansum(daily) / (20*k)
    prev = np.sum(last_valid) / k
    assert np.isnan(np.sum(daily)) == bool(gaps)
    if np.isfinite(e.range20_pp):
        assert np.isclose(floor, e.range20_pp, rtol=1e-7) and not gaps
    if np.isfinite(e.abs_close20_pp):
        assert np.isclose(close20, e.abs_close20_pp, rtol=1e-6)
    return dict(test=e.test, year=e.year, adverse_pp=e.adverse_pp, favourable_pp=e.favourable_pp,
                scale='fixed daily FX mark' if e.test == 'USD' else 'native',
                missing_bars=len(gaps), total_bars=40*k,
                range_status='lower bound' if gaps else 'complete', range_or_floor_pp=floor,
                adverse_abs_x_or_ceiling=abs(e.adverse_pp)/floor if floor>0 else np.nan,
                favourable_x_or_ceiling=e.favourable_pp/floor if floor>0 else np.nan,
                last20_available_ranges_pp=prev, previous20_abs_close_pp=close20,
                prior_intervals_examined=int(paired[-1])+1, adverse_close_x=e.adverse_pp/close20,
                favourable_close_x=e.favourable_pp/close20), gaps


def main():
    tapes = tape_set()
    leg = pd.read_csv(ROOT/'leg_excursions.csv')
    risk = pd.read_csv(ROOT/'excursions.csv')
    out, missing = [], []
    for e in risk.itertuples():
        members = leg.loc[(leg.test==e.test)&(leg.year==e.year)]
        r, audit = episode(e,members,tapes[e.test])
        out.append(r)
        missing.extend(audit)
    frame = pd.DataFrame(out)
    assert len(frame) == len(risk) and not frame.duplicated(['test','year']).any()
    panel.export(frame, 'range_support')
    panel.export(pd.DataFrame(missing), 'range_gaps')
    print(frame[frame.test.eq('D13') & risk.condition_gap.gt(0)].to_string(index=False))


if __name__ == '__main__':
    main()
