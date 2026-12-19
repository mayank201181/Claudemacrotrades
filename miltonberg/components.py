"""Milton Berg-style component library: rare extremes in price, volume, breadth and volatility.

Every component is a boolean daily series on the S&P 500 calendar. Names follow the style of the NDR
component names printed in MB Edge reports (e.g. SP500_10DayROC_350DayMin)."""
import numpy as np, pandas as pd

def _roc(c, k):
    return c / c.shift(k) - 1

def index_components(tag, df, vol_ok=True, range_ok=True):
    """df: open/high/low/close/volume on the SPX calendar (NaN where the index did not exist)."""
    c = df['close']; out = {}
    have = c.notna()
    for k in (1, 3, 5, 10):
        r = _roc(c, k)
        for n in (150, 250, 350):
            mx = r.rolling(n, min_periods=n).max(); mn = r.rolling(n, min_periods=n).min()
            out[f'{tag}_{k}DayROC_{n}DayMax'] = (r >= mx) & (r > 0)
            out[f'{tag}_{k}DayROC_{n}DayMin'] = (r <= mn) & (r < 0)
    for k, lv in ((3, -0.07), (5, -0.05), (5, -0.08), (10, -0.10), (1, -0.045)):
        out[f'{tag}_{k}DayROC_Below_m{int(-lv*1000)/10:g}'] = _roc(c, k) <= lv
    for k, lv in ((5, 0.05), (5, 0.08), (10, 0.08), (2, 0.04)):
        out[f'{tag}_{k}DayROC_Above_{int(lv*1000)/10:g}'] = _roc(c, k) >= lv
    hi = c.rolling(252, min_periods=60).max()
    for x in (0.08, 0.10, 0.12, 0.15, 0.19):
        for held in (3, 5, 8):
            lo_n = c.rolling(held + 1).min()
            low_then = c.shift(held)
            dd_then = low_then / hi.shift(held) - 1
            # the low was set `held` days ago (lowest close of the last 60 days) and has held since
            low60 = c.rolling(60, min_periods=20).min().shift(held)
            out[f'{tag}_DECLINE_{int(x*100)}_HeldLow_{held}'] = (dd_then <= -x) & (low_then <= low60) & (lo_n >= low_then)
    up = (c > c.shift(1)).astype(float).where(have)
    out[f'{tag}_UP_8OutOf8'] = up.rolling(8).sum() == 8
    out[f'{tag}_UP_7OutOf8'] = up.rolling(8).sum() >= 7
    out[f'{tag}_DN_8OutOf9'] = up.rolling(9).sum() <= 1
    for n in (60, 126):
        out[f'{tag}_New{n}DayLow'] = c <= c.rolling(n, min_periods=n).min()
    out[f'{tag}_Up2Days_1.25'] = (_roc(c, 1) >= 0.0125) & (_roc(c, 1).shift(1) >= 0.0125)
    if vol_ok and 'volume' in df and df['volume'].notna().any():
        v = df['volume'].where(df['volume'] > 0)
        v5 = v.rolling(5).mean()
        for n in (200, 375):
            out[f'{tag}_5DayVol_{n}DayHigh'] = v5 >= v5.rolling(n, min_periods=n).max()
        out[f'{tag}_UpOnHigherVol'] = (c > c.shift(1)) & (v > v.shift(1) * 1.25)
    if range_ok:
        rng = (df['high'] - df['low'])
        loc = (c - df['low']) / rng.where(rng > 0)
        out[f'{tag}_RangeBelow_2'] = loc <= 0.02
        out[f'{tag}_RangeAbove_98'] = loc >= 0.98
    res = pd.DataFrame(out, index=df.index)
    return res.where(have, False).fillna(False).astype(bool)

def breadth_components(b):
    """b: adv, dec, upv, dnv (NYSE). NaN outside coverage."""
    out = {}
    have = b['adv'].notna()
    tot = b['upv'] + b['dnv'] + b.get('unchv', 0)
    net = (b['upv'] - b['dnv']).rolling(5).sum() / tot.rolling(5).sum() * 100
    out['NYSE_NetUpVol5_Below_m45'] = net <= -45
    out['NYSE_NetUpVol5_Below_m30'] = net <= -30
    out['NYSE_NetUpVol5_Above_35'] = net >= 35
    ratio5 = b['adv'].rolling(5).sum() / b['dec'].rolling(5).sum()
    out['NYSE_ReverseThrust5_Below_0.4'] = ratio5 < 0.40
    out['NYSE_Thrust5_Above_2'] = ratio5 > 2.0
    upd = b['upv'] / b['dnv'].where(b['dnv'] > 0)
    out['NYSE_10to1_UpVolDay'] = upd >= 10
    out['NYSE_9to1_DownVolDay'] = (b['dnv'] / b['upv'].where(b['upv'] > 0)) >= 9
    # Preserve missing ratios through the comparison so a gap resets the count.
    up10 = (upd >= 10).astype(float).where(upd.notna())
    out['NYSE_Two10to1_in10'] = up10.rolling(10).sum() >= 2
    ad = b['adv'] / (b['adv'] + b['dec'])
    # Pandas EWM carries its last value across missing rows. Seed each
    # contiguous run separately so the minimum needs ten fresh sessions.
    missing = ad.isna()
    runs = missing.ne(missing.shift()).cumsum()
    ema = ad.groupby(runs).transform(lambda run: run.ewm(span=10, adjust=False).mean())
    out['NYSE_ZweigThrust'] = (ema >= 0.615) & (ema.rolling(10).min() <= 0.40)
    trin = (b['adv'] / b['dec']) / (b['upv'] / b['dnv'])
    t10 = trin.rolling(10).mean()
    out['NYSE_TRIN10_Above_1.5'] = t10 >= 1.5
    out['NYSE_TRIN1_Above_3'] = trin >= 3
    res = pd.DataFrame(out, index=b.index)
    return res.where(have, False).fillna(False).astype(bool)

def vix_components(tag, c):
    out = {}
    r = c / c.shift(1) - 1
    out[f'{tag}_Up10Pct_2Days'] = (r >= 0.10) & (r.shift(1) >= 0.10)
    dev = c.rolling(3).mean() / c.rolling(45).mean() * 100
    out[f'{tag}_3_45_Dev_Above_135'] = dev >= 135
    out[f'{tag}_Above_40'] = c >= 40
    res = pd.DataFrame(out, index=c.index)
    return res.where(c.notna(), False).fillna(False).astype(bool)

def lagged(comp, cols, lag=5):
    return comp[cols].shift(lag).fillna(False).astype(bool).rename(columns=lambda x: f'{x}_{lag}DaysAgo')
