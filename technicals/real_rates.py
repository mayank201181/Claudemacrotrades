"""C17. FRED real yields and breakevens, plus a same-session 5Y swap spread.

Only the private vault receives the observations. Public cards carry signed
changes, comparison dates and, for the spread only, the derived difference.
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time
from functools import lru_cache
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

import pandas as pd

from hybrid import transport, us_inflation as us
from scripts.freshness import DAY, is_session, prior_close
from . import sdr_feed

SPREAD = "USD5YSPREAD"
SYMBOLS = {
    "DFII10": "US 10Y TIPS real yield",
    "T10YIE": "US 10Y breakeven",
    SPREAD: "USD 5Y swap spread · SOFR OIS print median − Treasury par",
}
TAPE = "DTCC + US Treasury"
NY = ZoneInfo("America/New_York")
_LOCK = Lock()


def clock(now):
    local = sdr_feed.cutoff(now).tz_convert(NY)
    day = local.date() + DAY if local.hour >= 17 else local.date()
    return prior_close(day, "XSIF", "daily")


def _download(end):
    def get(url):
        return transport.get_bytes(url, timeout=10)

    def fetch(key):
        try:
            if key in ("DFII10", "T10YIE"):
                return us.fred(get(us.FRED + key), key, end)
            return us.treasury(get, key == "real", date(2003, 1, 1), end)
        except Exception:
            # Independent feeds can back each other up. Never relabel the source.
            return {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        tips, inflation, nominal, real = pool.map(fetch, ("DFII10", "T10YIE", "nominal", "real"))
    return {"split": us.ten_year(tips, inflation, nominal.get(10, {}), real.get(10, {})),
            "par5": nominal.get(5, {})}


@lru_cache(maxsize=4)
def _acquire(directory, stamp):
    # Include the vault in the key. Readers of a previous replay must not
    # hide a subsequent acquisition under that same wall-clock cutoff.
    return _download(clock(stamp))


def _snapshot(directory, stamp, replay):
    """One point-in-time download per run. No I/O to the network during replay."""
    name = stamp.strftime("%Y%m%dT%H%M%S%f.json.gz")
    previous = max((p for p in directory.glob("*.json.gz") if p.name <= name), default=None)
    prior = sdr_feed._read_json(previous) if previous else {}
    if replay:
        return prior
    fresh = _acquire(directory, stamp).copy()
    for key, old in prior.items():
        if old and not fresh[key]:
            fresh[key] = old
    # Keep exact as-of versions, without duplicating identical intraday pulls.
    if any(fresh.values()) and fresh != prior:
        sdr_feed._write_json(directory / name, fresh)
    return fresh


def _swaps(root, now):
    # data.run warms the A54 tape once. Reuse its contiguous report receipt,
    # without starting a second refresh or writing another asset's chart.
    path = sdr_feed.prepare(root, now, mode="replay")
    receipt = sdr_feed._read_json(path)
    first, last = (date.fromisoformat(receipt[k]) for k in ("first_report", "last_report"))
    as_of = sdr_feed.cutoff(receipt["as_of"])
    rows = receipt["series"][sdr_feed.ASSETS["USD5YSOFR"]]
    if as_of > sdr_feed.cutoff(now) or last >= as_of.date() or rows["passes"] is not True:
        raise ValueError("No complete qualifying USD SOFR tape")
    begin, end = sdr_feed.sdr_calendars.full_local_dates("USD", first, last)
    out = {}
    for day, _, _, _, close, count in rows["records"]:
        if begin <= date.fromisoformat(day) <= end and type(count) is int and count >= 3 and close is not None:
            if (day in out or type(close) not in (float, int) or not math.isfinite(close)
                    or abs(close) > 3000 or not sdr_feed.sdr_calendars.is_business_day("USD", date.fromisoformat(day))):
                raise ValueError("Invalid USD SOFR observation")
            out[day] = close
    return out


def get_closes(symbol, root, now, mode):
    from .chart_archive import private_dir

    if mode not in ("replay", "refresh", "backfill"):
        raise ValueError("Invalid US rates acquisition mode")
    stamp = sdr_feed.cutoff(now)
    directory = private_dir(Path(root) / "raw" / "us-real-rates" / "v1")
    with _LOCK:
        data = _snapshot(directory, stamp, mode == "replay")
    end = clock(stamp).isoformat()
    if symbol == SPREAD:
        tape = _swaps(root, now)
        values = {d: tape[d] - v for d, v in data.get("par5", {}).items() if d <= end and d in tape}
        source = TAPE
    else:
        split = data.get("split", {})
        leg = ("DFII10", "T10YIE").index(symbol)
        values = {d: pair[leg] for d, pair in split.items() if d <= end}
        source = split[max(values)][2] if values else ""
    if not values:
        raise ValueError("No matched US rate observations at cutoff")
    series = pd.Series(values, dtype=float).sort_index()
    series.index = pd.to_datetime(series.index)
    return series, source


def comparison_dates(day):
    """Use scheduled US bond sessions, even when one input missed a day."""
    base = day
    for i in range(1, 22):
        base = prior_close(base, "XSIF", "daily")
        if i in (5, 21):
            yield i, base.isoformat()


def expiry(day):
    cutoff = day + DAY
    while not is_session("XSIF", cutoff):
        cutoff += DAY
    return datetime.combine(cutoff, time(17), NY).astimezone(UTC).isoformat()


def next_tape(day):
    # A full New York transaction day ends inside the *next* UTC report.
    # That report can first be complete at midnight UTC on D + 2.
    session = day + DAY
    while not sdr_feed.sdr_calendars.is_business_day("USD", session):
        session += DAY
    return datetime.combine(session + 2 * DAY, time.min, UTC).isoformat()


def moves(symbol, source, daily):
    day = daily.index[-1].date()
    level = float(daily.close.iloc[-1])
    move = dict(as_of=day.isoformat(), source=source, expires_utc=expiry(day))
    for n, base in comparison_dates(day):
        prior = daily.close.get(pd.Timestamp(base))
        change = None if prior is None or not math.isfinite(prior) else round(level - float(prior), 2)
        move[f"base_{n}"] = base
        move[f"change_{n}_bp"] = change
    if symbol == SPREAD:
        move["next_tape_utc"] = next_tape(day)
        if any(move[f"change_{n}_bp"] is not None for n in (5, 21)):
            move["spread_bp"] = round(level, 2)
    return move


def valid_moves(meta, snapshot_utc=None):
    """Strict scalar allowlist. Never allow outright yields or a history array."""
    sym = meta["id"]
    if sym not in SYMBOLS or not meta.get("daily"):
        return "rate_move" not in meta
    move = meta.get("rate_move")
    day = date.fromisoformat(meta["daily"])
    if snapshot_utc:
        stamp = sdr_feed.cutoff(snapshot_utc)
        if day > clock(stamp) or (sym == SPREAD and day + 2 * DAY > stamp.date()):
            return False
    sources = (TAPE,) if sym == SPREAD else ("FRED", "US Treasury")
    if (type(move) is not dict or move.get("source") not in sources
            or move.get("as_of") != meta["daily"] or move.get("expires_utc") != expiry(day)):
        return False

    def valid(v):
        return (type(v) in (float, int) and abs(v) <= 6000
                and round(v, 2 if sym == SPREAD else 0) == v)

    keys = {"as_of", "source", "expires_utc"}
    observed = False
    for n, base in comparison_dates(day):
        keys.update((f"base_{n}", f"change_{n}_bp"))
        value = move.get(f"change_{n}_bp")
        if move.get(f"base_{n}") != base or (value is not None and not valid(value)):
            return False
        observed |= value is not None
    if sym == SPREAD:
        keys.add("next_tape_utc")
        if move.get("next_tape_utc") != next_tape(day):
            return False
    if observed and sym == SPREAD:
        keys.add("spread_bp")
        if not valid(move.get("spread_bp")):
            return False
    return keys == move.keys()
