"""A49 signal catalogue and causal bar-by-bar evaluation.

The frozen Markdown table is the source of names, definitions and scope.
Direction flags are signed int8. A zero is inactive (also during warm-up);
the indicator panel retains NaN wherever a reading is unavailable.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd


_DEFINITIONS = Path(__file__).with_name("definitions.md")
_TREND_FILTERS = {
    "with_sma": ("with SMA 200", "The signal direction must agree with close minus the 200-bar SMA."),
    "against_sma": ("against SMA 200", "The signal direction must oppose close minus the 200-bar SMA."),
    "with_ts": ("with 12M momentum", "The signal direction must agree with the 252-session or 52-week close change."),
    "against_ts": ("against 12M momentum", "The signal direction must oppose the 252-session or 52-week close change."),
}
_TERCILES = {1: "lower", 2: "middle", 3: "upper"}


@lru_cache(maxsize=2)
def catalogue(timeframe):
    """Map rule IDs to immutable-in-practice presentation and study metadata."""
    if timeframe not in ("D", "W"):
        raise ValueError("timeframe must be D or W")
    entries = {}
    for line in _DEFINITIONS.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith("| id |"):
            continue
        key, name, family, scope, kind, directions, definition = (
            part.strip() for part in line.strip("|").split("|")
        )
        if timeframe not in scope:
            continue
        entries[key] = dict(
            name=name, family=family, definition=definition, kind=kind,
            directions={"BOTH": (1, -1), "LONG": (1,), "SHORT": (-1,)}[directions],
            bar_pattern=(family == "bar"), scaled=False,
        )
    for key, entry in list(entries.items()):
        if entry["family"] == "tsmom":
            entries[key + "__vol"] = {
                **entry, "name": entry["name"] + ", vol-scaled", "scaled": True,
                "definition": entry["definition"] + " Scale exposure by target over trailing realized volatility, capped at 3; require a positive finite volatility.",
            }
    for key, entry in list(entries.items()):
        if entry["family"] in ("bar", "oscillator"):
            for suffix, (label, detail) in _TREND_FILTERS.items():
                entries[key + "__" + suffix] = {
                    **entry, "name": entry["name"] + ", " + label,
                    "definition": entry["definition"] + " " + detail,
                }
        for level, label in _TERCILES.items():
            entries[f"{key}__atr{level}"] = {
                **entry, "name": entry["name"] + ", " + label + " ATR tercile",
                "definition": entry["definition"] + " Require the " + label + " tercile of the trailing ATR20 percentile.",
            }
    return entries


def _smooth(series, length, alpha):
    """EMA or Wilder smoother with an arithmetic-mean seed after each gap."""
    values = series.to_numpy(dtype=float)
    result = np.full(len(values), np.nan)
    # pandas' EWM updates recursively from the first element, so replace each
    # contiguous run's first N elements by its single true warm-up seed.
    valid = np.isfinite(values)
    boundaries = np.flatnonzero(np.diff(np.r_[False, valid, False]))
    for start, end in boundaries.reshape(-1, 2):
        if end - start < length:
            continue
        first = start + length - 1
        seeded = values[first:end].copy()
        seeded[0] = values[start:first + 1].mean()
        result[first:end] = pd.Series(seeded).ewm(alpha=alpha, adjust=False).mean().to_numpy()
    return pd.Series(result, index=series.index)


def _wilder(series, period):
    return _smooth(series, period, 1 / period)


def _ema(series, period):
    return _smooth(series, period, 2 / (period + 1))


def _rsi(close, length):
    changes = close.diff()
    gain = _wilder(changes.clip(lower=0), length)
    loss = _wilder((-changes).clip(lower=0), length)
    total = gain + loss
    return (100 * gain / total).mask(total.eq(0), 50)


def _tr_and_adx(high, low, close):
    previous = close.shift()
    ranges = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1)
    tr = ranges.max(axis=1).where(high.notna() & low.notna())
    up, down = high.diff(), -low.diff()
    valid_dm = up.notna() & down.notna()
    plus = up.where((up > down) & (up > 0), 0).where(valid_dm)
    minus = down.where((down > up) & (down > 0), 0).where(valid_dm)
    # Start DM and smoothed TR on the same first valid pair of bars.
    atr14 = _wilder(tr.where(valid_dm), 14)
    plus_di = (100 * _wilder(plus, 14) / atr14).mask(atr14.eq(0), 0)
    minus_di = (100 * _wilder(minus, 14) / atr14).mask(atr14.eq(0), 0)
    total = plus_di + minus_di
    dx = (100 * (plus_di - minus_di).abs() / total).mask(total.eq(0), 0)
    return _wilder(tr, 20), _wilder(dx, 14), np.sign(plus_di - minus_di)


def _flag(long_side, short_side):
    return long_side.fillna(False).astype("int8") - short_side.fillna(False).astype("int8")


def _cross(a, b=0):
    difference = a - b
    previous = difference.shift()
    return _flag((difference > 0) & (previous <= 0), (difference < 0) & (previous >= 0))


def _extremes52(high, low, timeframe, previous):
    if timeframe == "W":
        if previous:
            high, low = high.shift(), low.shift()
        return high.rolling(52).max(), low.rolling(52).min()
    closed = "left" if previous else "right"
    rh = high.rolling("364D", closed=closed)
    rl = low.rolling("364D", closed=closed)
    expected = pd.Series(1., index=high.index).rolling("364D", closed=closed).count()
    full_span = high.index >= high.index[0] + pd.Timedelta(days=364) if len(high) else False
    hh = rh.max().where(full_span & rh.count().eq(expected))
    ll = rl.min().where(full_span & rl.count().eq(expected))
    return hh, ll


def _break_setup(setup, high, low, close):
    """First close outside the most recent unconsumed setup in at most 3 bars."""
    s = setup.eq(1).to_numpy(dtype=bool)
    h, l, c = (v.to_numpy(dtype=float) for v in (high, low, close))
    result = np.zeros(len(s), dtype=np.int8)
    active = -1
    for t in range(len(s)):
        if active >= 0 and t - active <= 3:
            if c[t] > h[active]:
                result[t], active = 1, -1
            elif c[t] < l[active]:
                result[t], active = -1, -1
        if s[t]:
            active = t
    return pd.Series(result, index=close.index)


def compute(bars, timeframe, *, with_readiness=False):
    """Return indicators and signed flags with one row per input bar.

    Input must be chronological, with unique session dates and a lowercase
    close. Optional high/low/open may be missing. Yield bars must be in basis
    points and have bars.attrs['asset_class'] == 'Rates'. If with_readiness is
    true, also return a boolean frame distinguishing evaluable from unavailable.
    """
    metadata = catalogue(timeframe)
    if not isinstance(bars.index, pd.DatetimeIndex):
        raise ValueError("bars require a DatetimeIndex")
    if bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
        raise ValueError("session dates must be unique and strictly increasing")
    if "close" not in bars:
        raise ValueError("bars require a close column")
    prices = bars.reindex(columns=["high", "low", "close"]).astype(float).replace([np.inf, -np.inf], np.nan)
    high, low, close = (prices[key] for key in prices)
    sma50 = close.rolling(50).mean()
    sma200 = close.rolling(200).mean()
    ema20, ema50 = _ema(close, 20), _ema(close, 50)
    atr20, adx, adx_direction = _tr_and_adx(high, low, close)
    positive_atr = atr20.where(atr20 > 0)
    rsi2, rsi14 = _rsi(close, 2), _rsi(close, 14)
    macd_line = _ema(close, 12) - _ema(close, 26)
    signal_line = _ema(macd_line, 9)
    bands_mean = close.rolling(20).mean()
    bands_sd = close.rolling(20).std(ddof=0)
    upper, lower = bands_mean + 2 * bands_sd, bands_mean - 2 * bands_sd
    bandwidth = (upper - lower) / bands_mean.abs().replace(0, np.nan)
    if bars.attrs.get("asset") in {"US2Y10Y", "US2Y30Y", "US5Y30Y"}:
        # On whole-bp Treasury spreads, rank by the equivalent squared
        # width / 16. Integer moments keep exact ties equal. A fractional
        # quote or zero bp sum keeps existing availability semantics.
        bp = close.round().where((close - close.round()).abs() <= 1e-8)
        total, squares = bp.rolling(20).sum(), bp.pow(2).rolling(20).sum()
        ratio = (20 * squares - total.pow(2)) / total.pow(2).replace(0, np.nan)
        bandwidth = ratio.where(ratio.notna(), bandwidth.pow(2) / 16)
    rank_window = 250 if timeframe == "D" else 52
    bb_pct = 100 * bandwidth.rolling(rank_window).rank(pct=True)
    atr_pct = 100 * atr20.rolling(rank_window).rank(pct=True)
    atr_tercile = (1. + (atr_pct > 100/3).astype(int) + (atr_pct > 200/3).astype(int)).where(atr_pct.notna())
    is_rate = str(bars.attrs.get("asset_class", "")).lower() == "rates"
    if is_rate:
        changes = close.diff()
        target = 100.0
    else:
        changes = close.diff() / close.shift().abs().replace(0, np.nan)
        target = .10
    periods, annual = (63, 252) if timeframe == "D" else (13, 52)
    realized_vol = changes.rolling(periods).std(ddof=1) * np.sqrt(annual)
    vol_scale = (target / realized_vol.where(realized_vol > 0)).clip(upper=3)
    vol_scale = vol_scale.where(np.isfinite(vol_scale))

    prior_h, prior_l = high.shift(), low.shift()
    span = high - low
    narrow = {}
    for n in (4, 7):
        minimum = span.shift().rolling(n-1).min()
        narrow[n] = (span < minimum).astype(float).where(span.notna() & minimum.notna())
    inside_valid = high.notna() & low.notna() & prior_h.notna() & prior_l.notna()
    inside = ((high < prior_h) & (low > prior_l)).astype(float).where(inside_valid)
    squeeze = (bb_pct <= 10).astype(float).where(bb_pct.notna())
    high52, low52 = _extremes52(high, low, timeframe, previous=False)
    prior_high52, prior_low52 = _extremes52(high, low, timeframe, previous=True)
    mom12 = np.sign(close - close.shift(252 if timeframe == "D" else 52))
    trend_state = np.sign(close - sma200)
    ind = pd.DataFrame({
        "above50": np.sign(close - sma50), "above200": trend_state, "tsmom12": mom12,
        "adx14": adx, "adx_dir": adx_direction, "rsi14": rsi14,
        "macd": np.sign(macd_line - signal_line), "nr4": narrow[4], "nr7": narrow[7],
        "inside": inside, "bb_pct": bb_pct, "atr_pct": atr_pct,
        "high52_atr": (high52 - close) / positive_atr,
        "low52_atr": (close - low52) / positive_atr, "atr20": atr20,
        "atr_tercile": atr_tercile, "trend_state": trend_state, "vol_scale": vol_scale,
    }, index=bars.index)

    flags = {}
    def add(key, value):
        if key in metadata:
            flags[key] = value.fillna(0).astype("int8")

    for length, sma in ((50, sma50), (200, sma200)):
        add(f"sma{length}_state", np.sign(close - sma))
        add(f"sma{length}_cross", _cross(close, sma))
    add("golden_death", _cross(sma50, sma200))
    add("ema20_50", _cross(ema20, ema50))
    for n in (20, 55):
        add(f"donchian{n}", _flag(close > prior_h.rolling(n).max(), close < prior_l.rolling(n).min()))
    add("breakout52w", _flag(close > prior_high52, close < prior_low52))
    add("adx14", adx_direction.where(adx > 25, 0))
    for n, lag in ((1, 21), (3, 63), (6, 126), (12, 252)):
        add(f"ts{n}", np.sign(close - close.shift(lag)))
    add("ts12_skip1", np.sign(close.shift(21) - close.shift(252)))
    add("macd_signal", _cross(macd_line, signal_line))
    add("macd_zero", _cross(macd_line))
    add("rsi14_exit", _flag((rsi14 > 30) & (rsi14.shift() <= 30), (rsi14 < 70) & (rsi14.shift() >= 70)))
    add("rsi2", _flag(rsi2 < 5, rsi2 > 95))
    add("roc10", np.sign(close - close.shift(10)))
    add("bb_out", _flag(close < lower, close > upper))
    in_band = (close >= lower) & (close <= upper)
    add("bb_reentry", _flag(in_band & (close.shift() < lower.shift()), in_band & (close.shift() > upper.shift())))
    distance = (close - sma50) / positive_atr
    add("sma50_stretch", _flag(distance < -3, distance > 3))
    prior5 = close.shift().rolling(5)
    z = (close - prior5.mean()) / prior5.std(ddof=0).replace(0, np.nan)
    add("z5", _flag(z < -2, z > 2))
    for key, setup in (("inside", inside), ("nr4", narrow[4]), ("nr7", narrow[7]), ("squeeze", squeeze)):
        if key + "_long" in metadata:
            add(key + "_long", setup)
            add(key + "_short", -setup)
            add(key + "_break", _break_setup(setup, high, low, close))
    add("outside", _flag((low < prior_l) & (close > prior_h), (high > prior_h) & (close < prior_l)))
    add("key_reversal", _flag((low < prior_l) & (close > close.shift()), (high > prior_h) & (close < close.shift())))
    reclaim = (close > prior_l) & (close < prior_h)
    add("sweep_long", (low < prior_l) & reclaim)
    add("sweep_short", -((high > prior_h) & reclaim).astype("int8"))
    add("weekly_prior", _flag(close > prior_h, close < prior_l))
    add("higher_lows", (low > prior_l) & (prior_l > low.shift(2)))
    add("lower_highs", -((high < prior_h) & (prior_h < high.shift(2))).astype("int8"))
    # Catalogue order ensures that each parent exists before its derivatives.
    for key in metadata:
        if key in flags:
            continue
        parent, variant = key.rsplit("__", 1)
        base = flags[parent]
        if variant == "vol":
            keep = vol_scale.notna()
        elif variant.startswith("atr"):
            keep = atr_tercile.eq(int(variant[-1]))
        else:
            state = trend_state if variant.endswith("sma") else mom12
            keep = base.eq(state if variant.startswith("with_") else -state)
        flags[key] = base.where(keep, 0)
    flag_frame = pd.DataFrame({key: flags[key] for key in metadata}, index=bars.index)
    if not with_readiness:
        return ind, flag_frame

    def two(values):
        return values.notna() & values.shift().notna()

    close_ok = close.notna()
    ready = {
        "sma50_state": sma50.notna(), "sma200_state": sma200.notna(),
        "sma50_cross": two(sma50), "sma200_cross": two(sma200),
        "golden_death": two(sma200), "ema20_50": two(ema50),
        "breakout52w": close_ok & prior_high52.notna() & prior_low52.notna(),
        "adx14": adx.notna() & adx_direction.notna(),
        "ts12_skip1": close.shift(21).notna() & close.shift(252).notna(),
        "macd_signal": two(signal_line), "macd_zero": two(macd_line),
        "rsi14_exit": two(rsi14), "rsi2": rsi2.notna(), "roc10": close_ok & close.shift(10).notna(),
        "bb_out": upper.notna(), "bb_reentry": two(upper), "sma50_stretch": distance.notna(),
        "z5": z.notna(), "outside": close_ok & inside_valid,
        "key_reversal": two(close) & inside_valid, "sweep_long": close_ok & inside_valid,
        "sweep_short": close_ok & inside_valid,
        "weekly_prior": close_ok & prior_h.notna() & prior_l.notna(),
        "higher_lows": low.rolling(3).min().notna(), "lower_highs": high.rolling(3).min().notna(),
    }
    for length in (20, 55):
        ready[f"donchian{length}"] = close_ok & prior_h.rolling(length).max().notna() & prior_l.rolling(length).min().notna()
    for n, lag in ((1, 21), (3, 63), (6, 126), (12, 252)):
        ready[f"ts{n}"] = close_ok & close.shift(lag).notna()
    for key, setup in (("inside", inside), ("nr4", narrow[4]), ("nr7", narrow[7]), ("squeeze", squeeze)):
        ready[key + "_long"] = ready[key + "_short"] = setup.notna()
        # All three candidate setup bars and the intervening closes must be known
        # to establish that a missing trigger is truly inactive.
        prior_setup = setup.where(high.notna() & low.notna()).shift()
        ready[key + "_break"] = close.rolling(3).min().notna() & prior_setup.rolling(3).min().notna()
    for key in metadata:
        if key in ready:
            continue
        parent, variant = key.rsplit("__", 1)
        if variant == "vol":
            eligible = vol_scale.notna()
        elif variant.startswith("atr"):
            eligible = atr_tercile.notna()
        else:
            eligible = trend_state.notna() if variant.endswith("sma") else mom12.notna()
        ready[key] = ready[parent] & eligible
    evaluated = pd.DataFrame({key: ready[key] for key in metadata}, index=bars.index) | flag_frame.ne(0)
    return ind, flag_frame, evaluated
