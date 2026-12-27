"""Pre-announcement marks, first hours and return-to-level paths, with no price export."""
from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np
import pandas as pd
from scipy.special import erfc

from config import ASOF, CLASS, DAYS, HS, MARKET, MINUTES, NY, SOURCES
from tapes import CLIP, GRID, NS, TIMES, donor_mask, matching, view


def oanda(name):
    """C33 M1 reader, retaining the intraminute range for the USDJPY cross-check."""
    fields = ["time", "close"] + (["high", "low"] if name == "USDJPY" else [])
    pieces = []
    with ZipFile(MARKET / "intraday_raw" / (name + ".zip")) as z:
        for file in sorted(z.namelist()):
            if "/1/" not in file or not file.endswith(".parquet"):
                continue
            x = pd.read_parquet(BytesIO(z.read(file)))
            if len(x) < 1000:
                continue
            keep = (x.volume.gt(0) & x.low.gt(0) & x.close.between(x.low, x.high)
                    & x.open.between(x.low, x.high) & (x.time % 60 == 0)
                    & (x.time >= pd.Timestamp("2007-01-01T00:00Z").timestamp()))
            if keep.any():
                pieces.append(x.loc[keep, fields])
    df = pd.concat(pieces, ignore_index=True)
    df["time"] = df.time // 60 + 1  # source uses opening stamps
    if not df.time.is_monotonic_increasing or df.time.duplicated().any():
        raise ValueError("Unordered minute data " + name)
    return df[df.time <= CLIP]


def yahoo(name, step):
    obj = json.loads((SOURCES / f"{name}_{step}.json").read_bytes())["chart"]["result"][0]
    from acquire_inputs import SYMBOL
    actual = obj["meta"]["symbol"]
    if actual != SYMBOL[name] and not (actual == name[3:] + "=X" and name.startswith("USD") and
            any(str(obj["meta"].get(n, "")).replace("/", "") == name for n in ("longName", "shortName"))):
        raise ValueError("Unexpected symbol")
    assert obj["meta"]["dataGranularity"] in (("60m", "1h") if step == 60 else ("5m",))
    q = pd.DataFrame(obj["indicators"]["quote"][0])
    q["time"] = np.array(obj["timestamp"]) // 60 + step
    q = q[q.high.gt(q.low) & q.open.between(q.low, q.high) & q.close.between(q.low, q.high)
          & q.time.le(CLIP) & ~q.time.duplicated(False)].copy()
    if CLASS[name] == "rates":
        q["close"] = q.close * 100
    return q.sort_values("time")


def endpoints(data, ts, step):
    """A bar stamped t is completed at t. Never round t up."""
    t, px = data.time.to_numpy(), data.close.to_numpy()
    pre = np.searchsorted(t, ts)
    post = np.searchsorted(t, ts + 60)
    a, b = pre.clip(0, len(t) - 1), post.clip(0, len(t) - 1)
    valid = t[a] == ts
    full = valid & (t[b] == ts + 60) & ((post - pre) * step >= (45 if step == 1 else 60))
    return np.where(valid, px[a], np.nan), np.where(full, px[b], np.nan)


def anchors(tape):
    name = tape.name
    i, allowed = tape.locate()
    a = np.full(len(GRID), np.nan)
    hour = a.copy()
    source = np.full(len(GRID), "", dtype=object)
    same_day = (tape.data.index[i] == GRID) & allowed
    raw = None

    def add(bars, step, label, permit):
        pre, post = endpoints(bars, TIMES, step)
        take = permit & np.isfinite(pre) & ~np.isfinite(a)
        a[take], hour[take], source[take] = pre[take], post[take], label

    if name in MINUTES:
        raw = oanda(name)
        add(raw, 1, "OANDA_M1", tape.data.source.to_numpy()[i] == "OANDA NY17")
    if name in ("SPX", "NDX"):
        # The preceding cash close is the last cash print before an 08:30 release.
        pre_open = (np.arange(len(GRID)) < len(DAYS)) & same_day
        a[pre_open] = tape.data.close.to_numpy()[i[pre_open] - 1]
        source[pre_open] = "prior_cash_close"
        if name == "SPX":
            sp = pd.read_csv(MARKET / "intraday_raw/SPX_1min.csv", usecols=["DateTime", "Close"], parse_dates=["DateTime"])
            st = pd.DatetimeIndex(sp.DateTime)
            intraday = tape.data.reindex(st.normalize())
            good = sp.Close.between(intraday.low.to_numpy() - .05, intraday.high.to_numpy() + .05)
            sp["time"] = st.tz_localize(NY).tz_convert("UTC").as_unit("ns").asi8 // NS
            add(sp[good].rename(columns={"Close": "close"}), 1, "cash_M1", ~pre_open)
    if name != "US2Y":
        for step in (5, 60):
            permit = same_day.copy()
            if name in MINUTES:
                permit &= tape.data.source.str.contains("Yahoo").to_numpy()[i]
            add(yahoo(name, step), step, "Yahoo_" + str(step), permit)
    if name == "GOLD":
        same_day &= tape.data["roll"].to_numpy()[i] == 0
    # A pre-open cash anchor supplies a distance, never a fabricated return at +60.
    a[~same_day], hour[~same_day], source[~same_day] = np.nan, np.nan, ""
    hour[(tape.bell[i] <= TIMES + 60) | ~np.isfinite(a)] = np.nan
    return i, a, hour, source, raw if name == "USDJPY" else None


def half_flags(hour_z, to_close):
    valid = np.isfinite(to_close) & np.isfinite(hour_z) & (np.abs(hour_z) >= .25)
    return np.where(valid, (np.sign(hour_z) * to_close <= .5 * np.abs(hour_z)).astype(float), np.nan)


def walk_hit(distance, h):
    """Continuous driftless Brownian benchmark at the pre-event daily scale."""
    return erfc(np.abs(distance) / np.sqrt(2 * h))


def route(tape, i, pre, distance, h):
    """First session containing the old level. A gap over it is not a print.

    Low bound excludes all post-open activity on the touch day. High bound
    includes its entire range. On a miss both equal the full excursion.
    """
    close = tape.data.close.to_numpy()
    unit = tape.unit[i] * tape.scale[i]
    side = np.sign(distance)
    j = i[:, None] + np.arange(1, h + 1)
    end_ok = j[:, -1] < len(close)
    j = np.minimum(j, len(close) - 1)
    hi, lo, op = (tape.data[k].to_numpy()[j] for k in ("high", "low", "open"))
    complete = (end_ok & np.isfinite(distance) & (distance != 0)
                & np.isfinite(hi + lo + op).all(axis=1)
                & tape.active[j].all(axis=1) & (tape.data["roll"].to_numpy()[j] == 0).all(axis=1)
                & np.isfinite(tape.after(h)[0][i]))
    contains = (lo <= pre[:, None]) & (pre[:, None] <= hi)
    hit = contains.any(axis=1)
    first = np.where(hit, contains.argmax(axis=1), h)
    day = np.arange(h)[None, :]
    away = np.where(side[:, None] > 0, hi, lo)
    excursion = (away - close[i, None]) * side[:, None] / unit[:, None]
    opened = (op - close[i, None]) * side[:, None] / unit[:, None]
    lower = np.maximum(0., np.where(day < first[:, None], excursion,
                                    np.where(day == first[:, None], opened, 0.)).max(axis=1))
    upper = np.maximum(0., np.where(day <= first[:, None], excursion, 0.).max(axis=1))
    return {"touch": np.where(complete, hit, np.nan), "walk": np.where(complete, walk_hit(distance, h), np.nan),
            "touch_day": np.where(complete & hit, first + 1., np.nan),
            "run_low": np.where(complete, lower, np.nan), "run_high": np.where(complete, upper, np.nan)}


def minute_check(tape, raw, i, pre, a, paths):
    """Tighter order bounds from the first M1 candle containing the target."""
    t, hi, lo = (raw[k].to_numpy() for k in ("time", "high", "low"))
    dt = tape.bell
    close = tape.data.close.to_numpy()
    unit = tape.unit * tape.scale
    for h, result in paths.items():
        for k in ("minute_touch", "minute_day", "minute_low", "minute_high"):
            result[k] = np.full(len(i), np.nan)
        candidates = np.flatnonzero(np.isfinite(result["touch"]) & (a == "OANDA_M1"))
        for x in candidates:
            j = i[x]
            left, right = np.searchsorted(t, [dt[j], dt[j + h]], side="right")
            if right <= left or t[right - 1] < dt[j + h] - 60:
                continue
            # At least half a normal weekday of observations per session on average.
            if right - left < 720 * h:
                continue
            contained = (lo[left:right] <= pre[x]) & (hi[left:right] >= pre[x])
            seen = contained.any()
            stop = left + contained.argmax() if seen else right
            result["minute_touch"][x] = float(seen)
            if seen:
                result["minute_day"][x] = dt.searchsorted(t[stop]) - j
            up = close[j] > pre[x]
            price, sign = (hi, 1.) if up else (lo, -1.)
            for end, key in [(stop, "minute_low"), (stop + int(seen), "minute_high")]:
                m = ((price[left:end] - close[j]) * sign).max(initial=0.)
                result[key][x] = m / unit[j]


def matching_clock(first, scale, ordinary, half=None):
    """Same wall clock on ordinary weekdays. Never match a 10:00 bar to 08:30."""
    result = []
    for start in (0, len(DAYS)):
        take = slice(start, start + len(DAYS))
        args = (first[take], scale[take], ordinary[take], DAYS.weekday.to_numpy())
        if half is None:
            c = matching(*args)
        else:
            c = np.full((len(DAYS), 3), -1, dtype=int)
            for value in (0, 1):
                include = half[take] == value
                c[include] = matching(*args, eligible=include)[include]
        result.append(np.where(c >= 0, c + start, -1))
    return np.vstack(result)


def intervals(tape, states, daily):
    i, pre, hour, source, raw = anchors(tape)
    unit = tape.unit[i] * tape.scale[i]
    to_close = (tape.data.close.to_numpy()[i] - pre) / unit
    h1 = (hour - pre) / unit
    half = half_flags(h1, to_close)
    ordinary = np.tile(states.ordinary.to_numpy(), 2) & donor_mask(tape, states)[i]
    ctrl = matching_clock(to_close, tape.scale[i], ordinary)
    first_ctrl = matching_clock(h1, tape.scale[i], ordinary, half)
    paths = {h: route(tape, i, pre, to_close, h) for h in (5, 10)}
    if raw is not None:
        minute_check(tape, raw, i, pre, source, paths)
    out = {}
    for h in HS:
        f, _ = tape.after(h)
        after = f[i].copy()
        after[~np.isfinite(daily[h]["first"].to_numpy())] = np.nan
        out["pre", h] = view(GRID, to_close, after, tape.fee[i], ctrl)
        out["hour", h] = view(GRID, np.where(np.isfinite(half), h1, np.nan), after, tape.fee[i], first_ctrl, {"hour_close": to_close})
        if h in paths:
            valid = np.isfinite(paths[h]["touch"])
            out["touch", h] = view(GRID, to_close, np.where(valid, after, np.nan), tape.fee[i], ctrl, paths[h])
    for frame in out.values():
        frame["anchor"] = source
        frame["pre_to_close"] = to_close
        frame["hour"] = h1
        frame["half"] = half
    return out
