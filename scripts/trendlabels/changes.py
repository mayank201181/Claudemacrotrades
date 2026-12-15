"""One deterministic list of changes for the Trend tab and the desk digest.

All calculations are drawn from dated E1/E3/E5 comparisons and the last two
private TL1 states. No labels, free text or levels are copied from the feeds.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from math import isfinite
import re
from zoneinfo import ZoneInfo

from scripts.freshness import is_session, prior_close, symbol_calendar

PRIORITY = dict(primary_flip=0, short_flip=1, momentum_turn=2, new_high=3, new_low=3,
                confluence=4, extension=5, breadth=6, divergence=7)
CLASS_NAMES = dict(g10_fx="G10 FX", asia_fx="Asia FX", em_fx="EM FX", rates="Rates",
                   equities="Equities", commodities="Commodities")
METRICS = dict(primary_up="Primary up", short_up="Short up", turned_week="Momentum turned WTD")
SIGN = {-1: "down", 1: "up"}
NY = ZoneInfo("America/New_York")


def _day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _clock(value):
    try:
        t = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return t.astimezone(UTC) if t.tzinfo is not None else None


def _fresh(item, now, last=None, *, earlier=False):
    """An earlier Technicals *build* may join only on the identical current session."""
    stamp = _clock(item.get("as_of"))
    day = _day(item.get("last_bar_date"))
    return bool(day and stamp and day <= stamp.date() and stamp <= now and (earlier or stamp == now)
                and type(item.get("sessions_behind")) is int and item["sessions_behind"] == 0
                and (last is None or day == last))


def _number(v):
    return type(v) in (int, float) and isfinite(v)


def _pct(x):
    return _number(x) and 0 <= x <= 100


def _entered(before, after):
    """Only fresh entries into the outer 5% count. Remaining in a tail does not."""
    return _pct(before) and _pct(after) and (before < 95 <= after or before > 5 >= after)


def _fx_day(now):
    ny = now.astimezone(NY)
    return prior_close(ny.date() + timedelta(days=int(ny.hour >= 17)), "FX", "daily")


def _eligible(row, now):
    if row.get("status") != "fresh" or not _fresh(row, now):
        return False
    last = _day(row["last_bar_date"])
    if row.get("expected") and _day(row["expected"]) != last:
        return False
    if row["cls"].endswith("_fx"):
        return last == _fx_day(now)
    return True


def _previous(row, hist):
    """A transition needs consecutive completed sessions on the instrument's clock."""
    last = _day(row["last_bar_date"])
    if len(hist) < 2 or _day(hist[-1].get("date")) != last:
        return None
    if row["cls"] == "ratio":
        from .ratio_rows import SPECS
        spec = SPECS.get(row["asset"])
        if spec is None:
            return None
        market = spec.calendar  # e.g. HSI/SPX needs both Hong Kong and New York
    elif row["cls"].endswith("_fx"):
        market = "FX"
    else:
        try:
            market = symbol_calendar(row.get("technical_id") or row["asset"], "technicals")
        except ValueError:
            return None
    previous = prior_close(last, market, "daily")
    if is_session(market, last) and _day(hist[-2].get("date")) == previous:
        return previous
    return None


def _state_change(row, hist):
    """Match the TL1 against-trend turn, including its persistent +/-2 states."""
    old, new = hist[-2:]
    # Refuse a mismatched private history, even when its final date matches.
    if (("primary" in row and row["primary"] != {-1: "Down", 0: "Flat", 1: "Up"}.get(new.get("primary")))
            or ("short" in row and row["short"] != {-1: "Trend down", 1: "Trend up"}.get(new.get("short")))
            or ("mom_state" in row and row["mom_state"] != new.get("mom"))):
        return
    for field, noun in (("primary", "Primary"), ("short", "Short")):
        a, b = old.get(field), new.get(field)
        if a in SIGN and b in SIGN and a != b:
            yield field + "_flip", None, f"{noun} trend {SIGN[a]} to {SIGN[b]}", 0
    mom, short = new.get("mom"), new.get("short")
    if (short in SIGN and mom == -2 * short and old.get("mom") in (-2, -1, 0, 1, 2)
            and old["mom"] != mom):
        yield "momentum_turn", None, f"Momentum turned {SIGN[-short]} against short trend", 0


def _asset_changes(row, history, now, previous):
    last = _day(row["last_bar_date"])
    if history and _day(history[-1].get("date")) != last:
        return
    # Today's observed 52w extreme does not require a change since yesterday.
    band = row.get("range52") or {}
    for side in ("high", "low"):
        if band.get("new_" + side) is True and band.get("days_" + side) == 0 and _pct(band.get("pct")):
            basis = "closing " if band.get("basis") == "close" else ""
            yield "new_" + side, None, f"New 52w {basis}{side}, close at {band['pct']:g}% of range", 0
    if previous is None:
        return
    yield from _state_change(row, history)
    c = row.get("confluence") or {}
    if (c.get("matched") is True and _fresh(c, now, last, earlier=True)
            and _day(c.get("prior_date")) == previous
            and (not row["cls"].endswith("_fx") or last == _fx_day(_clock(c["as_of"])))):
        n, d = c.get("net"), c.get("change_1")
        if (type(n) is int and type(d) is int and abs(n) <= 5 and abs(n-d) <= 5 and abs(d) >= 2):
            yield "confluence", None, f"Confluence {n-d:+d} to {n:+d} ({d:+d})", abs(d)
    for length in ("20", "100", "200"):
        e = (row.get("extension") or {}).get(length) or {}
        before, after = e.get("prior_pct"), e.get("pct")
        if _entered(before, after) and _number(e.get("atr")):
            line = f"MA{length} extension {e['atr']:+.2f} ATR, p{before:g} to p{after:g}"
            yield "extension", length, line, abs(after-50)
    d = row.get("divergence") or {}
    if (d.get("flag") is True and d.get("matched", True) is True
            and d.get("status") in ("ok", "partial") and _fresh(d, now, last)):
        for h in ("1d", "5d"):
            m = d.get(h) or {}
            z, atr = m.get("z"), m.get("residual_atr")
            if "fit_to" in m and (_day(m["fit_to"]) or date.max) >= last:
                continue
            if any((_day(day) or date.max) > last for day in (m.get("driver_dates") or {}).values()):
                continue
            # E5 tests the unrounded z. A qualifying one can be displayed as 2.0000.
            if m.get("flag") is True and _number(z) and abs(z) >= 2 and _number(atr):
                yield "divergence", h, f"{h} residual vs drivers {atr:+.2f} ATR (z {z:+.2f})", abs(z)


def _breadth_changes(row, previous):
    """No tail entry from a partial class or an unmatched denominator."""
    size = row.get("n_members")
    prev = _day(row.get("prior_date"))
    if (row.get("partial") is not False or type(size) is not int or size < 1 or row.get("n_fresh") != size
            or not prev or prev >= _day(row["last_bar_date"]) or len(previous) < size
            or any(day != prev for day in previous)):
        return
    for key, label in METRICS.items():
        m = row.get(key) or {}
        before, after = m.get("prior_pct5y"), m.get("pct5y")
        share = m.get("share_pct")
        if (m.get("prior_partial") is False and m.get("prior_n") == m.get("n") == size
                and _pct(share) and _entered(before, after)):
            yield "breadth", key, f"{label} {share:g}% of {size}, p{before:g} to p{after:g}", abs(after-50)


def build_changes(doc, states):
    """Return a ranked, price-free event list as of one scan. Input order has no effect."""
    now = _clock(doc.get("as_of"))
    if now is None:
        raise ValueError("Missing zoned changes cutoff")
    rows = [r for r in doc["rows"] if _eligible(r, now)]
    latest = {}
    for row in rows:
        cls, name = row["cls"], row["asset"]
        if not re.fullmatch(r"[A-Z0-9_]{1,40}", name):
            raise ValueError("Invalid change symbol")
        latest[cls] = max(latest.get(cls, date.min), _day(row["last_bar_date"]))

    previous = {cls: [] for cls in latest}
    events = []

    def append(cls, asset, changes):
        day = latest[cls]
        for kind, measure, line, size in changes:
            key = (PRIORITY[kind], -size, -day.toordinal(), asset or cls, kind, measure or "")
            event = dict(asset=asset, cls=cls, kind=kind, measure=measure, as_of=doc["as_of"],
                         last_bar_date=day.isoformat(), sessions_behind=0, line=line)
            events.append((key, event))

    for row in rows:
        cls, name = row["cls"], row["asset"]
        # Do not recycle Friday's change as a Monday event when only one
        # member of the class was closed or only Asia has reported.
        if _day(row["last_bar_date"]) == latest[cls]:
            history = states.get(name, [])
            prior = _previous(row, history)
            previous[cls].append(prior)
            append(cls, name, _asset_changes(row, history, now, prior))
    for cls, row in (doc.get("breadth") or {}).items():
        if cls in CLASS_NAMES and cls in latest and _fresh(row, now, latest[cls]):
            append(cls, None, _breadth_changes(row, previous[cls]))
    events.sort(key=lambda pair: pair[0])
    return [dict(rank=i, **event) for i, (_, event) in enumerate(events, 1)]


def changes_text(changes, budget=2000):
    """Keep a complete prefix of the JSON order, including a shown/total count and one shared clock."""
    if not changes:
        return "Changes 0\n" if budget >= 10 else ""
    stamp = changes[0]["as_of"]
    if any(e["as_of"] != stamp or e["sessions_behind"] != 0 for e in changes):
        raise ValueError("Mixed or stale changes cutoffs")
    total = len(changes)
    lines = []
    width = 0

    def header(n):
        return f"Changes {n}/{total} as of {stamp} | YYMMDD bars\n"

    for e in changes:
        name = e["asset"] or CLASS_NAMES[e["cls"]]
        line = e["last_bar_date"].replace("-", "")[2:] + " " + name + " " + e["line"] + "\n"
        length = len(line.encode())
        if len(header(len(lines)+1).encode()) + width + length > budget:
            break
        lines.append(line)
        width += length
    result = header(len(lines)) + "".join(lines)
    if len(result.encode()) <= budget:
        return result
    for fallback in (f"Changes 0/{total}\n", f"0/{total}\n"):
        if len(fallback.encode()) <= budget:
            return fallback
    return ""
