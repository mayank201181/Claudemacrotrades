"""Flag-level New York FX review. In-memory controls never supply a stored quote.

'b' is the close at 16:00 local, before the 17:00 close. 'a' is the
close at 18:00 local, after the 17:00 open. Both opening observations
belong to the next New York session. Missing or flat controls never
constitute proof of a valid roll.
"""
from datetime import date, timedelta
from math import ceil, isfinite
from statistics import median

from scripts.freshness import is_session

from .fx_review import observed_hours


def _positive(x):
    return type(x) in (float, int) and isfinite(x) and x > 0


def capture(ctx, key, feed, frame, stop, ny, cut=None):
    """Retain the two matched controls, before quiet hours are filled."""
    local = frame.index.tz_convert(ny)
    if cut is None:
        cut = observed_hours(frame, stop, ny)
    slots = {"b": {}, "a": {}, "held": {}, **cut}
    valid = (frame.low.gt(0) & frame.high.lt(float("inf")) &
             frame.low.le(frame.open) & frame.low.le(frame.close) &
             frame.high.ge(frame.open) & frame.high.ge(frame.close))
    mask = ((local.minute == 0) & (local.second == 0)
            & (frame.index + timedelta(hours=1) <= stop))
    for field, hour in (("b", 15), ("a", 17)):
        for stamp, value in frame.loc[mask & valid & (local.hour == hour), "close"].items():
            day = stamp.tz_convert(ny).date() + timedelta(days=int(field == "a"))
            if day.weekday() < 5 and _positive(value):
                slots[field][day.isoformat()] = float(value)
    if feed == "nyhour":
        if getattr(ctx, "specs", {}).get(key, {}).get("feed") == "duka":
            from technicals.data import ny_daily
            # Only independently observed 24-hour sessions with both
            # endpoints. Do not certify the primary with a filled candle.
            panel = ny_daily(frame.loc[valid], key, stop, [])
            slots["range"] = {d.date().isoformat(): (h, l)
                              for d, _, h, l, _ in panel.itertuples()}
        # Explicitly null endpoints only. A missing row or a malformed
        # candle must not be declared a known carry.
        empty = frame[["open", "high", "low", "close"]].isna().all(axis=1)
        for stamp in frame.index[mask & empty & (local.hour == 16)]:
            slots["held"][stamp.tz_convert(ny).date().isoformat()] = True
    with ctx.lock:
        series = ctx.fx_evidence.setdefault(key, {}).setdefault(feed, {})
        for field, values in slots.items():
            series.setdefault(field, {}).update(values)


def _sources(book, key):
    return getattr(book, "fx_evidence", {}).get(key, {})


def _leg_keys(book, key):
    keys = book.specs
    return tuple(next((sym for sym in (ccy+"USD", "USD"+ccy)
                       if keys.get(sym, {}).get("feed") in {"duka", "nyhour"}), None)
                 for ccy in (key[:3], key[3:]))


def _gap(a, b):
    return 10000 * (a / b - 1)


def _triangle(keys, quotes):
    direct, base, quote = quotes
    base = 1/base if keys[1].startswith("USD") else base
    quote = 1/quote if keys[2].startswith("USD") else quote
    return _gap(direct, base/quote)


def _quotes(frames, field, day):
    values = [f.get(field, {}).get(day) for f in frames]
    if all(map(_positive, values)):
        return values


def _prior_roll(frames, field, day, gap, limit, excluded, calendar, measure):
    """Bound explanatory evidence, never widen the actual pass/fail band.

    At most 100 earlier sessions, with active same-hour quotes and an
    in-band neighbouring hour. Require 60 clean controls, at least six
    prior same-direction breaches, and a current gap no larger than the
    prior 95th percentile or twice the original band. Exclude persistent
    dislocations and gross steps from the reference distribution.
    """
    adjacent = "b" if field == "c" else "a"
    sample = []
    for stamp in sorted((d for d in frames[0].get(field, {}) if d < day), reverse=True)[:100]:
        if stamp in excluded or not is_session(calendar, date.fromisoformat(stamp)):
            continue
        before, cut = _quotes(frames, adjacent, stamp), _quotes(frames, field, stamp)
        if (not before or not cut or abs(measure(before)) > limit
                or any(a == b for a, b in zip(before, cut))):
            continue
        delta = measure(cut)
        if abs(delta) <= 2 * limit:
            sample.append(delta if gap > 0 else -delta)
    return (len(sample) >= 60 and median([abs(v) for v in sample]) < limit
            and sum(v > limit for v in sample) >= 6
            and abs(gap) <= sorted(sample)[ceil(.95 * len(sample))-1])


def _repeated(frames, i, field, day):
    """A flat adjacent-hour endpoint is a clue, not proof of a stale mark."""
    adjacent = "b" if field == "c" else "a"
    return frames[i].get(adjacent, {}).get(day) == frames[i].get(field, {}).get(day)


def _secondary(book, key, day, frames, excluded, calendar):
    primary = book.col(key).get(day)
    other = book.secondary.get(key, {}).get(day)
    if not _positive(primary) or not _positive(other):
        return None
    anchor = _quotes(frames, "b", day)
    p, y = frames
    if p.get("c", {}).get(day) != primary:
        return "UNRESOLVED", "fx_unproven"
    gap = _gap(other, primary)
    if (anchor and y.get("held", {}).get(day) and other == anchor[1]
            and abs(_gap(anchor[1], anchor[0])) <= 10 and abs(gap) <= 20):
        return "EXPLAINED", "fx_carry"
    if y.get("c", {}).get(day) != other:
        return "UNRESOLVED", "fx_unproven"
    if anchor:
        if _repeated(frames, 0, "c", day) != _repeated(frames, 1, "c", day):
            side = "fx_stale_primary" if primary == anchor[0] else "fx_stale_secondary"
            return "UNRESOLVED", side
        if abs(_gap(anchor[1], anchor[0])) > 10:
            return "UNRESOLVED", "fx_persistent"
    concordant = "USD" in key
    if not concordant:
        legs = _leg_keys(book, key)
        if not all(legs):
            return None
        keys = (key, *legs)
        # Attribute only if both *independent* leg sets agree on one
        # candidate and reject the other. No price replacement is implied.
        support = set()
        snapshots = []
        for feed in ("duka", "nyhour"):
            pair = _quotes([_sources(book, k).get(feed, {}) for k in legs], "c", day)
            if not pair:
                break
            snapshots.append(pair)
            ok = tuple(abs(_triangle(keys, (v, *pair))) <= 10 for v in (primary, other))
            support.add(ok)
        else:
            if any(abs(_gap(a, b)) > 10 for a, b in zip(*snapshots)):
                return "UNRESOLVED", "fx_unproven"
            if support == {(True, False)}:
                return "UNRESOLVED", "fx_secondary"
            if support == {(False, True)}:
                return "UNRESOLVED", "fx_primary"
            # Do not call a roll if either quote also fails against
            # its own publisher's independent dollar legs.
            concordant = all(abs(_triangle(keys, (v, *pair))) <= 10
                             for v, pair in zip((primary, other), snapshots))
    if (anchor and concordant and abs(gap) <= 20 and
            _prior_roll(frames, "c", day, gap, 10, excluded, calendar, lambda v: _gap(v[1], v[0]))):
        return "EXPLAINED", "fx_roll"
    return "UNRESOLVED", "fx_roll_only" if anchor else "fx_unproven"


def _mixed(book, keys, day):
    """Check the same-date leg construction before diagnosing a direct quote.

    At least one leg can come from the same source as the comparator. Never
    present those correlated inputs as independent confirmation.
    """
    frames = [_sources(book, keys[0]).get("nyhour", {}),
              *[_sources(book, k).get(book.specs[k]["feed"], {}) for k in keys[1:]]]
    tape = _quotes(frames, "c", day)
    prior = _quotes(frames, "b", day)
    if (not tape or not prior or tape[0] != book.secondary.get(keys[0], {}).get(day)
            or tape[1:] != [book.col(k).get(day) for k in keys[1:]]):
        return "UNRESOLVED", "fx_mixed"
    primary = book.col(keys[0]).get(day)
    if not _positive(primary) or abs(_triangle(keys, (primary, *tape[1:]))) > 1e-8:
        return "UNRESOLVED", "fx_unproven"
    if any(_repeated(frames, i, "c", day) for i in (1, 2)):
        return "UNRESOLVED", "fx_stale_leg"
    if abs(_triangle(keys, prior)) > 10:
        return "UNRESOLVED", "fx_persistent"
    return "UNRESOLVED", "fx_roll_only"


def _direct(book, keys, day, field, excluded, calendar):
    from .accuracy_fx import _allowance, _rounding_bp
    frames = [_sources(book, k).get("duka", {}) for k in keys]
    refs = [_sources(book, k).get("nyhour", {}) for k in keys]
    tape = _quotes(frames, field, day)
    alt = _quotes(refs, field, day)
    if not tape or tape != [book.col(k, field).get(day) for k in keys]:
        return "UNRESOLVED", "fx_unproven"
    base, category = _allowance(keys[0])
    limit = base + sum(_rounding_bp(k, x) for k, x in zip(keys, tape))
    gap = _triangle(keys, tape)
    adjacent = "b" if field == "c" else "a"
    neighbour = _quotes(frames, adjacent, day)
    if alt and abs(_triangle(keys, alt)) <= limit:
        outside = [abs(_gap(a, b)) for a, b in zip(tape, alt)]
        if sorted(outside)[1] <= 10 and max(outside) > max(limit, 10):
            i = outside.index(max(outside))
            if i and _repeated(frames, i, field, day):
                return "UNRESOLVED", "fx_stale_leg"
            return "UNRESOLVED", ("fx_direct", "fx_base", "fx_quote")[i]
    if neighbour and abs(_triangle(keys, neighbour)) > limit:
        return "UNRESOLVED", "fx_persistent"
    unknown = "fx_roll_only" if neighbour else "fx_unproven"
    control = _quotes(refs, adjacent, day)
    if (not neighbour or not alt or not control or category == "ndf_spread"
            or abs(gap) > 2*limit or abs(_triangle(keys, control)) > limit
            or any(_repeated(frames, i, field, day) for i in range(3))
            or any(abs(_gap(a, b)) > 10 for a, b in zip(tape + neighbour, alt + control))):
        return "UNRESOLVED", unknown
    # Independent triangle closes or reproduces the same-direction
    # dislocation at a comparable size. No held/flat leg as evidence.
    other_gap = _triangle(keys, alt)
    if (any(_repeated(refs, i, field, day) for i in range(3))
            or (abs(other_gap) > limit and abs(other_gap - gap) > limit)):
        return "UNRESOLVED", unknown
    if _prior_roll(frames, field, day, gap, limit, excluded, calendar, lambda v: _triangle(keys, v)):
        return "EXPLAINED", "fx_roll"
    return "UNRESOLVED", unknown


def decide(book, key, code, day, reason):
    """Adjudicate one existing breach. No mutation and no fallback cuts."""
    s = book.specs[key]
    if code not in ("secondary", "fx_triangle_open", "fx_triangle_close") or s.get("asset_class") != "FX":
        return None
    calendar = book.meta.get(key, {}).get("calendar") or s.get("calendar") or "FX"
    if not is_session(calendar, date.fromisoformat(day)):
        return "UNRESOLVED", "fx_unproven"
    keys = (key,) if "USD" in key else (key, *_leg_keys(book, key))
    if any(not k for k in keys):
        return "UNRESOLVED", "fx_unproven"
    excluded = {q["date"] for k in keys for q in book.meta.get(k, {}).get("quarantine", ())}
    # A known bad leg cannot supply proof for another ticker or enter
    # its reference distribution, even if the cross itself is intact.
    for k in keys:
        breaches = getattr(book, "breaches", {}).get(k, {})
        for check in ("integrity", "publisher_sample"):
            excluded.update(breaches.get(check, {}))
    if day in excluded:
        return "UNRESOLVED", "fx_unproven"
    if code == "secondary":
        if s.get("second_feed") != "nyhour":
            return None
        if s.get("feed") == "cross" and len(keys) == 3:
            return _mixed(book, keys, day)
        if s.get("feed") != "duka":
            return "UNRESOLVED", "fx_mixed"
        frames = [_sources(book, key).get(feed, {}) for feed in ("duka", "nyhour")]
        return _secondary(book, key, day, frames, excluded, calendar)
    if len(keys) != 3 or not all(book.specs[k].get("feed") == "duka" for k in keys):
        return "UNRESOLVED", "fx_mixed"
    return _direct(book, keys, day, "o" if code == "fx_triangle_open" else "c", excluded, calendar)
