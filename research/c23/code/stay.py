"""Point-in-time C23 card facts. No I/O, dependencies, prices in output or clock.

card_facts([(session_date, close), ...], as_of=due_session) works on closes
alone. Pass aligned highs and lows for MACD / ATR. Pass aligned adjusted
values for follow-through on funds and futures, or None *per row* to withhold
it. Use segment IDs at source changes. The caller supplies clean, completed
sessions and the correct market cut.
"""

from bisect import bisect_left, insort
from collections import deque
from datetime import date
from math import fsum, isfinite
from statistics import median

LENGTHS = (63, 126, 252, 504, 1260)
EPS = 1e-12
SIDES = {1: "low", -1: "high", 0: None}


def positions(close, length):
    """Inclusive trailing range fractions. Partial and flat windows are unknown."""
    return _ranges(close, length, ())[0]


def _ranges(close, length, breaks):
    """Retain history across joined sources, restart after a >30-day hole."""
    if length < 2:
        raise ValueError("range must span at least two sessions")
    bottom, top = deque(), deque()
    result, width, first = [None] * len(close), [None] * len(close), 0
    for i, x in enumerate(close):
        if i in breaks:
            bottom.clear()
            top.clear()
            first = i
        while bottom and close[bottom[-1]] >= x:
            bottom.pop()
        while top and close[top[-1]] <= x:
            top.pop()
        bottom.append(i)
        top.append(i)
        if bottom[0] <= i - length:
            bottom.popleft()
        if top[0] <= i - length:
            top.popleft()
        lo, hi = close[bottom[0]], close[top[0]]
        if i - first >= length - 1 and hi > lo:
            width[i] = hi - lo
            result[i] = (x - lo) / width[i]
    return result, width


def _distance(p, side):
    return p if side == 1 else 1 - p


def range_runs(pos, side, zone=0.10):
    """25% exit sensitivity. List of (start, exclusive end), None end = open.

    A start is observable only after clearing 25% at least once. A flat
    window censors an open spell, so it cannot enter the completed sample.
    """
    if side not in (1, -1) or not 0 < zone <= 0.25:
        raise ValueError("invalid side or zone")
    runs, start, ready = [], None, False
    for i, p in enumerate(pos):
        if p is None or not isfinite(p):
            start, ready = None, False
        elif _distance(p, side) > 0.25 + EPS:
            if start is not None:
                runs.append((start, i))
            start, ready = None, True
        elif ready and start is None and _distance(p, side) <= zone + EPS:
            start = i
    if start is not None:
        runs.append((start, None))
    return runs


def _cuts(labels, n):
    """Contiguous spans from distinct feed segments."""
    if labels is not None:
        if len(labels) != n:
            raise ValueError("unaligned source labels")
        for i in range(1, n):
            if labels[i] != labels[i - 1]:
                yield i


def _spells(flags, side, require_clear, segments=None, beyond=None):
    """A third consecutive clearance confirms the end, dated on the last hit.

    Unknown range positions interrupt observation. After the warm-up or a
    flat range, wait for three observed clearances before accepting a start.
    """
    start = last = None
    armed, misses = not require_clear, 0
    for i, flag in enumerate(flags):
        if segments is not None and i and segments[i] != segments[i - 1]:
            start, armed, misses = None, not require_clear, 0
        if flag is None:
            start, armed, misses = None, False, 0
        elif flag == side:
            misses = 0
            if armed:
                if start is None:
                    start = i
                last = i
        elif beyond is not None and not beyond[i]:
            misses = 0  # an off-zone close inside the margin interrupts clearance
        else:
            misses += 1
            if misses == 3:
                if start is not None:
                    yield start, last, i
                    start = None
                armed = True
    if start is not None:
        yield start, last, None


def _zones(pos, zone=0.10):
    return [None if p is None or not isfinite(p) else _side(p, zone, 1 - zone) for p in pos]


def episodes(pos, side, zone=0.10, segments=None, *, atr_fraction=None, m=0):
    """(start, last_inside, confirmed_on) indices, +1 low or −1 high.

    For the main rule give m=0.5 and ATR divided by each rolling width.
    Without an ATR input this lower-level helper returns the m=0 reference.
    A card requires the last qualifying close to be the actual query date.
    """
    if side not in (1, -1) or not 0 < zone < 0.5 or m < 0:
        raise ValueError("invalid side, zone or margin")
    if segments is not None and len(segments) != len(pos):
        raise ValueError("unaligned source labels")
    return _runs(pos, _zones(pos, zone), side, zone, segments, atr_fraction, m)


def _runs(pos, flags, side, zone, segments, atr_fraction, m):
    beyond = None
    if m:
        if atr_fraction is None or len(atr_fraction) != len(pos):
            raise ValueError("an ATR margin requires aligned ATR / width")
        beyond = [p is not None and x is not None and isfinite(x) and
                  _distance(p, side) > zone + m * x + EPS for p, x in zip(pos, atr_fraction)]
    return list(_spells(flags, side, True, segments, beyond))


def boundaries(days, sources=None):
    """Return a unique block per contiguous source span plus range restarts."""
    hard, blocks = set(), [0]
    if sources is not None and len(sources) != len(days):
        raise ValueError("unaligned source labels")
    dates = [date.fromisoformat(day) for day in days]
    for i in range(1, len(days)):
        if (dates[i] - dates[i-1]).days > 30:
            hard.add(i)
        split = i in hard or (sources is not None and sources[i] != sources[i-1])
        blocks.append(blocks[-1] + int(split))
    return blocks, hard


def simple_atr(days, close, high, low, blocks, atr_ratio=None):
    """Simple ATR(14) for exits only. Wilder ATR remains separate in MACD."""
    n = len(days)
    absolute, tr, mad, actual = ([None] * n for _ in range(4))
    for i in range(1, n):
        if blocks[i] == blocks[i-1]:
            prev = close[i-1]
            absolute[i] = abs(close[i] - prev)
            if high is not None and low is not None:
                h, l = high[i], low[i]
                if h is not None and l is not None and l < h and l <= close[i] <= h:
                    tr[i] = max(h-l, abs(h-prev), abs(l-prev))
        if i >= 14 and blocks[i] == blocks[i-14]:
            mad[i] = fsum(absolute[i-13:i+1]) / 14
            win = tr[i-13:i+1]
            if None not in win:
                actual[i] = fsum(win) / 14
    paired = [a / d for day, a, d in zip(days, actual, mad) if day >= "2006-01-01" and a and d]
    if atr_ratio is not None:
        if not isfinite(atr_ratio) or atr_ratio <= 0:
            raise ValueError("ATR ratio must be finite and positive")
        ratio, method = atr_ratio, "supplied"
    elif paired:
        ratio, method = median(paired), "market_since_2006"
    else:
        ratio, method = 1.0, "uncalibrated_mean_absolute_change"
    proxy = [x is None and d is not None for x, d in zip(actual, mad)]
    atr = [d * ratio if flag else x for x, d, flag in zip(actual, mad, proxy)]
    return atr, proxy, method


def _smooth(xs, length, alpha, max_gap=0):
    """SMA seed and recursive smoothing. No output on skipped sessions."""
    out = [None] * len(xs)
    state, seed, gap = None, [], 0
    for i, x in enumerate(xs):
        if x is None:
            gap += 1
            if gap > max_gap:
                state = None
                seed.clear()
            continue
        gap = 0
        if state is None:
            seed.append(x)
            if len(seed) == length:
                state = fsum(seed) / length
        else:
            state = alpha * x + (1 - alpha) * state
        out[i] = state
    return out


def _quantile(ordered, q):
    at = q * (len(ordered) - 1)
    lo = int(at)
    return ordered[lo] + (at - lo) * (ordered[lo + 1] - ordered[lo])


def _cutoffs(ratio):
    # At i, the sorted multiset contains only observations from [i-756, i).
    p05, p95, window = [None] * len(ratio), [None] * len(ratio), []
    for i, x in enumerate(ratio):
        if i >= 756:
            if len(window) >= 681:
                p05[i] = _quantile(window, 0.05)
                p95[i] = _quantile(window, 0.95)
            old = ratio[i - 756]
            if old is not None:
                window.pop(bisect_left(window, old))
        if x is not None:
            insort(window, x)
    return p05, p95


def _ages(flags):
    """Calendar of observed sessions, including up to two off days internally."""
    start, last = {}, {}
    ages = [0] * len(flags)
    for i, side in enumerate(flags):
        if side:
            if i - last.get(side, -4) > 3:
                start[side] = i
            last[side] = i
            ages[i] = i - start[side] + 1
    return ages


def _side(x, lo, hi):
    if x is None or lo is None or hi is None:
        return 0
    return int(x <= lo + EPS) - int(x >= hi - EPS)


def oscillators(close, high=None, low=None, segments=None):
    """Aligned lists. Sides +1 low, −1 high, 0 off or unavailable. No H/L proxy."""
    n = len(close)
    cuts = list(_cuts(segments, n))
    if cuts:
        result = {}
        for a, b in zip([0] + cuts, cuts + [n]):
            part = oscillators(close[a:b], high[a:b] if high is not None else None,
                               low[a:b] if low is not None else None)
            for key, readings in part.items():
                result.setdefault(key, []).extend(readings)
        return result
    delta = [None] + [close[i] - close[i - 1] for i in range(1, n)] if n else []
    up = _smooth([max(x, 0) if x is not None else None for x in delta], 14, 1/14)
    down = _smooth([max(-x, 0) if x is not None else None for x in delta], 14, 1/14)
    rsi = [None if g is None else 100 * g / (g + l) if g + l else 50.0
           for g, l in zip(up, down)]
    rsi_side = [_side(x, 30, 70) for x in rsi]

    tr = [None] * n
    if high is not None and low is not None:
        if len(high) != n or len(low) != n:
            raise ValueError("unaligned high or low")
        for i in range(1, n):
            h, l, prev = high[i], low[i], close[i - 1]
            if h is not None and l is not None and isfinite(h) and isfinite(l) and l < h and l <= close[i] <= h:
                tr[i] = max(h - l, abs(h - prev), abs(l - prev))
    atr = _smooth(tr, 14, 1/14, max_gap=2)
    fast, slow = _smooth(close, 12, 2/13), _smooth(close, 26, 2/27)
    line = [f - s if s is not None else None for f, s in zip(fast, slow)]
    signal = _smooth(line, 9, 2/10)
    ratio = [x / a if a and x is not None else None for x, a in zip(line, atr)]
    signal_ratio = [x / a if a and x is not None else None for x, a in zip(signal, atr)]
    p05, p95 = _cutoffs(ratio)
    macd_side = [_side(x, lo, hi) for x, lo, hi in zip(ratio, p05, p95)]
    return dict(rsi=rsi, rsi_side=rsi_side, rsi_age=_ages(rsi_side),
                macd_atr=ratio, signal_atr=signal_ratio, macd_p05=p05, macd_p95=p95,
                macd_side=macd_side, macd_age=_ages(macd_side))


def _indicator_runs(flags, side, segments=None):
    return _spells(flags, side, require_clear=False, segments=segments)


def _direction(values, i, h, segments):
    if i is None or i + h >= len(values):
        return None
    if segments is not None and segments[i] != segments[i + h]:
        return None
    if any(x is None for x in values[i:i + h + 1]):
        return None
    a, b = values[i], values[i + h]
    return "up" if b > a else "down" if b < a else "flat"


def occurrence(days, close, values, side, flags, run, age, segments=None, proxy=None):
    """One completed episode, optionally shorter than the age of interest."""
    start, last, confirmation = run
    if confirmation is None:
        raise ValueError("past episode needs an observed exit")
    hit = next((j for j in range(start + age - 1, last + 1) if flags[j] == side), None)
    record = min(side * x for x in close[start:last + 1])
    full = last + 60 < len(days) and (segments is None or segments[last] == segments[last + 60])
    new = next((j for j in range(last + 1, last + 61)
                if side * close[j] < record), None) if full else None
    return dict(start=days[start], end=days[last], length=last - start + 1,
                confirmed_on=days[confirmation], end_type="third_outside",
                closes_outside=sum(f != side for f in flags[start:last+1]),
                proxy_used=any(proxy[start:confirmation+1]) if proxy is not None else False,
                entry=days[hit] if hit is not None else None,
                entry_age=hit - start + 1 if hit is not None else None,
                next_10=_direction(values, hit, 10, segments), next_60=_direction(values, hit, 60, segments),
                after_end_60=_direction(values, last, 60, segments),
                record_held_60=(new is None) if full else None,
                first_new_record=days[new] if new is not None else None)


def _history(days, close, values, side, flags, runs, since, segments, proxy=None):
    """Rank against completed spells only. Include ties in the reached count."""
    active = runs[-1][0] if runs and runs[-1][1] == len(days) - 1 else None
    if active is None:
        return dict(side=SIDES[side], age=None, start=None, left_censored=True,
                    rank=None, prior_n=None, prior_reached=None, closes_outside=None, history=[])
    age = len(days) - active
    prior = runs[:-1]
    reached = [r for r in prior if r[1] - r[0] + 1 >= age]
    longer = sum(r[1] - r[0] + 1 > age for r in reached)
    # The fallback is context. Its shorter spells have no entry at this age.
    show = reached or sorted(prior, key=lambda r: (r[0] - r[1], -r[0]))[:5]
    history = [occurrence(days, close, values, side, flags, r, age, segments, proxy) for r in show]
    return dict(side=SIDES[side], start=days[active], age=age, left_censored=False,
                since=days[since], rank=1 + longer, n_including_current=len(runs),
                prior_n=len(prior), prior_reached=len(reached), history=history,
                closes_outside=sum(f != side for f in flags[active:]),
                proxy_used=any(proxy[active:]) if proxy is not None else False,
                prior_using_proxy=(sum(any(proxy[a:c+1]) for a, _, c in prior) if proxy is not None else 0),
                history_basis="reached_age" if reached else "five_longest")


def _ma5(days, close):
    if len(days) < 5:
        return dict(side=None, since=None)

    def relation(i):
        gap = close[i] - fsum(close[i - 4:i + 1]) / 5
        return "above" if gap > EPS else "below" if gap < -EPS else "at"

    i = len(days) - 1
    side = relation(i)
    while i > 4 and relation(i - 1) == side:
        i -= 1
    return dict(side=side, since=days[i])


def _number(x):
    if x is None or x == "":
        return None
    x = float(x)
    return x if isfinite(x) else None


def _iso(day):
    return date.fromisoformat(str(day)).isoformat()


def mark(row):
    """This gate deliberately cannot see any subsequent move."""
    spell = row["zones"].get("252", {})
    n, reached = spell.get("prior_n"), spell.get("prior_reached")
    if not spell:
        if "positions" in row and row["positions"].get("252") is None:
            return "no", "There is no usable one-year range."
        return "no", "The close is in the middle 80% of its one-year range."
    if not n:
        return "no", "No reliable earlier count is available for the one-year stay."
    yes = 5 * (n - reached) >= 4 * n
    thin = ", with fewer than five as long" if reached < 5 else ""
    reason = f"{n - reached} of {n} earlier stays near this one-year {spell['side']} ended sooner{thin}."
    return ("yes" if yes else "no"), reason


def card_facts(closes, *, as_of=None, highs=None, lows=None, values=None,
               segments=None, atr=None, is_proxy=None, atr_ratio=None):
    """Return JSON-ready facts from strictly increasing (ISO date, close) pairs.

    The latest supplied session on or before as_of determines every statistic.
    All optional columns align one-to-one with closes. The MACD Wilder ATR
    skips one or two missing high/low bars and resets after a longer gap.
    The exit ATR needs all 14 true ranges or uses its change-based proxy.
    Blank or invalid closes and duplicate dates must be resolved upstream.
    Labels in segments reset all clocks and indicator seeds on change.
    Only the trailing price range keeps its warm-up unless a gap exceeds
    30 calendar days. Supply daily ATR and aligned is_proxy flags, or let
    the function derive simple ATR. Missing ranges use mean absolute daily
    change times atr_ratio, else the market's paired median since 2006.
    Without any paired observations, supply the class ratio for production.
    The uncalibrated closes-only fallback is marked and uses a ratio of one.
    zones is the main half-ATR exit, one_margin the full-ATR alternative.
    Inspect stale_by_days before displaying any result as current.
    """
    return _study(closes, as_of, highs, lows, values, segments, atr, is_proxy, atr_ratio)[0]


def _study(closes, as_of, highs, lows, values, segments=None,
           atr=None, is_proxy=None, atr_ratio=None):
    """Internal shared pass. Keep indices for the research-only comparison panel."""
    rows = list(closes)
    due = _iso(as_of) if as_of is not None else None
    days, close = [], []
    previous = None
    for stamp, raw in rows:
        day = _iso(stamp)
        if previous is not None and day <= previous:
            raise ValueError("need one row per session in date order")
        previous = day
        if due is not None and day > due:
            continue
        x = _number(raw)
        if x is None:
            raise ValueError("need one finite close per session in date order")
        days.append(day)
        close.append(x)
    if not days:
        raise ValueError("no completed sessions at cut")

    def aligned(xs):
        if xs is None:
            return None
        xs = list(xs)
        if len(xs) != len(rows):
            raise ValueError("column does not align with closes")
        return [_number(x) for x in xs[:len(days)]]

    values = close if values is None else aligned(values)
    if segments is not None:
        segments = list(segments)
        if len(segments) != len(rows):
            raise ValueError("unaligned source labels")
        segments = segments[:len(days)]
    blocks, hard = boundaries(days, segments)
    fresh = next(i for i, b in enumerate(blocks) if b == blocks[-1])
    due = due or days[-1]
    lag = (date.fromisoformat(due) - date.fromisoformat(days[-1])).days
    high, low = aligned(highs), aligned(lows)
    if atr is None:
        if is_proxy is not None:
            raise ValueError("is_proxy requires supplied daily ATR")
        atr, is_proxy, method = simple_atr(days, close, high, low, blocks, atr_ratio)
    else:
        atr = aligned(atr)
        if any(x is not None and x < 0 for x in atr):
            raise ValueError("negative true range")
        proxy_input = aligned(is_proxy)
        if proxy_input is not None and any(flag not in (None, 0, 1) for flag in proxy_input):
            raise ValueError("is_proxy must contain only zero or one")
        is_proxy = [bool(x) for x in proxy_input] if proxy_input is not None else [False] * len(days)
        method = "supplied_daily" if proxy_input is not None else "supplied_daily_assumed_real"
    result = dict(as_of=days[-1], due=due, stale_by_days=lag, first_close=days[0], sessions=len(days),
                  positions={}, zones={}, one_margin={"zones": {}}, reference={"zones": {}},
                  atr_method=method, atr_proxy_today=is_proxy[-1] if atr[-1] is not None else None,
                  ma5=_ma5(days[fresh:], close[fresh:]))
    states = {}
    for length in LENGTHS:
        key = str(length)
        pos, width = _ranges(close, length, hard)
        result["positions"][key] = pos[-1]
        flags = _zones(pos)
        ratio = [x / w if w and x is not None else None for x, w in zip(atr, width)]
        side = flags[-1]
        for m, target in ((.5, result), (1, result["one_margin"]), (0, result["reference"])):
            runs = {s: _runs(pos, flags, s, .10, blocks, ratio, m) for s in (1, -1)}
            states[key, m] = (flags, runs)
            if not side:
                continue
            row = _history(days, close, values, side, flags, runs[side], length - 1,
                           blocks, is_proxy if m else None)
            i = len(days) - 1
            while i > fresh and flags[i - 1] == side:
                i -= 1
            row["strict_age"] = len(days) - i if i > fresh and flags[i - 1] is not None else None
            row["margin"] = m
            if not m:
                row.pop("history")
            target["zones"][key] = row

    osc = oscillators(close, high, low, blocks)
    result["rsi"] = dict(value=osc["rsi"][-1])
    result["macd"] = {key: osc[key][-1] for key in ("macd_atr", "signal_atr", "macd_p05", "macd_p95")}
    for key in ("rsi", "macd"):
        flags = osc[key + "_side"]
        runs = {s: list(_indicator_runs(flags, s, blocks)) for s in (1, -1)}
        states[key, None] = (flags, runs)
        side = flags[-1]
        valid = osc["rsi"] if key == "rsi" else osc["macd_p05"]
        known = valid[-1] is not None and (key == "rsi" or osc["macd_atr"][-1] is not None)
        row = result[key]
        row.update(available=known, side=SIDES[side], age=0 if known else None)
        if side:
            since = next(i for i, x in enumerate(valid) if x is not None)
            row.update(_history(days, close, values, side, flags, runs[side], since, blocks))
    result["extreme"] = bool(result["zones"] or result["rsi"]["side"] or result["macd"]["side"])
    result["interesting"], result["interesting_reason"] = mark(result) if not lag else (
        "no", f"The latest close is stale by {lag} " + ("day." if lag == 1 else "days."))
    return result, states, days, close, values
