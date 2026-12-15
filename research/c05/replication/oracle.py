"""C05 independent observations. No production formula is imported.

The numerical references use TA-Lib, literal trailing windows, and the original
independent A51 scalar ledgers. Daily bars must be observed, chronological and
deduplicated. Missing extrema disable range studies, never synthesize candles.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd
import talib as ta

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests/technicals"))
from a51_independent import scalar_supertrend, scalar_td
from independent import WEEK_VENUES

OK = np.isfinite


def previous(a, k=1):
    return np.pad(a.astype(float, copy=False), (k, 0), constant_values=np.nan)[:len(a)]


def window(a, n, fn=np.mean):
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        out[n - 1:] = fn(np.lib.stride_tricks.sliding_window_view(a, n), axis=1)
    return out


def percentile(a, n):
    """Average ties, count ranks from 1, include the current observation."""
    def rank(x, axis):
        lt = (x < x[:, -1:]).sum(axis)
        eq = (x == x[:, -1:]).sum(axis)
        return np.where(OK(x).all(axis), (lt + (1 + eq) / 2) * 100 / n, np.nan)
    return window(a, n, rank)


def wilder(a, n):
    out = np.full(len(a), np.nan)
    m = 0
    for i, value in enumerate(a):
        if not OK(value):
            m = 0
            continue
        m += 1
        if m == n:
            out[i] = sum(a[i+1-n:i+1]) / n
        elif m > n:
            out[i] = ((n-1) * out[i-1] + value) / n
    return out


def div(a, b):
    return np.divide(a, b, where=OK(b) & (b != 0), out=np.full(len(a), np.nan))


def cross(a, direction=1):
    x = a * direction
    return (x > 0) & (previous(x) <= 0)


def bounds(x, lo, hi):
    return np.select([~OK(x), x > hi, x < lo], [np.nan, 1, -1], default=0)


def extremes(h, l, days, tf, prior):
    if tf == "W":
        hh, ll = window(h, 52, np.max), window(l, 52, np.min)
        return (previous(hh), previous(ll)) if prior else (hh, ll)
    idx = days.to_numpy(dtype="datetime64[D]").astype(int)
    start = np.searchsorted(idx, idx-364, side="left" if prior else "right")
    hh = np.full(len(h), np.nan)
    ll = hh.copy()
    for i in np.flatnonzero(idx - idx[0] >= 364):
        j = i + (not prior)
        if j > start[i]:
            hh[i] = np.max(h[start[i]:j])
            ll[i] = np.min(l[start[i]:j])
    return hh, ll


def candle_lines(h, l, c):
    # TA-Lib's C routines do not restart after interior NaNs.
    out = {s: np.full(len(c), np.nan) for s in "k d adx plus minus sar cci willr".split()}
    idx = np.flatnonzero(OK(h) & OK(l))
    for p in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
        if len(p) < 2:
            continue
        x = h[p], l[p], c[p]
        out["k"][p], out["d"][p] = ta.STOCH(*x, 14, 3, 0, 3, 0)
        out["adx"][p] = ta.ADX(*x, 14)
        out["plus"][p] = ta.PLUS_DI(*x, 14)
        out["minus"][p] = ta.MINUS_DI(*x, 14)
        out["sar"][p] = ta.SAR(*x[:2], .02, .2)
        out["cci"][p] = ta.CCI(*x, 20)
        out["willr"][p] = ta.WILLR(*x, 14)
    return out


class Reference:
    def __init__(self, frame, tf):
        self.tf = tf
        self.index = frame.index
        h, l, c = (np.ascontiguousarray(frame[s], dtype=float) for s in ("high", "low", "close"))
        assert OK(c).all() and not frame.index.has_duplicates and frame.index.is_monotonic_increasing
        ph, pl, pc = map(previous, (h, l, c))
        tr = np.maximum(h, pc) - np.minimum(l, pc)
        a10, a14 = wilder(tr, 10), wilder(tr, 14)
        tr[0] = h[0] - l[0]
        self.atr20 = wilder(tr, 20)  # A49 takes the first candle's own width
        self.studies = {}

        def add(key, reading, direction, **flags):
            self.studies[key] = (reading, direction, flags)

        rsi = ta.RSI(c, 14)
        add("rsi", rsi, bounds(rsi, 30, 70), above70=cross(rsi-70), below30=cross(rsi-30, -1))
        macd, _, hist = ta.MACD(c, 12, 26, 9)
        add("macd", div(hist, a14), np.sign(hist), signal_up=cross(hist), signal_down=cross(hist, -1),
            zero_up=cross(macd), zero_down=cross(macd, -1))

        mid = window(c, 20)
        half = 2 * window(c, 20, np.std)
        band = bounds(c - mid, -half, half)
        width = div(2 * half, np.abs(mid))
        pct = percentile(width, 250)
        up = cross(c-mid-half)
        down = cross(c-mid+half, -1)
        re_up = (band == 0) & (previous(band) == -1)
        re_down = (band == 0) & (previous(band) == 1)
        add("bollinger", div(c - (mid-half), 2 * half), band, upper_break=up, lower_break=down,
            reenter_lower=re_up, reenter_upper=re_down, squeeze_on=(pct <= 10) & (previous(pct) > 10),
            squeeze_off=cross(pct-10))

        channels = {}
        for n in (20, 55):
            hh, ll = window(ph, n, np.max), window(pl, n, np.min)
            channels[f"donchian{n}"] = hh, ll
            position = np.clip(div(100 * (c - ll), hh - ll), 0, 100)
            add(f"donchian{n}", position, np.sign(2*c-hh-ll), new_high=h>hh, new_low=l<ll)
        hh, ll = extremes(h, l, self.index, tf, True)
        channels["breakout52w"] = hh, ll
        add("highlow52", div(c-hh, a14), np.sign(2*c-hh-ll), new_high=h>hh, new_low=l<ll)
        fast = window(c, 5) - window(c, 35)
        m50, m200 = window(c, 50), window(c, 200)
        ema20 = ta.EMA(c, 20)
        ema = ema20 - ta.EMA(c, 50)
        slow, distance = m50-m200, c-m200
        add("sma50200", div(slow, a14), np.sign(slow), golden=cross(slow), death=cross(slow, -1),
            price_up=cross(distance), price_down=cross(distance, -1))
        for key, value in (("sma535", fast), ("ema2050", ema), ("stretch200", distance)):
            add(key, div(value, a14), np.sign(value), cross_up=cross(value), cross_down=cross(value, -1))
        kelt = div(c-ema20, a10)
        add("keltner", kelt, bounds(kelt, -2, 2), break_up=cross(kelt-2), break_down=cross(kelt+2, -1))

        ten, kij, b = [(window(h, n, np.max) + window(l, n, np.min)) / 2 for n in (9, 26, 52)]
        a = (ten + kij) / 2
        top = previous(np.maximum(a, b), 26)
        bot = previous(np.minimum(a, b), 26)
        slope, lag = ten-kij, c-previous(c, 26)
        cloud_zone = bounds(c, bot, top)
        confirm = (np.sign(slope) == cloud_zone) & (np.sign(lag) == cloud_zone)
        cloud = np.where(OK(top+slope+lag), np.where(confirm, cloud_zone, 0), np.nan)
        add("ichimoku", div(c-np.clip(c, bot, top), a14), cloud,
            tk_up=cross(slope), tk_down=cross(slope, -1), cloud_up=cross(c-top),
            cloud_down=cross(c-bot, -1), twist_up=cross(a-b), twist_down=cross(a-b, -1))

        valid = OK(h+l+ph+pl)
        for name, prior_hi, prior_lo, suffix in (("outside", ph, pl, "outside"), ("reversal", pc, pc, "reversal")):
            plus = valid & (l < pl) & (c > prior_hi)
            minus = valid & (h > ph) & (c < prior_lo)
            v = np.where(valid, plus.astype(int)-minus, np.nan)
            add(name, v, v, **{suffix+"_up":plus, suffix+"_down":minus})
        inside = np.where(valid, (h < ph) & (l > pl), np.nan)
        narrow = {}
        for n in (4, 7):
            floor = window(ph-pl, n-1, np.min)
            narrow[n] = np.where(OK(floor+h+l), h-l < floor, np.nan)
        add("contraction", div(h-l, a14), np.where(valid, 0, np.nan),
            inside_bar=inside==1, nr4=narrow[4]==1, nr7=narrow[7]==1)
        mom = np.sign(c - previous(c, 252 if tf == "D" else 52))
        add("momentum12", mom, mom, positive=cross(mom), negative=cross(mom, -1))

        lines = candle_lines(h, l, c)
        k, d, adx, sar, cci, wr = [lines[s] for s in ("k", "d", "adx", "sar", "cci", "willr")]
        add("stochastic", k, bounds(k, 20, 80),
            k_up=cross(k-d) & (previous(np.maximum(k, d)) <= 20),
            k_down=cross(k-d, -1) & (previous(np.minimum(k, d)) >= 80))
        di = lines["plus"] - lines["minus"]
        add("adx", adx, np.where(OK(adx), np.sign(di)*(adx > 25), np.nan),
            di_up=cross(di), di_down=cross(di, -1))
        add("cci", cci, bounds(cci, -100, 100), above100=cross(cci-100), above200=cross(cci-200),
            below100=cross(cci+100, -1), below200=cross(cci+200, -1))
        add("willr", wr, bounds(wr, -80, -20), above20=cross(wr+20), below80=cross(wr+80, -1))
        side = np.where(OK(sar), np.where(sar <= l, 1, -1), np.nan)
        add("sar", div(c-sar, a14), side, flip_up=cross(side), flip_down=cross(side, -1))
        with np.errstate(invalid="ignore", divide="ignore"):
            _, direction, reading, flags = scalar_supertrend(h, l, c, a10, a14)
        add("supertrend", reading, direction, **flags)
        _, reading, direction, flags = scalar_td(h, l, c)
        add("td", reading, direction, **flags)

        # Legacy A49 uses different conventions from A51 for TR, MACD, ADX and flat RSI.
        rank_n = 250 if tf == "D" else 52
        bb_pct, atr_pct = percentile(width, rank_n), percentile(self.atr20, rank_n)
        up, down = h - ph, pl - l
        plus = wilder(np.where(valid, np.where((up > down) & (up > 0), up, 0), np.nan), 14)
        minus = wilder(np.where(valid, np.where((down > up) & (down > 0), down, 0), np.nan), 14)
        dx = np.where(plus + minus == 0, 0, div(100*np.abs(plus-minus), plus+minus))
        slow_adx, sign_di = wilder(dx, 14), np.sign(plus-minus)
        line = ta.EMA(c, 12) - ta.EMA(c, 26)
        delta = line - ta.EMA(line, 9)
        hi, lo = extremes(h, l, self.index, tf, False)
        rsi49 = np.where(wilder(abs(c-pc), 14) == 0, 50, rsi)
        self.panel = dict(above50=np.sign(c-m50), above200=np.sign(distance), tsmom12=mom,
                          adx14=slow_adx, adx_dir=sign_di, rsi14=rsi49, macd=np.sign(delta),
                          nr4=narrow[4], nr7=narrow[7], inside=inside, bb_pct=bb_pct, atr_pct=atr_pct,
                          high52_atr=div(hi-c, self.atr20), low52_atr=div(c-lo, self.atr20))
        self.raw = {}

        def rule(key, value, ok):
            self.raw[key] = np.where(ok, value, np.nan)

        for key, x in (("sma50_cross", c-m50), ("sma200_cross", distance), ("golden_death", slow),
                       ("ema20_50", ema), ("macd_signal", delta), ("macd_zero", line)):
            rule(key, cross(x).astype(int)-cross(x, -1), OK(x+previous(x)))
        for name, (upper, lower) in channels.items():
            rule(name, bounds(c, lower, upper), OK(upper+lower))
        for n, lag_bars in ((1, 21), (3, 63), (6, 126), (12, 252)):
            self.raw[f"ts{n}"] = np.sign(c - previous(c, lag_bars))
        self.raw["ts12_skip1"] = np.sign(previous(c, 21) - previous(c, 252))
        rule("adx14", sign_di*(slow_adx > 25), OK(slow_adx))
        rule("rsi14_exit", cross(rsi49-30).astype(int)-cross(rsi49-70, -1), OK(previous(rsi49)))
        rsi2 = np.where(wilder(abs(c-pc), 2) == 0, 50, ta.RSI(c, 2))
        self.raw["rsi2"] = -bounds(rsi2, 5, 95)
        self.raw["roc10"] = np.sign(c-previous(c, 10))
        self.raw["bb_out"] = -band
        rule("bb_reentry", re_up.astype(int)-re_down, OK(previous(band)))
        self.raw["sma50_stretch"] = -bounds(div(c-m50, self.atr20), -3, 3)
        self.raw["z5"] = -bounds(div(c-window(pc, 5), window(pc, 5, np.std)), -2, 2)
        squeeze = np.where(OK(bb_pct), bb_pct <= 10, np.nan)
        for key, condition in (("inside", inside), ("squeeze", squeeze), ("nr4", narrow[4]), ("nr7", narrow[7])):
            self.raw[key+"_long"] = condition
            self.raw[key+"_short"] = -condition
            # The newest setup supersedes any earlier one. Any earlier exit consumes it.
            value = np.zeros(len(c))
            for lag in (3, 2, 1):
                lower, upper = previous(l, lag), previous(h, lag)
                still = np.ones(len(c), bool)
                for j in range(1, lag):
                    still &= (previous(c, j) >= lower) & (previous(c, j) <= upper)
                value = np.where(previous(condition, lag)==1, bounds(c, lower, upper)*still, value)
            value = np.nan_to_num(value)
            known = OK(window(previous(condition+h+l), 3))
            rule(key+"_break", value, known | (value != 0))
        self.raw["sma50_state"] = self.panel["above50"]
        self.raw["sma200_state"] = self.panel["above200"]
        self.raw["outside"] = self.studies["outside"][1]
        self.raw["key_reversal"] = self.studies["reversal"][1]
        rule("sweep_long", (l < pl) & (c > pl) & (c < ph), valid)
        rule("sweep_short", -((h > ph) & (c > pl) & (c < ph)).astype(int), valid)
        rule("weekly_prior", bounds(c, pl, ph), OK(ph+pl))
        rule("higher_lows", (l > pl) & (pl > previous(pl)), OK(window(l, 3)))
        rule("lower_highs", -((h < ph) & (ph < previous(ph))).astype(int), OK(window(h, 3)))
        changes = c-pc if frame.attrs["asset_class"] == "Rates" else div(c-pc, abs(pc))
        volatility = window(changes, 63 if tf == "D" else 13, np.std)
        for code in list(self.raw):
            if code.startswith("ts"):
                rule(code+"__vol", self.raw[code], volatility > 0)
        self.thirds = np.where(OK(atr_pct), np.ceil(atr_pct * 3 / 100), np.nan)

    def signal(self, key):
        if key in self.raw:
            return self.raw[key]
        base, suffix = key.rsplit("__", 1)
        raw = self.raw[base]
        if suffix.startswith("atr"):
            comparator = self.thirds
            retain = comparator == int(suffix[-1])
        else:
            comparator = self.panel["tsmom12" if suffix.endswith("ts") else "above200"]
            retain = raw * comparator == (1 if suffix.startswith("with_") else -1)
        return np.where(OK(comparator+raw), raw*retain, np.nan)


@lru_cache(maxsize=100)
def venue_days(venue, first, last):
    if not venue:
        return pd.bdate_range(first, last)
    try:
        return xc.get_calendar(venue, start=first, end=last).sessions
    except (KeyError, ValueError):
        return pd.bdate_range(first, last)


def weekly(frame, cutoff):
    """Reconstruct intervals from dated obligations, including holiday-shortened weeks."""
    asset = frame.attrs["asset"]
    venue = WEEK_VENUES.get(asset)
    native = frame.loc[:cutoff]
    if native.empty:
        return native
    friday = lambda idx: idx + pd.to_timedelta((4 - idx.weekday) % 7, unit="D")
    sessions = venue_days(venue, pd.Timestamp(native.index[0].year, 1, 1)-pd.Timedelta(weeks=1),
                          pd.Timestamp(native.index[-1].year, 12, 31))
    expected = pd.Series(sessions, index=friday(sessions))
    first = friday(native.index)[0]
    starts_midweek = native.index[0].weekday() != 0
    wanted = expected.loc[first:pd.Timestamp(cutoff)]
    actual = set(native.index)
    eligible = wanted.groupby(level=0).agg(lambda days: all(day in actual for day in days))
    rolls = native.groupby(friday(native.index))
    complete = eligible.reindex(rolls.size().index, fill_value=False)
    last_known = wanted.groupby(level=0).last().isin(actual).reindex(complete.index, fill_value=False)
    result = rolls.agg(dict(open="first", high="max", low="min", close="last"))
    incomplete = native.isna().any(axis=1).groupby(friday(native.index)).any()
    result.loc[~complete | incomplete, ["open", "high", "low"]] = np.nan
    valid = complete | (incomplete & last_known)
    if starts_midweek:
        valid.loc[first] = False
    result = result.loc[valid]
    result.attrs.update(frame.attrs)
    return result
