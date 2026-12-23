"""Common, point-in-time attention statistics. Standard library only, no I/O to providers.

History is dated at the frequency of the *metric*. Pass completed observations
only, and put None at missing periods to preserve the horizon. Dates describe
availability in the supplied vintage. A revised series cannot recover past vintages.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Mapping
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile


def _date(d):
    if isinstance(d, datetime):
        return d.date()
    return d if isinstance(d, date) else date.fromisoformat(d)


def session_age(obs_date, as_of):
    """Completed weekdays after the observation through the given cutoff.

    Pass age= or stale= to score for a venue calendar or publication clock.
    """
    start, end = _date(obs_date), _date(as_of)
    weeks, days = divmod(max((end - start).days, 0), 7)
    return weeks * 5 + sum((start.weekday() + i + 1) % 7 < 5 for i in range(days))


def expires_at(start, stop, current):
    """First whole second a monotone venue check fails, capped at stop.

    Callers supply timezone-aware UTC timestamps at whole seconds and the
    native session calendar. A maximum horizon bounds calendar work.
    """
    if start.tzinfo is None or stop.tzinfo is None or start > stop:
        raise ValueError("Invalid venue clock")
    if not current(start):
        return start
    low, high = 0, int((stop - start).total_seconds())
    while high - low > 1:
        mid = (low + high) // 2
        if current(start + timedelta(seconds=mid)):
            low = mid
        else:
            high = mid
    return start + timedelta(seconds=high)


def _number(v):
    if v is None or isinstance(v, (bool, str, bytes)):
        return None
    try:
        value = float(v)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def percentile(values, current, min_n=1):
    """Midrank in percent. The caller chooses which sample to rank against."""
    x = _number(current)
    if x is None:
        return None
    n = below = equal = 0
    for value in values:
        v = _number(value)
        if v is not None:
            n += 1
            below += v < x
            equal += v == x
    return 100.0 * (below + 0.5 * equal) / n if n >= max(1, min_n) else None


def place(history, days=364):
    """Where the last close sits between the lowest and highest close of its past 52 weeks, 0 to 100.

    Takes (date, close) pairs in date order, completed sessions only. A reading's percentile ranks the reading. This
    is the side the market itself is on. None without about a year of closes. No price level can be read back from it.
    """
    points = [(_date(d), v) for d, x in history if (v := _number(x)) is not None]
    if not points:
        return None
    end, last = points[-1]
    start = end - timedelta(days=days)
    year = [v for d, v in points if d >= start]
    low, high = min(year), max(year)
    if points[0][0] > start + timedelta(days=31) or len(year) < 40 or high - low <= 4 * math.ulp(max(map(abs, year))):
        return None
    return round(100 * (last - low) / (high - low), 1)


def weighted(magnitude, significance, rarity, depth):
    """Hybrid's original formula and operation order, with inputs on [0, 1]."""
    return round(100 * (.35 * magnitude + .30 * significance + .20 * rarity + .15 * depth), 1)


def _mean_sd(values):
    if min(values) == max(values):
        return values[0], 0.0
    mean = math.fsum(values) / len(values)
    sd = math.hypot(*(v - mean for v in values)) / math.sqrt(len(values) - 1)
    return mean, sd


def _change(slots, lag, value, deltas, index, resolution):
    """Return Δ / sample SD of prior same-horizon changes, and its centered z."""
    if not lag or lag < 1 or lag >= len(slots):
        return None, None
    if deltas is not None:
        delta = _number(deltas[index])
    elif slots[-lag] is not None:
        delta = value - slots[-lag]
    else:
        delta = None
    if delta is None:
        return None, None
    changes = [b - a for a, b in zip(slots, slots[lag:]) if a is not None and b is not None]
    if len(changes) < 10:
        return None, None
    mean, sd = _mean_sd(changes)
    if sd <= resolution:
        return None, None
    return _number(delta / sd), _number((delta - mean) / sd)


def _rounded(v, places=3):
    return None if v is None else round(v, places)


def score(value, history, *, tab, item_id, label, obs_date, as_of, x=None,
          link=None, stale=None, age=None, signal=None, reason=None, flip=False,
          new=False, min_n=20, lags=(5, 21), lookback=None, deltas=None, change_slots=None):
    """Describe a reading. Invalid, future or insufficient readings return None.

    History is a mapping or iterable of (date, value). Only dates strictly
    before obs_date count. Latest supplied vintage wins on a repeated date.
    Lags default to daily sessions. Use (1,4) weekly, (None,1) monthly.
    deltas optionally supplies exact current numerators. change_slots may
    supply a matched prior series for changes only (e.g. same-weekday COT).
    Callers decide where transitions are meaningful, e.g. a TL1 label flip.
    A valid non-event has signal=None and is omitted by report().
    """
    current = _number(value)
    try:
        obs, cutoff = _date(obs_date), _date(as_of)
    except (TypeError, ValueError):
        return None
    if current is None or obs > cutoff:
        return None
    prior = {}
    for stamp, v in history.items() if isinstance(history, Mapping) else history:
        try:
            d = _date(stamp)
        except (TypeError, ValueError):
            continue
        if d < obs:
            prior[d] = _number(v)
    slots = [prior[k] for k in sorted(prior)]
    return _score_slots(current, slots, tab=tab, item_id=item_id, label=label, obs=obs, cutoff=cutoff,
                        x=x, link=link, stale=stale, age=age, signal=signal, reason=reason, flip=flip,
                        new=new, min_n=min_n, lags=lags, lookback=lookback, deltas=deltas, change_slots=change_slots)


def _score_slots(current, slots, *, tab, item_id, label, obs, cutoff, x=None,
                 link=None, stale=None, age=None, signal=None, reason=None, flip=False,
                 new=False, min_n=20, lags=(5, 21), lookback=None, deltas=None, change_slots=None):
    """Shared calculation after date, uniqueness and value checks.

    The C13 replay can validate an ordered tape once, then pass its prior
    slices here. Slots are strictly before obs, finite floats or None, with
    missing periods retained. General callers should use score().
    """
    values = [v for v in slots if v is not None]
    n = len(values)
    if n < max(2, min_n):
        return None

    # Share the sorted prior sample between its median and midrank. Every
    # slot has already been validated, including during historical replay.
    ordered = sorted(values)
    pc = 50.0 * (bisect_left(ordered, current) + bisect_right(ordered, current)) / n
    center = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    # Subtraction can turn a perfectly constant step into a tiny, nonzero
    # variance. Use the precision of the underlying levels for both changes.
    scale = abs(center) if ordered[0] >= 0 or ordered[-1] <= 0 else median(abs(v) for v in ordered)
    resolution = 4 * math.ulp(scale)
    mad = median(abs(v - center) for v in ordered)
    z = _number((current - center) / (1.4826 * mad)) if mad > resolution else None
    mean, sd = _mean_sd(values)
    plain = _number((current - mean) / sd) if sd > resolution else None
    prior = slots if change_slots is None else change_slots
    week, zw = _change(prior, lags[0], current, deltas, 0, resolution)
    month, zm = _change(prior, lags[1], current, deltas, 1, resolution)
    move, period = max(((week, '1w'), (month, '1m')), key=lambda pair: abs(pair[0] or 0))
    if not signal:
        if new:
            signal = "NEW"
        elif flip:
            signal = "FLIP"
        elif (pc >= 98 or pc <= 2) and max(max(values), current) - min(min(values), current) > resolution:
            signal = "EXTREME HIGH" if pc >= 98 else "EXTREME LOW"
        elif abs(move or 0) >= 2:
            signal = "SURGE" if move > 0 else "DROP"

    # Size includes an uncentered move. Significance asks how unusual the
    # move is after removing drift. Neither term is a test of future returns.
    size = z if z is not None else plain
    magnitude = min(1, max(abs(size or 0), abs(move or 0)) / 6)
    significance = min(1, max(abs(v or 0) for v in (plain, zw, zm)) / 4)
    rarity = abs(pc - 50) / 50
    depth = min(n / 120, 1)
    if reason is None:
        reason = f"{pc:.1f} pctl vs {lookback or f'{n} prior observations'}"
        if move is not None:
            reason += f", {move:+.1f} sd in {period}"
    if link is None and tab in {"cftc", "technicals", "countries", "analogs", "hybrid"}:
        link = f"?view={tab}"
    age = session_age(obs, cutoff) if age is None else max(0, int(age))
    return dict(tab=tab, id=str(item_id), label=label, signal=signal,
                score=weighted(magnitude, significance, rarity, depth),
                pctl=round(pc, 2), z=_rounded(z),
                chg_1w_sd=_rounded(week), chg_1m_sd=_rounded(month),
                obs_date=obs.isoformat(), age=age, stale=age > 0 if stale is None else bool(stale),
                reason=reason, link=link, x={**(x or {}), "n": n, "z_plain": _rounded(plain),
                    "magnitude": round(magnitude, 4), "significance": round(significance, 4),
                    "rarity": round(rarity, 4), "depth": round(depth, 4)})


TOP = 50     # rows kept per tab edition (owner, 17 Dec 2026: top 50, 20 shown)


def big_change(row):
    """Published C11 reading changes. CFTC instead checks each participant chart."""
    delta = row.get("chg_1w_sd")
    return (row["tab"] != "cftc" and not row.get("stale", False)
            and (row["signal"] in ("FLIP", "SURGE", "DROP")
                 or type(delta) in (int, float) and math.isfinite(delta) and abs(delta) >= 2))


def report(rows, as_of, *, limit=TOP, **extra):
    """Prefer a current alert to an old one. Count distinct flagged items."""
    ranked = sorted((r for r in rows if r and r["signal"]),
                    key=lambda r: (r["stale"], -r["score"], r["id"], r["label"], r["signal"]))
    best = {}
    for r in ranked:
        best.setdefault(r["id"], r)
    winners = list(best.values())
    selected = winners[:limit]
    day = _date(as_of).isoformat()
    if "built_at" in extra:
        # Attach only to a finished publication, after all ranking and caps.
        from .forward import attach
        selected = attach(selected, day)
        # C14 needs changes below the tab cutoff. Keep the same winner
        # per item and avoid duplicating the optional forward table.
        more = [r for r in winners[limit:] if big_change(r)]
        if more:
            extra["extra_changes"] = more
    return dict(as_of=day, count=len(best), rows=selected, **extra)


def validate_forward(row, as_of):
    """Optional on legacy reports, otherwise allow aggregate statistics only."""
    if "fwd" in row:
        from .forward import band, validate
        validate(row["fwd"], as_of)
        if row["fwd"]["band"] != band(row["score"]):
            raise ValueError("Wrong attention score band")


def write_report(path, doc):
    """Only replace a complete edition, and never serialize non-finite JSON."""
    path = Path(path)
    for row in doc.get("rows", []):
        validate_forward(row, doc.get("as_of"))
    data = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp.write(data + "\n")
    Path(tmp.name).replace(path)
