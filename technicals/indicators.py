"""Causal descriptive studies on unmodified, completed A49 OHLC bars.

The signed full-precision tapes are private. latest() emits only derived scalar
statistics, a closed flag vocabulary, and deterministic human-readable text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .signals import _ema, _extremes52, _wilder


def _catalogue():
    text = Path(__file__).with_name("indicators.md").read_text(encoding="utf-8")
    catalog = []
    for block in re.split(r"^### ", text, flags=re.MULTILINE)[1:]:
        heading, *body = block.splitlines()
        key, name = heading.split(" | ")
        fields = dict(line.split(": ", 1) for line in body if re.match(r"^\w+: ", line))
        flags = {}
        for line in body:
            flag = re.fullmatch(r"- (\w+) \[(bull|bear|neutral)\] (.+)", line)
            if flag:
                flag_id, side, label = flag.groups()
                flags[flag_id] = {"label": label, "side": side}
        bounds = [None if x == "*" else float(x) for x in fields["Bounds"].split(",")]
        catalog.append(
            dict(
                id=key,
                name=name,
                family=fields["Family"],
                unit=fields["Unit"],
                help=fields["Help"],
                bounds=bounds,
                flags=flags,
            )
        )
    return catalog


CATALOG = _catalogue()
_BY_ID = {info["id"]: info for info in CATALOG}


@dataclass
class Tape:
    reading: pd.Series
    state: pd.Series
    flags: dict[str, pd.Series]


def _up(difference):
    return difference.gt(0) & difference.shift().le(0)


def _down(difference):
    return difference.lt(0) & difference.shift().ge(0)


def _zone(series, bottom, top):
    return (series.gt(top).astype(float) - series.lt(bottom).astype(float)).where(series.notna())


def _ratio(numer, denom, flat=None):
    result = numer.div(denom.where(denom.ne(0)))
    return result if flat is None else result.mask(denom.eq(0) & numer.notna(), flat)


def _segments(valid):
    changes = np.flatnonzero(np.diff(np.r_[False, np.asarray(valid, dtype=bool), False]))
    return changes.reshape(-1, 2)


def _seed_directional(x, period=14):
    """TA-Lib's DM/TR smoothing seeds from N-1 changes, then updates once."""
    a = x.to_numpy(dtype=float)
    result = np.full(len(a), np.nan)
    for start, stop in _segments(np.isfinite(a)):
        if stop - start < period:
            continue
        initial = start + period - 2
        seeded = a[initial:stop].copy()
        seeded[0] = a[start : initial + 1].sum() / period
        smoothed = pd.Series(seeded).ewm(alpha=1 / period, adjust=False).mean().to_numpy()
        result[initial + 1 : stop] = smoothed[1:]
    return pd.Series(result, index=x.index)


def _parabolic(high, low):
    h, l = high.to_numpy(), low.to_numpy()
    stop = np.full(len(h), np.nan)
    direction = np.full(len(h), np.nan)
    for start, end in _segments(np.isfinite(h) & np.isfinite(l)):
        if end - start < 2:
            continue
        first = start + 1
        down = l[start] - l[first]
        long = not (down > 0 and down > h[first] - h[start])
        af = 0.02
        sar = l[start] if long else h[start]
        extreme = h[first] if long else l[first]
        for i in range(first, end):
            past = max(first, i - 1)
            reverse = l[i] <= sar if long else h[i] >= sar
            if reverse:
                long = not long
                sar = min(extreme, l[past], l[i]) if long else max(extreme, h[past], h[i])
                extreme = h[i] if long else l[i]
                af = 0.02
            elif (long and h[i] > extreme) or (not long and l[i] < extreme):
                extreme = h[i] if long else l[i]
                af = min(0.20, af + 0.02)
            stop[i] = sar
            direction[i] = 1 if long else -1
            sar += af * (extreme - sar)
            sar = min(sar, l[past], l[i]) if long else max(sar, h[past], h[i])
    return pd.Series(stop, index=high.index), pd.Series(direction, index=high.index)


def _supertrend(high, low, close, atr):
    mid = (high + low) / 2
    upper = (mid + 3 * atr).to_numpy()
    lower = (mid - 3 * atr).to_numpy()
    c = close.to_numpy()
    line, side = np.full(len(c), np.nan), np.full(len(c), np.nan)
    for first, end in _segments(np.isfinite(upper) & np.isfinite(lower) & np.isfinite(c)):
        top, base = upper[first], lower[first]
        bull = False
        for i in range(first, end):
            if i > first:
                if upper[i] < top or c[i - 1] > top:
                    top = upper[i]
                if lower[i] > base or c[i - 1] < base:
                    base = lower[i]
                if bull and c[i] < base:
                    bull = False
                elif not bull and c[i] > top:
                    bull = True
            side[i] = 1 if bull else -1
            line[i] = base if bull else top
    return pd.Series(line, index=close.index), pd.Series(side, index=close.index)


def _td(high, low, close):
    """Published Sequential setup, countdown, deferral, cancellation and recycling."""
    c, h, l = close.to_numpy(), high.to_numpy(), low.to_numpy()
    n = len(c)
    prior = close.shift().to_numpy()
    true_h, true_l = np.maximum(h, prior), np.minimum(l, prior)
    flags = {k: np.zeros(n, dtype=bool) for k in ("buy9", "sell9", "buy13", "sell13")}
    columns = {
        k: np.full(n, np.nan)
        for k in ("td_setup_buy", "td_setup_sell", "td_count_buy", "td_count_sell", "td_reading")
    }
    for first, end in _segments(np.isfinite(c)):
        setup_side, setup_run = 0, 0
        active, count = 0, 0
        boundary = previous_span = close8 = np.nan
        for i in range(first + 5, end):
            delta, previous = c[i] - c[i - 4], c[i - 1] - c[i - 5]
            side = 1 if delta < 0 else (-1 if delta > 0 else 0)
            if side != 0 and side == setup_side:
                setup_run += 1
            elif (side == 1 and previous > 0) or (side == -1 and previous < 0):
                setup_side, setup_run = side, 1
            else:
                setup_side, setup_run = 0, 0
            made9 = setup_run == 9
            if made9:
                flags["buy9" if setup_side == 1 else "sell9"][i] = True
            # A close suffices for the setup. Without a candle's extrema an
            # open countdown could have qualified, deferred, or broken TDST.
            # Wait for another complete setup before starting a new countdown.
            if not (np.isfinite(h[i]) and np.isfinite(l[i])):
                active = count = 0
            if active and (
                (made9 and setup_side != active)
                or (active == 1 and true_l[i] > boundary)
                or (active == -1 and true_h[i] < boundary)
            ):
                active = count = 0
            if made9 or (active and setup_side == active and setup_run == 22):
                top = true_h[i - 8 : i + 1].max()
                bottom = true_l[i - 8 : i + 1].min()
                span = top - bottom
                if np.isfinite(span) and (
                    not active or setup_run == 22 or previous_span <= span <= 2 * previous_span
                ):
                    active, count = setup_side, 0
                    boundary = top if active == 1 else bottom
                    previous_span, close8 = span, np.nan
            if active:
                qualifies = c[i] <= l[i - 2] if active == 1 else c[i] >= h[i - 2]
                if count == 12:
                    qualifies = qualifies and (l[i] <= close8 if active == 1 else h[i] >= close8)
                if qualifies:
                    count += 1
                    if count == 8:
                        close8 = c[i]
                    if count == 13:
                        flags["buy13" if active == 1 else "sell13"][i] = True
            columns["td_setup_buy"][i] = min(setup_run, 9) if setup_side == 1 else 0
            columns["td_setup_sell"][i] = min(setup_run, 9) if setup_side == -1 else 0
            columns["td_count_buy"][i] = count if active == 1 else 0
            columns["td_count_sell"][i] = count if active == -1 else 0
            columns["td_reading"][i] = active * count if active else setup_side * min(9, setup_run)
            if count == 13:
                active = count = 0
    return (
        {key: pd.Series(val, index=close.index) for key, val in columns.items()},
        {key: pd.Series(val, index=close.index) for key, val in flags.items()},
    )


def _mean_deviation(series, period):
    values = series.to_numpy(dtype=float)
    result = np.full(len(values), np.nan)
    if len(values) >= period:
        windows = np.lib.stride_tricks.sliding_window_view(values, period)
        result[period - 1 :] = np.abs(windows - windows.mean(axis=1, keepdims=True)).mean(axis=1)
    return pd.Series(result, index=series.index)


def _bands_and_tr(bars, tf):
    close, high, low = bars.close, bars.high, bars.low
    prev = close.shift()
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    tr = tr.where(high.notna() & low.notna() & prev.notna())
    x = {f"atr{length}": _wilder(tr, length) for length in (10, 14, 20)}
    for length in (5, 35, 50, 200):
        x[f"sma{length}"] = close.rolling(length).mean()
    for length in (20, 50):
        x[f"ema{length}"] = _ema(close, length)
    changes = close.diff()
    gain, loss = _wilder(changes.clip(lower=0), 14), _wilder((-changes).clip(lower=0), 14)
    x["rsi14"] = _ratio(100 * gain, gain + loss, 0)

    fast = _ema(close.where(close.rolling(15).count() == 15), 12)
    macd = fast - _ema(close, 26)
    signal = _ema(macd, 9)
    x.update(macd=macd.where(signal.notna()), macd_signal=signal, macd_hist=macd - signal)
    middle = close.rolling(20).mean()
    stdev = close.rolling(20).std(ddof=0)
    x.update(bb_mid=middle, bb_lower=middle - 2 * stdev, bb_upper=middle + 2 * stdev)
    for length in (9, 14, 20, 26, 52, 55):
        x[f"hi{length}"] = high.rolling(length).max()
        x[f"lo{length}"] = low.rolling(length).min()
    fast_k = _ratio(100 * (close - x["lo14"]), x["hi14"] - x["lo14"], 0)
    slow_k = fast_k.rolling(3).mean()
    slow_d = slow_k.rolling(3).mean()
    x.update(
        stoch_k=slow_k.where(slow_d.notna()),
        stoch_d=slow_d,
        willr14=_ratio(-100 * (x["hi14"] - close), x["hi14"] - x["lo14"], 0),
    )
    up, down = high.diff(), -low.diff()
    valid = up.notna() & down.notna() & prev.notna() & tr.notna()
    plus = up.where((up > 0) & (up > down), 0).where(valid)
    minus = down.where((down > 0) & (down > up), 0).where(valid)
    smtr = _seed_directional(tr.where(valid))
    x["plus_di"] = _ratio(100 * _seed_directional(plus), smtr, 0)
    x["minus_di"] = _ratio(100 * _seed_directional(minus), smtr, 0)
    dx = _ratio(100 * (x["plus_di"] - x["minus_di"]).abs(), x["plus_di"] + x["minus_di"], 0)
    x["adx14"] = _wilder(dx, 14)
    typical = (high + low + close) / 3
    x["cci20"] = _ratio(typical - typical.rolling(20).mean(), 0.015 * _mean_deviation(typical, 20), 0)
    tenkan = (x["hi9"] + x["lo9"]) / 2
    kijun = (x["hi26"] + x["lo26"]) / 2
    a, b = (tenkan + kijun) / 2, (x["hi52"] + x["lo52"]) / 2
    x.update(tenkan=tenkan, kijun=kijun, lead_a=a, lead_b=b, cloud_a=a.shift(26), cloud_b=b.shift(26))
    x["sar"], x["sar_dir"] = _parabolic(high, low)
    x["supertrend"], x["supertrend_dir"] = _supertrend(high, low, close, x["atr10"])
    x["prior_year_high"], x["prior_year_low"] = _extremes52(high, low, tf, True)
    return x


def evaluate(bars, timeframe):
    """Return private component series and study tapes, indexed by completed bars."""
    if timeframe not in ("D", "W", "H4"):
        raise ValueError("timeframe must be D, W or H4")
    if bars.empty:
        return {}, {}
    c, h, l = bars.close, bars.high, bars.low
    x = _bands_and_tr(bars, timeframe)
    atr = x["atr14"]
    tapes = {}

    def add(key, reading, state, **flags):
        if flags.keys() != _BY_ID[key]["flags"].keys():
            raise ValueError(f"Flag catalogue mismatch for {key}")
        tapes[key] = Tape(reading, state, flags)

    rsi = x["rsi14"]
    add("rsi", rsi, _zone(rsi, 30, 70), above70=_up(rsi - 70), below30=_down(rsi - 30))
    macd, hist = x["macd"], x["macd_hist"]
    add(
        "macd",
        _ratio(hist, atr),
        np.sign(hist),
        signal_up=_up(hist),
        signal_down=_down(hist),
        zero_up=_up(macd),
        zero_down=_down(macd),
    )

    upper, lower = x["bb_upper"], x["bb_lower"]
    pctb = _ratio(c - lower, upper - lower)
    bw = _ratio(upper - lower, x["bb_mid"].abs())
    rank = bw.rolling(250).rank(method="average", pct=True)
    squeezed = rank.le(0.10)
    in_band = c.between(lower, upper)
    outside_high, outside_low = c - upper, c - lower
    band_state = (outside_high.gt(0).astype(float) - outside_low.lt(0).astype(float)).where(upper.notna())
    add(
        "bollinger",
        pctb,
        band_state,
        upper_break=_up(outside_high),
        lower_break=_down(outside_low),
        reenter_lower=in_band & outside_low.shift().lt(0),
        reenter_upper=in_band & outside_high.shift().gt(0),
        squeeze_on=rank.notna() & rank.shift().gt(0.10) & squeezed,
        squeeze_off=rank.gt(0.10) & rank.shift().le(0.10),
    )

    for n in (20, 55):
        hh, ll = x[f"hi{n}"].shift(), x[f"lo{n}"].shift()
        position = _ratio(100 * (c - ll), hh - ll).clip(0, 100)
        add(f"donchian{n}", position, np.sign(c - (hh + ll) / 2), new_high=h.gt(hh), new_low=l.lt(ll))

    slow = x["sma50"] - x["sma200"]
    distance = c - x["sma200"]
    add(
        "sma50200",
        _ratio(slow, atr),
        np.sign(slow),
        golden=_up(slow),
        death=_down(slow),
        price_up=_up(distance),
        price_down=_down(distance),
    )
    fast = x["sma5"] - x["sma35"]
    add("sma535", _ratio(fast, atr), np.sign(fast), cross_up=_up(fast), cross_down=_down(fast))
    a, b = x["cloud_a"], x["cloud_b"]
    upper, lower = np.maximum(a, b), np.minimum(a, b)
    cloud_dist = (c - upper).clip(lower=0) + (c - lower).clip(upper=0)
    tk = x["tenkan"] - x["kijun"]
    chikou = c - c.shift(26)
    cloud_bull = c.gt(upper) & tk.gt(0) & chikou.gt(0)
    cloud_bear = c.lt(lower) & tk.lt(0) & chikou.lt(0)
    cloud_state = (cloud_bull.astype(float) - cloud_bear.astype(float)).where(
        upper.notna() & tk.notna() & chikou.notna()
    )
    forward = x["lead_a"] - x["lead_b"]
    add(
        "ichimoku",
        _ratio(cloud_dist, atr),
        cloud_state,
        tk_up=_up(tk),
        tk_down=_down(tk),
        cloud_up=_up(c - upper),
        cloud_down=_down(c - lower),
        twist_up=_up(forward),
        twist_down=_down(forward),
    )

    complete = h.notna() & l.notna() & h.shift().notna() & l.shift().notna() & c.notna()
    sweep_low, sweep_high = l.lt(l.shift()), h.gt(h.shift())
    bull, bear = sweep_low & c.gt(h.shift()), sweep_high & c.lt(l.shift())
    pattern = (bull.astype(float) - bear.astype(float)).where(complete)
    add("outside", pattern, pattern, outside_up=bull & complete, outside_down=bear & complete)
    k, d = x["stoch_k"], x["stoch_d"]
    add(
        "stochastic",
        k,
        _zone(k, 20, 80),
        k_up=_up(k - d) & k.shift().le(20) & d.shift().le(20),
        k_down=_down(k - d) & k.shift().ge(80) & d.shift().ge(80),
    )
    adx, di = x["adx14"], x["plus_di"] - x["minus_di"]
    adx_state = np.sign(di).where(adx.gt(25), 0).where(adx.notna() & di.notna())
    add("adx", adx, adx_state, di_up=_up(di), di_down=_down(di))

    counts, events = _td(h, l, c)
    x.update(counts)
    td = x["td_reading"]
    td_state = (
        (events["buy9"] | events["buy13"]).astype(float) - (events["sell9"] | events["sell13"]).astype(float)
    ).where(td.notna())
    add("td", td, td_state, **events)

    for name in ("sar", "supertrend"):
        direction = x[name + "_dir"]
        add(name, _ratio(c - x[name], atr), direction, flip_up=_up(direction), flip_down=_down(direction))
    ema = x["ema20"] - x["ema50"]
    add("ema2050", _ratio(ema, atr), np.sign(ema), cross_up=_up(ema), cross_down=_down(ema))
    add(
        "stretch200",
        _ratio(distance, atr),
        np.sign(distance),
        cross_up=_up(distance),
        cross_down=_down(distance),
    )
    hh, ll = x["prior_year_high"], x["prior_year_low"]
    add("highlow52", _ratio(c - hh, atr), np.sign(c - (hh + ll) / 2), new_high=h.gt(hh), new_low=l.lt(ll))

    chan = _ratio(c - x["ema20"], x["atr10"])
    add("keltner", chan, _zone(chan, -2, 2), break_up=_up(chan - 2), break_down=_down(chan + 2))
    cci = x["cci20"]
    add(
        "cci",
        cci,
        _zone(cci, -100, 100),
        above100=_up(cci - 100),
        above200=_up(cci - 200),
        below100=_down(cci + 100),
        below200=_down(cci + 200),
    )
    willr = x["willr14"]
    add("willr", willr, _zone(willr, -80, -20), above20=_up(willr + 20), below80=_down(willr + 80))

    width = h - l
    prev_width = width.shift()
    neutral = pd.Series(0.0, index=c.index).where(complete)
    add(
        "contraction",
        _ratio(width, atr),
        neutral,
        inside_bar=h.lt(h.shift()) & l.gt(l.shift()),
        nr4=width.lt(prev_width.rolling(3).min()),
        nr7=width.lt(prev_width.rolling(6).min()),
    )
    bull, bear = sweep_low & c.gt(c.shift()), sweep_high & c.lt(c.shift())
    pattern = (bull.astype(float) - bear.astype(float)).where(complete & c.shift().notna())
    add("reversal", pattern, pattern, reversal_up=bull & complete, reversal_down=bear & complete)
    # H4 (owner's ask, 15 Dec 2026): about one year of 4-hour bars (6 a day, 252 days).
    change = c - c.shift({"D": 252, "W": 52, "H4": 1512}[timeframe])
    signed = np.sign(change)
    add("momentum12", signed, signed, positive=_up(change), negative=_down(change))
    return x, tapes


def format_reading(study_id, reading, state, flags, ages, duration):
    """Closed, deterministic formatter shared by publication and its audit."""
    info = _BY_ID[study_id]
    if state is None and reading is None and not flags:
        return "Insufficient completed bars."
    if study_id == "rsi" and reading is not None:
        zone = {"bull": "above 70", "bear": "below 30", "neutral": "in 30–70"}[state]
        return f"RSI 14 at {reading:.1f}, {zone} for {duration} bar{'s' if duration != 1 else ''}."
    if study_id == "outside" or study_id == "reversal":
        if flags:
            return info["flags"][flags[0]]["label"] + "."
        return "No reversal on this bar."
    if reading is None:
        value = "Normalized reading unavailable"
    elif info["unit"] in ("Pattern", "Direction", "Count"):
        value = f"{info['unit']} {reading:+.0f}"
    else:
        value = f"{info['unit']} {reading:.2f}"
    if flags:
        labels = ", ".join(info["flags"][key]["label"] for key in flags)
        return f"{value}. {labels}."
    if study_id == "bollinger":
        start, end = ages.get("squeeze_on"), ages.get("squeeze_off")
        if start is not None and (end is None or start < end):
            return f"{value}. Bandwidth squeeze for {start + 1} bars."
    if state is None:
        return f"{value}. State unavailable."
    return f"{value}. {state.capitalize()} for {duration} bar{'s' if duration != 1 else ''}."


def _latest_cell(info, tape):
    flags = []
    ages = {kind: None for kind in info["flags"]}
    reading = state = duration = None
    if tape is not None:
        last = float(tape.reading.iloc[-1])
        if np.isfinite(last) and abs(last) <= 1_000_000:
            reading = round(last, 6)
        states = tape.state.to_numpy()
        current = states[-1]
        if np.isfinite(current):
            state = {1: "bull", 0: "neutral", -1: "bear"}[int(current)]
            changes = np.flatnonzero(states != current)
            duration = int(len(states) - 1 - changes[-1]) if len(changes) else len(states)
        for key in ages:
            positions = np.flatnonzero(tape.flags[key].to_numpy(dtype=bool))
            if len(positions):
                ages[key] = int(len(states) - 1 - positions[-1])
                if ages[key] == 0:
                    flags.append(key)
    text = format_reading(info["id"], reading, state, flags, ages, duration)
    return dict(reading=reading, state=state, flags=flags, ages=ages, duration=duration, text=text)


def latest(bars, timeframe):
    """One scalar snapshot per study; the input history and private lines never leave."""
    tapes = {} if bars is None or bars.empty else evaluate(bars, timeframe)[1]
    return {info["id"]: _latest_cell(info, tapes.get(info["id"])) for info in CATALOG}
