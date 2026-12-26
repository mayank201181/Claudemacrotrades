"""C23 E. Point-in-time facts, then separate flags with explicit coverage.

Input is a single sorted market tape, one row per observed session. Prices
and adjusted return indices never leave this module. Batched shape searches
work best with OPENBLAS_NUM_THREADS=1 set before starting Python.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

if __package__:
    from .positioning import positions
else:
    from positioning import positions


# Pair only different families. The two momentum measurements and two
# volatility measurements are distinct statistics, each with its own control.
FAMILIES = {
    "season_for": "season", "season_against": "season",
    "season10_for": "season", "season10_against": "season",
    "season20_for": "season", "season20_against": "season",
    "analog_for": "analog", "analog_against": "analog",
    "mom_improving": "momentum", "gap_for": "gap",
    "crowd_for": "position", "crowd_against": "position",
    "vol_high": "volatility", "vol_low": "volatility",
    "narrowing": "width", "alone": "company", "company": "company",
}


def _divide(num, den):
    a, b = np.broadcast_arrays(num, den)
    ok = np.isfinite(a) & np.isfinite(b) & (b > 0)
    return np.divide(a, b, out=np.full(a.shape, np.nan), where=ok)


def _summary(x, name, out):
    n = np.isfinite(x).sum(axis=1)
    out[name + "_n"] = n
    out[name + "_up"] = (x > 0).sum(axis=1)
    out[name + "_down"] = (x < 0).sum(axis=1)
    med = np.full(len(x), np.nan)
    if (n > 0).any():
        med[n > 0] = np.nanmedian(x[n > 0], axis=1)
    out[name + "_median"] = med


def _segment_start(df):
    """Repeated segment names separated by another feed are separate runs."""
    if "segment" not in df:
        return np.zeros(len(df), dtype=np.intp)
    changed = df.segment.ne(df.segment.shift()).to_numpy()
    return np.maximum.accumulate(np.where(changed, np.arange(len(df)), 0))


def _complete(value, h):
    """True at each start whose entire h-session outcome interval is observed."""
    missing = np.r_[0, np.cumsum(~np.isfinite(value))]
    return missing[h+1:] == missing[:-h-1]


def _season(days, value, vol, q, out, segment):
    """One matched date in each prior year, using no current-year anchor.

    First quote on/after month-day, no more than seven calendar days late.
    Feb 29 rolls to Mar 1 in non-leap years. December holidays can move
    the historical entry to early January. Each horizon must end before t.
    """
    months = days[q].astype("datetime64[M]")
    delta = days[q] - months.astype("datetime64[D]")
    years = int(days[-1].astype("datetime64[Y]").astype(int) -
                days[0].astype("datetime64[Y]").astype(int))
    offsets = np.arange(1, years+1) * np.timedelta64(12, "M")
    target = (months[:, None]-offsets).astype("datetime64[D]") + delta[:, None]
    anchor = days.searchsorted(target)
    in_time = (days[anchor] - target) <= np.timedelta64(7, "D")
    for h in (10, 20):
        z = np.full(anchor.shape, np.nan)
        valid = in_time & (anchor+h < q[:, None])
        hist = anchor[valid]
        valid[valid] = _complete(value, h)[hist] & (hist >= segment[hist+h])
        a = anchor[valid]
        z[valid] = _divide(value[a+h]-value[a], vol[a]*np.sqrt(h))
        _summary(z, "season" + str(h), out)


def _choose(scores):
    """Highest path correlation, ties to most recent. Mutates the work row."""
    chosen = []
    for _ in range(5):
        j = int(scores.argmax())
        if not np.isfinite(scores[j]):
            break
        chosen.append(j)
        # A candidate occupies 120 path + 60 outcome sessions, inclusive.
        scores[max(0, j-179):j+180] = -np.inf
    return chosen


def _analogs(days, close, value, vol, q, out, segment):
    """Five nearest non-overlapping path+outcome blocks strictly before query.

    Euclidean distance between z-scored paths orders matches exactly like
    decreasing correlation. Centering then unit L2 normalization removes scale.
    """
    n = len(close)
    starts = q-119
    results = np.full((len(q), 5), np.nan)
    dates = [""] * len(q)
    signs = [""] * len(q)
    eligible = np.flatnonzero((starts >= 180) & (starts >= segment[q]))
    if len(eligible):
        paths = np.lib.stride_tricks.sliding_window_view(close, 120).copy()
        paths -= paths.mean(axis=1, keepdims=True)
        norm = np.linalg.norm(paths, axis=1)
        good = (norm > 0) & np.isfinite(norm)
        paths /= np.where(good, norm, 1)[:, None]
        paths[~good] = 0
        # Each element is the index of the last close of a historical path.
        end = np.arange(119, starts[eligible].max()-60)
        available = (good[:len(end)] & _complete(value, 60)[end]
                     & (vol[end] > 0) & np.isfinite(vol[end])
                     & (end-119 >= segment[end+60]))
        labels = days.astype(str)
        for block in range(0, len(eligible), 128):
            rows = eligible[block:block+128]
            # Reverse candidate order once to favor newer exact ties.
            k = starts[rows].max() - 179
            similarities = paths[starts[rows]] @ paths[:k].T
            similarities[:, ~available[:k]] = -np.inf
            for r, scores in zip(rows, similarities):
                if not good[starts[r]]:
                    continue
                limit = starts[r]-179
                choices = _choose(scores[:limit][::-1])
                if not choices:
                    continue
                idx = end[limit-1-np.array(choices)]
                z = (value[idx+60] - value[idx]) / (vol[idx]*np.sqrt(60))
                results[r, :len(z)] = z
                dates[r] = " ".join(labels[idx])
                signs[r] = " ".join("up" if v > 0 else "down" if v < 0 else "flat" for v in z)
    _summary(results, "analog", out)
    out["analog_dates"] = dates
    out["analog_outcomes"] = signs


def features(market, df, indices):
    """Return facts in the requested order, indexed by integer session number.

    df columns: date, close (range), value (return index), vol (daily SD60
    in value units), start (stay start row or -1), peers (other active stays,
    missing if none measured). The query can include dates outside stays.
    """
    q = np.asarray(indices, dtype=np.intp)
    days = df.date.to_numpy(dtype="datetime64[D]")
    if (not len(days) or np.isnat(days).any() or np.any(days[1:] <= days[:-1])
            or q.ndim != 1 or np.any(q < 0) or np.any(q >= len(days))):
        raise ValueError("Expected sorted unique dates and valid session indices")
    close, value = df.close.astype(float), df.value.astype(float)
    vol = df.vol.to_numpy(dtype=float)
    out = {}
    segment = _segment_start(df)
    span = q - segment[q] + 1
    _season(days, value.to_numpy(), vol, q, out, segment)
    _analogs(days, close.to_numpy(), value.to_numpy(), vol, q, out, segment)
    clocks = df.clock.to_numpy()[q] if "clock" in df else None
    out.update(positions(market, days[q], clocks))
    daily_sd = close.diff().rolling(60).std().to_numpy()
    gap = close.rolling(20).mean()-close.rolling(100).mean()
    out["ma_gap"] = _divide(gap.to_numpy()[q], daily_sd[q]*np.sqrt(20))
    out["ma_gap"][span < 100] = np.nan
    delta = value.diff(20).diff(5)
    out["momentum_change"] = _divide(delta.to_numpy()[q], vol[q]*np.sqrt(20))
    out["momentum_change"][span < 26] = np.nan
    sd20 = value.diff().rolling(20).std()
    baseline = sd20.shift(1).rolling(252).median()
    out["vol_ratio"] = _divide(sd20.to_numpy()[q], baseline.to_numpy()[q])
    out["vol_ratio"][span < 273] = np.nan
    width = (close.rolling(10).max()-close.rolling(10).min()).to_numpy()
    start = df.start.iloc[q].fillna(-1).to_numpy(dtype=np.intp)
    # Disjoint windows; keep short or unobserved episodes unclassified.
    ok = (start >= segment[q]) & (start+19 <= q)
    first = np.full(len(q), np.nan)
    first[ok] = width[start[ok]+9]
    out["width_ratio"] = _divide(width[q], first)
    out["peers"] = df.peers.to_numpy(dtype=float)[q]
    return pd.DataFrame(out, index=q)


def _season_flags(col, add, s):
    """Both windows have enough history. A conflict is neutral."""
    def seasonal(h):
        base = f"season{h}_"
        n, up, down, med = map(col, (base+"n", base+"up", base+"down", base+"median"))
        observed = (n >= 10) & np.isfinite(med)
        rising = (100*up >= 65*n) & (med >= .25)
        falling = (100*down >= 65*n) & (med <= -.25)
        direction = np.where(rising, 1, np.where(falling, -1, 0))
        add(base+"for", observed, s*direction > 0)
        add(base+"against", observed, s*direction < 0)
        return observed, direction

    ok10, d10 = seasonal(10)
    ok20, d20 = seasonal(20)
    # Either qualifies, neither contradicts; conflicts are neutral.
    add("season_for", ok10 & ok20, s*(d10+d20) > 0)
    add("season_against", ok10 & ok20, s*(d10+d20) < 0)


def seasonal_support(df, indices, side):
    """Same primary season_for flag for sensitivity studies, no analog search."""
    q = np.asarray(indices, dtype=np.intp)
    days = df.date.to_numpy(dtype="datetime64[D]")
    facts = {}
    _season(days, df.value.to_numpy(dtype=float), df.vol.to_numpy(dtype=float), q, facts,
            _segment_start(df))
    s = np.broadcast_to(np.asarray(side, dtype=float), (len(q),))
    result = {}

    def add(name, observed, yes):
        if name == "season_for":
            result[name] = np.where(observed & (np.abs(s) == 1), yes, np.nan)

    _season_flags(facts.__getitem__, add, s)
    return result["season_for"]


def flags(facts, side):
    """Arrays of one, zero, or NaN (unknown). Low side +1, high side -1.

    For crowding, the tail associated with a *potential unwind* is for the
    turn: a low net in a low stay, a high net in a high stay. Gap and change
    signs, seasonality and analog directions are all in market space.
    """
    s = np.broadcast_to(np.asarray(side, dtype=float), (len(facts),))
    known = np.abs(s) == 1
    out = {}

    def add(name, observed, yes):
        out[name] = np.where(known & observed, yes, np.nan).astype(float)

    def col(name):
        return facts[name].to_numpy(dtype=float)

    _season_flags(col, add, s)
    direction = col("analog_up") - col("analog_down")
    add("analog_for", col("analog_n") == 5, direction*s == 5)
    add("analog_against", col("analog_n") == 5, direction*s == -5)
    delta, gap = col("momentum_change"), col("ma_gap")
    add("mom_improving", np.isfinite(delta), delta*s > 0)
    add("gap_for", np.isfinite(gap), gap*s > 0)
    crowding = (col("cftc_rank") - 50)*s
    add("crowd_for", np.isfinite(crowding), crowding <= -40)
    add("crowd_against", np.isfinite(crowding), crowding >= 40)
    rv, width, peers = col("vol_ratio"), col("width_ratio"), col("peers")
    add("vol_high", np.isfinite(rv), rv > 1)
    add("vol_low", np.isfinite(rv), rv < 1)
    add("narrowing", np.isfinite(width), width < 1)
    add("alone", np.isfinite(peers), peers == 0)
    add("company", np.isfinite(peers), peers > 0)
    return {key: out[key] for key in FAMILIES}
