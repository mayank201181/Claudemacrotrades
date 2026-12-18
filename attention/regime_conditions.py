"""C15 observation dates and conservative matches to inclusive C14 tags.

Called only after the C11 freshness checks and C13 outcome lookup. Reuse the
same preloaded C14 inputs. A chip on a Hybrid pair says nothing on its own
about either leg. Never infer absence from a missing feed or a partial strip.
"""
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
import json
from pathlib import Path
import re

from cftc_live.schedule import NY
from .calendar_events import SGT, _library, _upcoming
from .calendar_markets import banks_for
from .feeds import last_close
from .forward import direction, number
from .score import big_change, session_age

# C13 uses the first common session after delayed publications. The live
# alert has the source endpoint but no common entry calendar for those pairs.
DELAYED = {"JP10Y", "UK10Y", "AU10Y", "EU2Y", "EU10Y", "EUR10Y_AAA", "JGB10Y",
           "US_JP_2Y", "US_JP_10Y"}
# Only these C13 instruments have a synchronous verified Hybrid clock.
# Keep newly added symbols out until their calendars have been reconciled.
SYNCHRONOUS = frozenset("""
ASX200 AUDCAD AUDCHF AUDCNH AUDJPY AUDNZD AUDSGD AUDUSD BOVESPA BRENT_FUT CADCHF CADJPY CHFJPY
COPPER CSI300 DAX DXY EURAUD EURCAD EURCHF EURCNH EURGBP EURHUF EURJPY EURMXN EURNOK EURNZD EURSEK
EURSGD EURUSD EURZAR EWZ FTSE GBPAUD GBPCAD GBPCHF GBPJPY GBPNZD GBPSGD GBPUSD GBPZAR GLD HSCEI HSI
HSTECH KOSPI N225 NATGAS_FUT NDX NIFTY NOKJPY NOKSEK NZDCAD NZDCHF NZDJPY NZDUSD OVX RTY SEKJPY
SGDCNH SGDJPY SPX STI SX5E TAIEX TLT US10Y US2Y US2Y10Y US2Y30Y US30Y US5Y US5Y30Y USDCAD USDCHF
USDCNH USDHUF USDIDR USDJPY USDMXN USDNOK USDPHP USDSEK USDSGD USDTHB USDTRY USDZAR USO VIX VXN
WTI_FUT XAGUSD XAUUSD
""".split())
CALENDAR = Path(__file__).resolve().parents[1] / "research/c14/calendar.json"
BAD = (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, RecursionError)


def _identity(group):
    if isinstance(group, dict):
        return group["role"], group["direction"]
    return group[4], group[3]  # forward.group(...)


def known_day(row, group, as_of: date) -> date | None:
    """C14 known_date, in the publisher's date convention, before any roll."""
    try:
        tab, x = row["tab"], row["x"]
        obs = date.fromisoformat(row["obs_date"])
        if row.get("stale") is not False or obs.isoformat() != row["obs_date"] or obs > as_of:
            return None
        role, side = _identity(group)
        if type(side) is not int or abs(side) != 1 or direction(row, role) != side:
            return None
        if tab == "hybrid":
            if (role not in ("joint", "leg_a", "leg_b") or x["a"] == x["b"]
                    or not {x["a"], x["b"]} <= SYNCHRONOUS
                    or any(type(x[k]) is not int or abs(x[k]) != 1 for k in ("adir", "bdir"))):
                return None
        elif role == "own" and tab == "technicals" and x["frame"] == "H4":
            stamp = datetime.fromisoformat(x["bar_end_utc"])
            if (x["instrument"] in DELAYED or x["instrument"] == "MOVE"
                    or not stamp.tzinfo or stamp.astimezone(UTC).date() != obs):
                return None
        elif role == "own" and tab == "scanner":
            # C13 singles use the native closing quote. Do not treat a CFTC
            # report date, an ordered pair or an unverified MOVE as a close.
            if (x["study"] not in ("Z20", "STRETCH", "RSI", "BB_STREAK") or x["instrument"] != row["id"]
                    or "__" in row["id"] or row["id"] == "MOVE"):
                return None
        else:
            return None
        return obs
    except BAD:
        return None


def _day(event):
    """C14 calendar dates. Timed announcements before the NY cut can move back a day."""
    day = date.fromisoformat(event["when"])
    if event.get("time_sgt"):
        stamp = datetime.combine(day, time.fromisoformat(event["time_sgt"]), SGT).astimezone(NY)
        if stamp.date() < day and stamp.time() <= time(17):
            return stamp.date()
    return day


@lru_cache(maxsize=16)
def _published(known):
    # The rolling feeds can withdraw a scheduled item, but cannot by
    # themselves establish that it was announced before the observation.
    items = set()
    if known.year <= 2026:
        with CALENDAR.open("rb") as stream:
            for cc, kind, first, day, label, _, retired in json.load(stream)["dates"]:
                if first <= known.isoformat() < day and (not retired or known.isoformat() < retired):
                    items.add((cc, kind, label, date.fromisoformat(day)))
    prior = datetime.combine(known - timedelta(days=1), time(), SGT)
    items.update((e["country"], e["kind"], e["what"], _day(e)) for e in _library(prior))
    return items


def _events(banks, known, inputs):
    out = set()
    now = inputs["now"].astimezone(SGT)
    for item in inputs.get("calendar", ()):
        if item["country"] not in banks or not _upcoming(item, now):
            continue
        if not item.get("time_sgt") and item["when"] == now.date().isoformat():
            continue  # uncertain intraday ordering
        day = _day(item)
        if day <= known or session_age(known, day) > 10:
            continue
        if (item["country"], item["kind"], item["what"], day) in _published(known):
            out.add({"meeting": 1, "data": 2}[item["kind"]])
    return out


def _symbol(name):
    # C13 Hybrid uses CPER for copper. A cross in HG cannot substitute.
    from .catalyst_inputs import market
    return market("CPER" if name == "COPPER" else name)


def _proxy(tab, symbol):
    # Trend reconstructs CSI300 on scaled 510300.SS ETF bars. C13 uses
    # cash. Hybrid IDR and PHP use ECB reference fixes instead of the NY
    # spot close. Scanner oil and gas compare linked contracts to a front
    # future. Block price evidence only for the affected tab and leg.
    return (symbol == "CSI300" or (tab == "hybrid" and symbol in ("USDIDR", "USDPHP"))
            or (tab == "scanner" and symbol in ("WTI", "NATGAS")))


def _leader(row, name, side, day, as_of, inputs):
    """Certify a positive from current same-tab leaders only. Never certify a negative."""
    trend = inputs.get("trend", {})
    own = trend.get(name, {})
    if (own.get("tl1") or own.get("ma_side") != side or own.get("turn") not in (0, side)
            or own.get("recent") not in (0, side)):
        return False
    for peer in inputs.get("peer_rows", ()):
        if (peer["tab"] != row["tab"] or not number(peer["score"]) or not 60 <= peer["score"] <= 100
                or peer["obs_date"] != day.isoformat()):
            continue
        x = peer["x"]
        if row["tab"] == "hybrid":
            legs = [(_symbol(x[k]), x[k + "dir"]) for k in ("a", "b")]
            group = {"role": "leg_a", "direction": legs[0][1]}
        else:
            from .catalyst_inputs import market
            legs = [(market(x["instrument"]), direction(peer))]
            group = {"role": "own", "direction": legs[0][1]}
        if known_day(peer, group, as_of) != day:
            continue
        for symbol, sign in legs:
            other = trend.get(symbol, {})
            rho = own.get("peers", {}).get(symbol)
            if (symbol != name and not _proxy(row["tab"], symbol) and side == sign
                    and number(rho) and .5 <= rho <= 1
                    and not other.get("tl1") and other.get("recent") == -side):
                return True
    return False


def _flags(row, name, side, banks, known, as_of, inputs, *, joint=False):
    """Positive evidence on one leg. Its run-up requires an event on this same leg."""
    now = inputs["now"]
    flags = _events(banks, known, inputs)
    if flags and big_change(row):
        flags.add(6)
    if known == last_close(now) and not _proxy(row["tab"], name):
        from .catalysts import _seasonal
        if _seasonal(inputs.get("seasonality", {}).get(name, {}), side):
            flags.add(3)
        # catalyst_inputs.momentum bounds its last_bar_date below by the
        # due close and above by the edition's UTC date. Require equality.
        if known == now.astimezone(UTC).date():
            current = inputs.get("trend", {}).get(name, {})
            if not current.get("tl1") and current.get("turn") == -side:
                flags.add(4)
            elif not joint and _leader(row, name, side, known, as_of, inputs):
                flags.add(5)
            move = current.get("run5_sd")
            if flags & {1, 2} and number(move) and side * move >= 1.5:
                flags.add(7)
    return flags


def matches(row, group, test, known, as_of, inputs) -> bool:
    """Check the given C13 outcome only. Inputs are C14 load() data plus now and peer_rows."""
    try:
        if known is None or known_day(row, group, as_of) != known:
            return False
        if test == "all":
            return True
        # Exact tests require seven assessed flags, including measured negatives.
        if test != "i3+" and not re.fullmatch(r"i[1-7](?:\+[1-7])?", test):
            return False
        now = inputs["now"]
        if not now.tzinfo or now.astimezone(SGT).date() != as_of:
            return False
        role, side = _identity(group)
        x, tab = row["x"], row["tab"]
        if tab == "hybrid":
            if role == "joint" and test == "i1+4":
                # C14 permits the decision on A and a turn on B (or vice
                # versa). Test each turn against that leg's own signed side.
                legs = ("a", "b")
            elif role in ("leg_a", "leg_b"):
                legs = (role[-1],)
            else:
                return False
            flags = set()
            for leg in legs:
                name = _symbol(x[leg])
                banks = banks_for({"role": "leg_" + leg, "outcome": name})
                flags.update(_flags(row, name, x[leg + "dir"], banks, known, as_of, inputs, joint=role == "joint"))
        elif role == "own" and tab == "scanner" and known == last_close(now):
            from .catalyst_inputs import market
            flags = _flags(row, market(x["instrument"]), side, banks_for(row), known, as_of, inputs)
        else:
            return False
        if test == "i3+":
            return len(flags) >= 3
        wanted = list(map(int, test[1:].split("+")))
        return wanted == sorted(set(wanted)) and flags.issuperset(wanted)
    except BAD:
        return False
