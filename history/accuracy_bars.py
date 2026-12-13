"""Checks 3, 4, 5 (comparable closes) and 11. No provider or storage I/O.

Jump thresholds use percentage moves, bp changes for yields and signed pip
changes for forwards. Compare with the preceding 60 usable one-session moves.
At least 20 are needed for MAD. Fixed bands apply even without that history.
Intraday sanity bands are 10% of the open for FX and 30% for other prices
and volatility. Use the absolute opening level so signed energy can cross zero.
"""
from bisect import bisect_left, bisect_right
from datetime import date
from functools import lru_cache
from math import isfinite
from statistics import median

from scripts.freshness import is_session
from .publication import policy

WINDOW, MINIMUM, MULTIPLE = 60, 20, 8
NY = {"nyhour", "duka", "cross"}
SIGNED_ENERGY = {"WTI", "WTI_SPOT", "BRENT", "BRENT_SPOT", "NATGAS", "NATGAS_SPOT", "TTF"}


def _number(value):
    return type(value) in (float, int) and isfinite(value)


def _date(stamp):
    if isinstance(stamp, str):
        try:
            value = date.fromisoformat(stamp)
            if value.isoformat() == stamp:
                return value.toordinal()
        except ValueError:
            pass
    return None


def _units(spec):
    """Displayed unit, close tolerance, fixed daily move band."""
    asset, unit = spec.get("asset_class"), spec.get("unit")
    if asset == "Rates" and unit in ("bp", "%"):
        return "bp", 2, 50
    if unit == "pips":
        return "pips", 2, 100
    if asset == "FX":
        return "%", 0.10, 5
    return "%", 0.25, 50 if asset == "Vol" else 15


def _difference(spec, unit, a, b):
    if unit == "%":
        return 100 * (a - b) / (abs(b) or abs(a) or 1)
    return (a - b) * (100 if unit == "bp" and spec["unit"] == "%" else 1)


def _comparable(spec):
    """Require evidence of matching instruments and cuts. An input, an
    overlapping venue subset or a date label alone cannot confirm a move.
    """
    if spec.get("accuracy_reference") is True:
        return True
    a, b = spec.get("feed"), spec.get("second_feed")
    if a in NY:
        return b in NY and a != b
    if (a, b) in {("cboe", "yahoo"), ("yahoo", "cboe"), ("cboe", "fred"), ("eia", "fred")}:
        return True
    return (spec.get("source"), spec.get("second")) in {
        ("US Treasury", "Fed H.15 via FRED"), ("FRED", "NY Fed"),
        ("China Securities Index", "Yahoo Finance"),
    }


def _violation(key, spec, o, h, l, c, previous):
    if not _number(c):
        return "invalid_close"
    prices = (c,) if o is h is l is None else (o, h, l, c)
    if len(prices) == 4:
        if not all(map(_number, prices)):
            return "partial_candle"
        if not l <= min(o, c) <= max(o, c) <= h:
            return "candle_bounds"
    if spec.get("unit") != "pips" and not (
        spec.get("asset_class") == "Rates" and spec.get("unit") in ("bp", "%")
    ) and key not in SIGNED_ENERGY and min(prices) <= 0:
        return "nonpositive"
    # A 1% allowance around a hundredfold rescaling admits a simultaneous
    # small market move. Zero crossings themselves are not scale changes.
    if previous and c and (previous > 0) == (c > 0):
        ratio = max(abs(c), abs(previous)) / min(abs(c), abs(previous))
        if 99 <= ratio <= 101:
            return "unit_step"
    return ""


@lru_cache(maxsize=4096)
def _year(calendar, year):
    """Share holiday calculations across instruments and full-history scans."""
    start = date(year, 1, 1).toordinal()
    stop = date(year, 12, 31).toordinal() + 1
    days = tuple(d for d in range(start, stop) if is_session(calendar, date.fromordinal(d)))
    longest = max((b - a - 1 for a, b in zip(days, days[1:])), default=0)
    return days, longest


def _boundary(spec, first, last):
    # A first candle can be later than a first native close.
    if not spec.get("prefix"):
        return first
    end = _date(spec.get("prefix_last"))
    return (_date(spec.get("primary_first")) or (end + 1 if end else None)
            or _date(spec.get("splice")) or last + 1)


def _sessions(spec, first, last, edge):
    calendar = spec.get("calendar")
    if not calendar:
        raise ValueError("Missing venue")
    prefix = spec.get("prefix") or ""
    old = ("XFED" if "H.10" in prefix else "XECB" if "ECB" in prefix else calendar)
    sessions, longest = [], 0
    for venue, start, end in ((old, first, min(last, edge-1)), (calendar, max(first, edge), last)):
        if start > end:
            continue
        for y in range(date.fromordinal(start).year, date.fromordinal(end).year + 1):
            days, holiday = _year(venue, y)
            chunk = days[bisect_left(days, start):bisect_right(days, end)]
            longest = max(longest, holiday)
            if sessions and chunk:
                longest = max(longest, chunk[0] - sessions[-1] - 1)
            sessions.extend(chunk)
    return sessions, longest


def _holes(sessions, observed):
    """Missing runs between observed endpoints, measured in venue sessions."""
    first = None
    for i, day in enumerate(sessions):
        if day not in observed:
            if first is None:
                first = i
        elif first is not None:
            yield sessions[first], sessions[i-1], i-first
            first = None
    if first is not None:
        yield sessions[first], sessions[-1], len(sessions)-first


def _coverage(book, key, meta, days, score, ordinals, edge):
    first, last = days[0], days[-1]
    try:
        sessions, longest = _sessions(meta, min(ordinals), max(ordinals), edge)
    except (KeyError, RuntimeError, OverflowError, ValueError):
        # No weekday substitute for an unsupported historical calendar.
        sessions, longest = [], None
        book.skip(key, "calendar", "calendar_unavailable")
        book.skip(key, "gaps", "calendar_unavailable")
    ranks = {d: i for i, d in enumerate(sessions)}
    for stamp, d in zip(days, ordinals, strict=True):
        if longest is not None and stamp in score:
            ok = d in ranks
            book.record(key, "calendar", stamp, None if ok else 1, reason="" if ok else "off_calendar")

    sparse = meta.get("cadence") == "print" or policy(meta)[0] == "print"
    gaps = [] if sparse else list(_holes(sessions, set(ordinals)))
    book.gap_counts[key] = len(gaps)
    if sparse:
        book.skip(key, "gaps", "print_driven")
    elif longest is not None:
        material = [(a, b, n) for a, b, n in gaps if n > longest]
        for a, b, n in material:
            left, right = date.fromordinal(a).isoformat(), date.fromordinal(b).isoformat()
            book.gap(key, left, right, n)
            # The next observed row is when a hole can first be detected.
            i = ranks[b] + 1
            resume = date.fromordinal(sessions[i]).isoformat() if i < len(sessions) else last
            if resume in score:
                book.record(key, "gaps", resume, n, reason="missing_sessions")
        book.record(key, "gaps", last)

    if meta.get("rows") != len(days):
        problem = "row_count"
    elif meta.get("first") != first or meta.get("last") != last:
        problem = "coverage_dates"
    elif isinstance(meta.get("gaps"), int) and longest is not None and meta["gaps"] != len(gaps):
        problem = "gap_count"
    else:
        problem = ""
    book.record(key, "coverage", last, 1 if problem else None, reason=problem)
    return ranks


def _outlier(move, history, tolerance, fixed):
    if abs(move) > fixed:
        return True
    if len(history) < MINIMUM:
        return False
    sample = history[-WINDOW:]
    center = median(sample)
    mad = median(abs(v - center) for v in sample)
    # Avoid declaring every quote tick after an unchanged window a jump.
    return abs(move - center) > max(tolerance, MULTIPLE * 1.4826 * mad) + 1e-12


def _jump(book, key, day, spec, unit, move, tolerance, other, previous):
    if not (_number(other.get(day)) and _number(other.get(previous))):
        reason = "unconfirmed_move"
    else:
        check = _difference(spec, unit, other[day], other[previous])
        # Both endpoints must exist. Allow the level tolerance once per end.
        if abs(check - move) <= 2 * tolerance + 1e-12 and check * move > 0 and abs(check) >= abs(move)/2:
            book.record(key, "jumps", day, unit=unit)
            book.note(key, "jumps", day, "confirmed_move")
            return
        reason = "primary_only_jump" if abs(check) < abs(move)/2 else "move_disagreement"
    book.record(key, "jumps", day, move, unit, reason)


def _prices(book, key, spec, data, days, score, ordinals, ranks, edge):
    unit, tolerance, fixed = _units(spec)
    native = unit == "%" and spec.get("feed") != "cross" and spec.get("bar_type") != "close"
    range_band = 10 if spec.get("asset_class") == "FX" else 30
    comparable = _comparable(spec)
    other = (book.secondary or {}).get(key, {}) if comparable else {}
    rolls = set(data.get("rolls", ()))
    history = []
    checked = moved = ranged = False
    previous = None
    seen = set()
    for i, (stamp, ordinal) in enumerate(zip(days, ordinals, strict=True)):
        o, h, l, c = (data[k][i] for k in "ohlc")
        if stamp in score:
            problem = _violation(key, spec, o, h, l, c, previous)
            if not problem and "spot" in data:
                spot = data["spot"][i]
                if spot is not None and (not _number(spot) or spot <= 0):
                    problem = "invalid_spot"
            if stamp in seen:
                problem = "duplicate_date"
            elif i and stamp < days[i-1]:
                problem = "unordered_date"
            if spec.get("expected") and stamp > spec["expected"]:
                problem = "future_date"
            book.record(key, "integrity", stamp, 1 if problem else None, reason=problem)
            # A contaminated wick can leave both the body and close checks
            # untouched. Use only this candle's extremes, never its FX legs.
            if native and not problem and o and ordinal >= edge and stamp not in rolls:
                span = (h - l) / abs(o) * 100
                if isfinite(span):
                    bad = span > range_band + 1e-12
                    book.record(key, "intraday_range", stamp, span if bad else None, "%",
                                "extreme_range" if bad else "")
                    ranged = True
            if ordinal >= edge and _number(c) and _number(other.get(stamp)):
                # Match engine.compare's primary-close denominator.
                delta = -_difference(spec, unit, other[stamp], c)
                bad = abs(delta) > tolerance + 1e-12
                book.record(key, "secondary", stamp, delta if bad else None, unit,
                            "close_mismatch" if bad else "")
                checked = True
        seen.add(stamp)
        if stamp in rolls:
            if stamp in score:
                book.record(key, "jumps", stamp, unit=unit)
                book.note(key, "jumps", stamp, "roll")
        elif i and ordinals[i-1] < edge <= ordinal:
            history.clear()
        elif (i and _number(c) and previous is not None and ordinal in ranks and
              ranks.get(ordinals[i-1]) == ranks[ordinal] - 1):
            move = _difference(spec, unit, c, previous)
            if stamp in score:
                moved = True
                if _outlier(move, history, tolerance, fixed):
                    _jump(book, key, stamp, spec, unit, move, tolerance,
                          other if ordinals[i-1] >= edge else {}, days[i-1])
                else:
                    book.record(key, "jumps", stamp, unit=unit)
            history.append(move)
        previous = c if _number(c) else None
    if not checked:
        why = "different_cut" if spec.get("second") or spec.get("second_feed") else "no_reference"
        book.skip(key, "secondary", "no_overlap" if comparable else why)
    if not moved:
        book.skip(key, "jumps", "no_daily_moves")
    if not ranged:
        book.skip(key, "intraday_range", "no_overlap")


def run(book):
    """Audit immutable shards, with a full coverage recount even on daily runs."""
    if not hasattr(book, "gap_counts"):
        book.gap_counts = {}
    for key, data in book.data.items():
        meta = book.meta.get(key, {})
        spec = {**book.specs.get(key, {}), **meta}
        days = data.get("d") if isinstance(data, dict) else None
        if not days:
            if meta.get("rows"):
                book.record(key, "coverage", meta.get("last", ""), 1, reason="missing_shard")
            continue
        columns = ("o", "h", "l", "c", "spot") if "spot" in data else "ohlc"
        if (not isinstance(days, list) or any(not isinstance(data.get(k), list) or len(data[k]) != len(days)
                                              for k in columns)):
            book.record(key, "integrity", meta.get("last", ""), 1, reason="column_lengths")
            continue
        ordinals = [_date(day) for day in days]
        if None in ordinals:
            book.record(key, "integrity", meta.get("last", ""), 1, reason="invalid_date")
            continue
        score = set(book.dates(key))
        edge = _boundary(spec, min(ordinals), max(ordinals))
        ranks = _coverage(book, key, spec, days, score, ordinals, edge)
        _prices(book, key, spec, data, days, score, ordinals, ranks, edge)
