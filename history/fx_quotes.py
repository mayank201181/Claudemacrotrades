"""Runner-local evidence for Movers. No alteration of History bars or index."""
from datetime import timedelta
import json
import math
import os
from pathlib import Path
import re

NY = "America/New_York"


def capture(ctx, sym, feed, start, end, raw, stop):
    """Keep the primary dollar tape before filling. Never borrow a secondary or another request."""
    if len(sym) != 6 or "USD" not in (sym[:3], sym[3:]):
        return
    try:
        if ctx.specs[sym]["feed"] == feed:
            # The existing 180-day review pull covers the 60-day picker, even
            # on an append when History revises only the last ten sessions.
            recent = raw.loc[stop - timedelta(days=180):stop].copy()
            with ctx.lock:
                ctx.quote_hours[sym, str(start), str(end)] = recent, stop
    except Exception:
        pass  # Optional evidence must never prevent a close.


def quote_times(observed, closes, stop):
    """Map a retained close to (last active NY hour end, desk carried the final hour).

    Use only the original unfilled frame. A flat repeat after a gap is still a
    repeat. A range is evidence of activity even when the hour closes unchanged.
    The first observation in a session bounds what we can infer from flat bars.
    """
    from technicals.feeds import QUIET_HOURS

    hour = timedelta(hours=1)
    idx = observed.index
    raw = observed.loc[(idx == idx.floor("h")) & (idx + hour <= stop)]
    if raw.empty:
        return {}
    raw = raw.sort_index().tz_convert(NY)
    last = {}
    for t, o, h, l, c in raw[["open", "high", "low", "close"]].itertuples(name=None):
        day = (t.date() + timedelta(days=t.hour >= 17)).isoformat()
        if day not in closes:
            continue
        if c is None or not (0 < c < math.inf):
            # A missing final close with partial OHLC is not an empty slot.
            # Yahoo would not fill it. Never impute evidence for a frozen day.
            if t.hour == 16 and any(x is not None and not math.isnan(x) for x in (o, h, l, c)):
                last.pop(day, None)
            continue
        previous = last.get(day)
        moved = (None not in (o, h, l) and 0 < l <= min(o, c) <= max(o, c) <= h < math.inf and h > l)
        active = not previous or c != previous[0] or moved
        last[day] = c, t + hour, t + hour if active else previous[2]

    times = {}
    for day, (price, seen, changed) in last.items():
        cut = seen.replace(hour=17) + timedelta(days=seen.hour > 17)
        gap = (cut - seen) / hour
        if (price == closes[day] and cut <= stop and cut <= raw.index[-1] + hour
                and 0 <= gap <= QUIET_HOURS):
            times[day] = changed.strftime("%H:00"), gap > 0
    return times


def matched(ctx, key, start, end, data):
    """Require the primary request and the exact retained price, including frozen days."""
    hours, stop = ctx.quote_hours[key, start, end]
    closes = dict(zip(data["d"][-90:], data["c"][-90:]))
    times = quote_times(hours, closes, stop)
    if ctx.specs[key]["feed"] == "duka":
        # Dukascopy never fills the terminal hour. A retained older close
        # without its original final bar cannot be checked on this run.
        times = {d: t for d, t in times.items() if not t[1]}
    return times


def _path(index):
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    if run != index["run"] or not re.fullmatch(r"[1-9]\d*-[1-9]\d*", run):
        raise ValueError("Different History run")
    return Path(os.environ["RUNNER_TEMP"]) / f"movers-fx-{run}.json"


def stage(index, quotes):
    """Pass times and carry bits between steps outside the public artifact."""
    try:
        doc = {m["id"]: [m["sha256"], quotes[m["id"]]] for m in index["series"] if m["id"] in quotes}
        _path(index).write_text(json.dumps([index["generated"], doc]), encoding="ascii")
    except Exception:
        pass  # Optional evidence can never cost a History publication.


def old_hours(index):
    """Only matched NY hours two or more hours old may enter a public row."""
    try:
        generated, doc = json.loads(_path(index).read_text(encoding="ascii"))
        if generated != index["generated"]:
            return {}
        result = {}
        for m in index["series"]:
            key = m["id"]
            if key not in doc:
                continue
            digest, times = doc[key]
            if digest and digest == m["sha256"]:
                result[key] = {day: t for day, (t, carried) in times.items()
                               if type(carried) is bool and re.fullmatch(r"(?:[01]\d|2[0-3]):00", t)
                               and (17 - int(t[:2])) % 24 >= 2}
        return result
    except Exception:
        return {}  # Missing, malformed or older build. No timing claims.
