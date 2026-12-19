"""Observed Trend changes for the desk. No threshold distances or price fields."""
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from attention.squeeze import MODELS, QUOTES
from scripts.freshness import prior_close
from technicals.data import exchange_calendar

from . import attention_strip as strip, changes, ta_metrics, trendlabels as tl
from .flip_distances import flip_distances


def _clock(asset, day, built):
    """Date the completed observation and retire it on the next due close."""
    if asset in {"SPX", "NDX", "RTY", "VIX"}:
        # US half days close before the regular COT release.
        cal = exchange_calendar("XNYS", day.year + 1)
        end = cal.session_close(day)
        return end, cal.session_close(cal.next_session(day))
    if asset in {"XAUUSD", "XAGUSD"}:
        from technicals.attention import _expiry
        end = datetime.combine(day, time(17), tl.NY)
        return end, datetime.fromisoformat(_expiry(asset, "D", built))
    if strip._expected(asset, built) != day:
        return None, None
    spec = strip.NATIVE[asset]
    end = datetime.combine(day, time.fromisoformat(spec["close"]), ZoneInfo(spec["tz"]))
    return end, datetime.fromisoformat(strip._expiry(asset, built))


def tl1_window(hist, cls):
    """Look back through the last forced short and momentum states.

    Hysteresis can preserve an old sign through a missing observation.
    A spread outside the TL1 band fixes the short sign. A five-bar
    breakout or a close outside its band fixes momentum before the turn.
    """
    band = tl.BAND[cls]
    short = next((i for i, h in enumerate(reversed(hist))
                  if abs(h["ma5"] - h["ma35"]) > band * h["atr"]), None)
    mom = next((i for i, h in enumerate(reversed(hist[:-1]), 1)
                if h["level"] < h["lo5"] or h["level"] > h["hi5"]
                or abs(h["level"] - h["ma5"]) > band * h["atr"]), None)
    if short is None or mom is None:
        return len(hist) + 34  # Only an uninterrupted history can establish the initial state.
    return max(36, 35 + short, 21 + mom)  # MA35 and the prior close for ATR20


def _tail(asset, frame):
    """Count consecutive native sessions back to the first missing close."""
    market = ta_metrics.calendar_for(asset)
    day = frame.index[-1].date()
    for n, stamp in enumerate(reversed(frame.index)):
        if stamp.date() != day:
            return n
        day = prior_close(day, market, "daily")
    return len(frame)


def _one(row, panel, built):
    asset = row["asset"]
    if (asset not in QUOTES or row["as_of"] != panel.as_of or row["status"] != "fresh"
            or row["sessions_behind"] != 0 or row.get("bar_note") or row.get("history_warning")):
        return None
    frame, hist = panel.frames[asset], panel.states[asset]
    day = date.fromisoformat(row["last_bar_date"])
    previous = changes._previous(row, hist)
    if (not previous or frame.index[-1].date() != day or frame.index[-2].date() != previous
            or not frame.index.is_monotonic_increasing or frame.index.has_duplicates):
        return None
    end, expires = _clock(asset, day, built)
    if end is None or not end <= built < expires:
        return None
    depth = _tail(asset, frame)
    if depth < 36:
        return None
    # The TL1 turn is an entry into ±2 *against* the short trend. A sticky
    # state, an unbuffered MA5 cross and a short-trend change are distinct.
    turned = any(kind == "momentum_turn" for kind, *_ in changes._state_change(row, hist))
    cls = ta_metrics.spec(asset, row["cls"])["cls"]
    trigger = row["mom_state"] // 2 if turned and depth >= tl1_window(hist, cls) else 0
    flips = []
    if (row.get("flips") or {}).get("proxy") == "price_only":
        # Compare the same C05 price-only models on the last two actual
        # closes. Disregard hypothetical holds, tomorrow's thresholds and
        # roll-through projections, as well as entries out of neutral.
        # A Donchian sign is carried until the next break. Require a
        # verified prior break after the last gap, even if the latest
        # 20 or 55 observations are complete.
        prior = flip_distances(frame.iloc[-depth:-1], yield_rate=row["cls"] == "rates")
        before = {m["model"]: m["sign"] for m in prior["states"]}
        for state in row["flips"]["states"]:
            model, side = state["model"], state["sign"]
            if model not in MODELS or type(side) is not int or abs(side) != 1 or before.get(model) != -side:
                continue
            window = 35 if model == "ma5_35" else int(model.removeprefix("ma").removeprefix("donchian"))
            if depth > window:
                flips.append(dict(model=model, side=side))
    return dict(obs_date=str(day), previous=str(previous), bar_end_utc=end.astimezone(UTC).isoformat(),
                stale_after=expires.astimezone(UTC).isoformat(), momentum=trigger, cta=flips)


def reversals(panel, summary):
    if summary["as_of"] != panel.as_of:
        raise ValueError("Mixed Trend editions")
    built = datetime.fromisoformat(panel.as_of)
    out = {}
    for row in summary["rows"]:
        try:
            if event := _one(row, panel, built):
                out[row["asset"]] = event
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
            continue
    return out
