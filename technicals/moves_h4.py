"""Completed four-hour Movers, built entirely from hourly observations.

python -m technicals.moves_h4 --out DIR
The prior branch is retained when the build is skipped, times out or is refused.
"""
from __future__ import annotations

import argparse
import json
import math
import threading
import time
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from history.catalog import EXTRA
from seasonality import moves, moves_rolls
from seasonality.moves_feeds import PUBLISHED
from seasonality.moves_history import MIN_RANK, percentile
from . import h4
from .data import EXCHANGES
from .h4_calendar import HOUR, NY, _schedule

CALENDAR_LOCK = threading.Lock()
SG = "Asia/Singapore"
HORIZONS = (1, 2, 3, 4, 5, 10)
BONDS = dict(ZT=2, ZF=5, ZN=10, ZB=30)
GRAINS = set("ZW KE ZC ZS ZM ZL ZR ZO".split())
LIVESTOCK = {"LE", "GF", "HE"}
SOFTS = {"SB", "CC", "KC", "CT", "OJ"}
RELATED = {"SPX": "NDX", "NDX": "SPX", "DJI": "SPX", "RTY": "SPX", "SOX": "NDX",
           "HYG": "LQD", "LQD": "HYG", "VIX": "VIX9D", "VIX9D": "VIX",
           "CAC40": "SX5E", "SMI": "SX5E", "IBEX": "SX5E", "AEX": "SX5E", "MIB": "SX5E",
           "KOSPI": "KOSDAQ", "KOSDAQ": "KOSPI", "HSTECH": "HSI", "SSEC": "CSI300", "CSI300": "SSEC",
           "HSI": "HSCEI", "HSCEI": "HSI", "DAX": "SX5E", "SX5E": "DAX"}
GRID = "New York 17:00, 4-hour bars, completed only"


def latest(now):
    wall = now.tz_convert(NY).tz_localize(None)
    end = (wall - HOUR).floor("4h") + HOUR
    while (end + 6 * HOUR).weekday() > 4:
        end -= 4 * HOUR
    return end.tz_localize(NY).tz_convert("UTC")


def session(ends):
    return (ends.tz_convert(NY).tz_localize(None) + 6 * HOUR).normalize()


def grid(starts):
    wall = starts.tz_convert(NY).tz_localize(None)
    return (wall.ceil("4h") + HOUR).tz_localize(NY, ambiguous=False).tz_convert("UTC")


def venue(sid):
    if sid in {"USDCLP", "VIX"}:
        return sid
    if sid in moves.USD_PAIRS or sid in moves.CROSSES or sid == "DXY":
        return "FX"
    if sid == "TTF":
        return "TTF"
    if sid in BONDS or sid in moves.FUTURES or sid in {"CLZ", "BZZ", "ZQZ"}:
        if sid in SOFTS or sid in LIVESTOCK or sid in GRAINS:
            return sid
        return "CMES"
    name = EXTRA[sid][-1] if sid in EXTRA else EXCHANGES.get(sid, "XNYS")
    return {"XJPX": "XTKS", "XNSE": "XBOM", "MYR": "XKLS", "PHP": "XPHS"}.get(name, name)


@lru_cache(maxsize=80)
def schedule(market, year):
    """Expected grid ends, including unprinted slots, excluding scheduled closures."""
    if market == "FX":
        closes = pd.concat([_schedule("FX", year - 1), _schedule("FX", year)])
        closes = closes[~closes.index.duplicated()]
        return pd.DatetimeIndex(np.concatenate([(closes - n * HOUR).values for n in range(0, 24, 4)]),
                                tz="UTC").sort_values()
    if market == "USDCLP":
        # The Chilean tape normally stops overnight. Extra observed bars
        # still count, but the quiet interval is not an expected FX window.
        ends = schedule("FX", year)
        return ends[ends.tz_convert(NY).hour.isin([9, 13, 17, 21])]
    if market == "VIX":
        # Include the extended C1 morning session ahead of US cash hours.
        ends = schedule("XNYS", year)
        extra = ends[ends.tz_convert(NY).hour == 13]
        return ends.union(extra - 4 * HOUR).union(extra - 8 * HOUR)
    # Short-session contracts have their own trading hours within the exchange day.
    if market == "TTF":
        days = xc.get_calendar("XLON", start=f"{year-3}-01-01", end=f"{year}-12-31").schedule.index
        starts = days.repeat(10) + pd.to_timedelta(np.tile(range(7, 17), len(days)), unit="h")
        return grid(starts.tz_localize("Europe/London")).unique().sort_values()
    if market in GRAINS | LIVESTOCK | SOFTS:
        days = xc.get_calendar("XNYS", start=f"{year-3}-01-01", end=f"{year}-12-31").schedule.index
        slots = (13, 17)
        if market in SOFTS:
            slots = {"CT": (1, 5, 9, 13, 17), "OJ": (9, 13, 17), "CC": (9, 13, 17),
                     "SB": (5, 9, 13), "KC": (9, 13, 17)}[market]
        # Grain trading resumes the prior evening. No overnight session on Friday.
        if market in GRAINS:
            slots = (-3, 1, 5, 9, 13, 17)
        return (days.repeat(len(slots)) + pd.to_timedelta(np.tile(slots, len(days)), unit="h")
                ).tz_localize(NY).tz_convert("UTC")
    cal = xc.get_calendar(market, start=f"{year-3}-01-01", end=f"{year}-12-31").schedule
    # Project session-relative hourly starts, respecting half days, lunch and DST.
    start = cal.open
    hours = []
    # Seoul's last half hour does not start another full Yahoo candle.
    bell = cal.close.dt.floor("h") if market == "XKRX" else cal.close
    for i in range(24):
        t = start + i * HOUR
        hours.append(t[(t < bell) & ~(t.ge(cal.break_start) & t.lt(cal.break_end))])
    return grid(pd.DatetimeIndex(pd.concat(hours))).unique().sort_values()


@dataclass
class Tape:
    values: pd.Series
    trade: pd.Timestamp
    volume: pd.Series | None = None
    contract: str = ""
    hour_ends: pd.DatetimeIndex | None = None

    def __post_init__(self):
        self.ends = self.values.dropna().index
        if self.ends.empty:
            raise ValueError("No completed bars")
        # At most six grid ends on each of the twenty requested dates.
        recent = self.ends[-130:]
        self.cuts = dict(zip(recent.tz_convert(SG).strftime("%Y-%m-%d"), recent))
        self.cuts[None] = self.ends[-1]

    def trade_at(self, date):
        if date is None:
            return self.trade
        end = self.cuts[date]
        if self.hour_ends is not None:
            # For older snapshots only the final source hour is known.
            end = self.hour_ends[self.hour_ends.searchsorted(end, side="right") - 1]
        return min(self.trade, end)


def usual_slots(series, share=.9):
    """Keep a blank only where this market nearly always prints.

    Onshore currencies, thin contracts and some volatility indices skip the same
    quiet hours on many days. No trade there is a closure, not a lost bar.
    """
    recent = series[series.index > series.index[-1] - pd.DateOffset(months=3)]
    rate = recent.notna().groupby(recent.index.tz_convert(NY).hour).mean()
    quiet = series.index.tz_convert(NY).hour.isin(rate.index[rate < share])
    return series[series.notna() | ~quiet]


def tape(sid, symbol, now, raw):
    df, trade, _ = raw
    fx = symbol.endswith("=X")
    hours = h4._finished_hours(df, now, fx)
    if hours.empty or hours.index.has_duplicates or not hours.index.is_monotonic_increasing:
        raise ValueError("Missing or unordered hours")
    bars = h4.four_hour(hours, now, fx=fx)
    if bars.empty:
        raise ValueError("No complete bar")
    series = bars.close
    if fx:
        # Currencies quote every hour. Without the bar's last hour its close is an
        # earlier price. A future or an index can end early on a half day.
        series = series.where(series.index.isin(hours.index + HOUR))
    market = venue(sid)
    # exchange_calendars maintains a process-wide factory cache.
    with CALENDAR_LOCK:
        expected = schedule(market, now.year)
    start = series.index[0] - pd.DateOffset(months=3)
    expected = expected[(expected >= start) & (expected <= series.index[-1])]
    series = usual_slots(series.reindex(expected.union(series.index)))
    vol = None
    if "." in symbol and (sid in moves.FUTURES or sid in BONDS or sid in {"CLZ", "BZZ", "ZQZ"}):
        vol = hours.volume.groupby(grid(hours.index)).sum().reindex(series.index, fill_value=0)
        # Five trading sessions through each individual cut, including its partial day.
        days = session(series.index)
        begin = days.searchsorted(days.unique()[np.maximum(0, days.factorize()[0] - 4)])
        sums = np.r_[0, vol.cumsum().values]
        vol = pd.Series(sums[1:] - sums[begin], index=series.index)
    return Tape(series, trade, vol, symbol.split(".")[0] if vol is not None else "", hours.index + HOUR)


def basket(legs, powers):
    # Nulls propagate. A gap on either leg remains a gap in the cross.
    frames = pd.concat([legs[k].values.pow(p) for k, p in powers.items()], axis=1)
    return Tape(usual_slots(frames.prod(axis=1, skipna=False)), min(legs[k].trade for k in powers))


def front_sample(root, series):
    days = session(series.index)
    switches = moves_rolls.switches(root, days.unique().values)
    return series.mask(days.isin(pd.to_datetime(list(switches))))


def windows(series, unit):
    """A missing slot invalidates all overlapping windows, even with both endpoints."""
    prices = series.to_numpy(dtype=float)
    gaps = np.cumsum(~np.isfinite(prices))
    readings = []
    for h in HORIZONS:
        v = np.full(len(series), np.nan)
        a, b = prices[:-h], prices[h:]
        valid = (gaps[:-h] == gaps[h:]) & np.isfinite(a)
        if unit == "%":
            valid &= (a > 0) & (b > 0)
            v[h:][valid] = (b[valid] / a[valid] - 1) * 100
        else:
            v[h:][valid] = (b[valid] - a[valid]) * (-100 if unit == "bp" else 1)
        readings.append(v)
    return readings


def number(v, digits):
    return round(float(v), digits) if np.isfinite(v) else None


class Measures:
    def __init__(self, values, unit):
        self.index = values.index
        self.first = values.first_valid_index()
        self.moves = windows(values, unit)
        self.month = {}
        wall = self.index.tz_convert(NY).tz_localize(None)
        for n in (1, 3):
            self.month[n] = wall.searchsorted(wall - pd.DateOffset(months=n), side="right")

    def reading(self, end, other=None, front=None):
        j = self.index.get_loc(end)
        first = self.first
        row = dict(move=[], avg=[], sigma=[], p=[], long=[], check=[])
        prior = self.index.searchsorted([end - pd.DateOffset(years=y) for y in (1, 2)] + [self.index[0]])
        for i, h in enumerate(HORIZONS):
            v = self.moves[i][j]
            avg = z = np.nan
            if np.isfinite(v):
                k = j - h
                start = self.month[1 if h <= 2 else 3][k]
                sample = np.abs(self.moves[i][start:k+1])
                one = np.abs(self.moves[0][start:k+1])
                # A short initial tape must not pass by reducing the denominator.
                if (self.index[k] - self.index[0] >= pd.Timedelta(days=20 if h <= 2 else 62)
                        and np.isfinite(sample).sum() * 7 >= 5 * len(sample)
                        and (one > 1e-9).sum() * 2 > np.isfinite(one).sum()):
                    avg = np.nanmean(sample)
                    if avg > 0:
                        z = v / (moves.TO_SD * avg)
            row["move"].append(number(v, 3))
            row["avg"].append(number(avg, 6) if avg > 0 else None)
            row["sigma"].append(number(z, 2))
            conflict = False
            if abs(z) >= 5 and other is not None:
                # Compare the same two grid ends, never an adjacent stale observation.
                at = other.index.get_indexer([self.index[j-h], end])
                if at[0] >= 0 and at[1] - at[0] == h:
                    peer = other.moves[i][at[1]]
                    conflict = np.isfinite(peer) and (v * peer <= 0 or abs(peer) < .2 * abs(v))
            row["check"].append(bool(conflict))
            ranks, means = [], []
            for y, left in zip((1, 2, None), prior):
                past = self.moves[i][left:j]
                if front is not None and np.isfinite(past).sum() < MIN_RANK:
                    lo = front.index.searchsorted(end - pd.DateOffset(years=y)) if y else 0
                    alt = front.moves[i][lo:front.index.searchsorted(end)]
                    if np.isfinite(alt).sum() > np.isfinite(past).sum():
                        past = alt
                        first = min(first, front.first)
                past = np.abs(past[np.isfinite(past)])
                p = percentile(past, v)
                ranks.append(math.floor(p) if p is not None else None)
                means.append(number(past.mean(), 6) if len(past) else None)
            row["p"].append(ranks)
            row["long"].append(means)
        return dict(row, first=str(first.tz_convert(SG).date()))


def symbol_for(sid):
    if sid in moves.FUNDS:
        return sid
    if sid in EXTRA:
        return EXTRA[sid][1]
    if sid in moves.INDICES or sid in moves.USD_PAIRS:
        return h4.ticker(sid)
    if sid in moves.VOLS or sid in moves.MORE_VOLS or sid == "V2TX":
        return "^" + sid
    return None


def deliveries(sid, day, contract):
    if sid in BONDS:
        return [f"{sid}{m}{y%100:02}.CBT" for y in (day.year, day.year+1)
                for m in "HMUZ" if y > day.year or moves.MONTHS.index(m)+1 >= day.month][:4]
    if sid in moves.FUTURES:
        return moves.listed(sid, day)
    if sid in {"CLZ", "BZZ", "ZQZ"}:
        code = contract.split(",")[0]
        if code.startswith(sid) and len(code) == 5 and code[3:].isdigit():
            return [code + (".CBT" if sid == "ZQZ" else ".NYM")]
    return []


def inventory(daily):
    rows = [dict(id=r["id"], group=r["group"], name=r["name"], unit=r["unit"],
                 contract=r.get("contract", "")) for r in daily["rows"]]
    rows.extend(dict(id=sid, group="Bonds", name=f"US {term}Y Treasury futures ({sid})",
                     unit="%", contract="") for sid, term in BONDS.items())
    return rows


def fetch(rows, now, deadline):
    """No further requests once a provider refuses, including queued work."""
    stopped = threading.Event()
    jobs = {}
    for row in rows:
        sid = row["id"]
        symbols = deliveries(sid, now.date(), row["contract"])
        if sym := symbol_for(sid):
            symbols.append(sym)
        if sid in moves_rolls.RULES:
            symbols.append(sid + "=F")
        jobs.update({sym: sid for sym in symbols})

    def load(sym):
        if stopped.is_set() or time.monotonic() >= deadline:
            stopped.set()
            return
        try:
            # Some listed deliveries reject 730d with HTTP 422. Do not
            # retry a refusal. An empty tape cannot establish a closure.
            for span in ("730d", "1y", "6mo"):
                if stopped.is_set():
                    return
                try:
                    raw = h4.hourly(sym, volume=True, span=span)
                    return tape(jobs[sym], sym, now, raw)
                except HTTPError as error:
                    if error.code != 422:
                        raise
                except (IndexError, ValueError):
                    continue
        except Exception as e:
            if h4._refused(e):
                stopped.set()
            return None

    books, fronts = {}, {}
    with ThreadPoolExecutor(6) as pool:
        for sym, line in zip(jobs, pool.map(load, jobs)):
            if line is not None:
                sid = jobs[sym]
                if sym.endswith("=F"):
                    fronts[sid] = front_sample(sid, line.values)
                else:
                    books.setdefault(sid, []).append(line)
    if stopped.is_set():
        raise RuntimeError("Source refused or deadline passed")
    legs = {sid: book[0] for sid, book in books.items() if sid in moves.USD_PAIRS}
    for row in rows:
        sid = row["id"]
        powers = moves.DXY if sid == "DXY" else moves.dollar_legs(sid) if sid in moves.CROSSES else None
        if powers and powers.keys() <= legs.keys():
            try:
                books[sid] = [basket(legs, powers)]
            except ValueError:
                pass
    return books, fronts


def fx_reference(sid, books, now):
    """Check a large FX print against an independently quoted pair or index.

    Direct crosses never supply the published readings. To check a dollar
    pair, solve for it using a direct cross and the other dollar leg.
    """
    def direct(pair):
        sym = "DX-Y.NYB" if pair == "DXY" else pair + "=X"
        return tape(pair, sym, now, h4.hourly(sym, volume=True))

    if sid in moves.CROSSES or sid == "DXY":
        return direct(sid)
    other = "GBPUSD" if sid == "EURUSD" else "EURUSD"
    other_leg = books[other][0]
    currency = sid.replace("USD", "")
    pair = other[:3] + currency
    exponent = 1 if sid.startswith("USD") else -1
    return basket({pair: direct(pair), other: other_leg}, {pair: exponent, other: -exponent})


def verify_fx(docs, books, now):
    # Fetch peer tapes only for rows that need checking. A refusal here
    # also leaves the complete previous edition in place.
    peers = {}
    for doc in docs.values():
        for row in doc["rows"]:
            sid = row["id"]
            if row["group"] not in ("FX", "FX crosses") or not any(abs(x or 0) >= 5 for x in row["sigma"]):
                continue
            if sid not in peers:
                try:
                    peer = fx_reference(sid, books, now)
                    peers[sid] = Measures(peer.values, "%")
                except Exception as exc:
                    if h4._refused(exc):
                        raise
                    peers[sid] = None
            if peers[sid] is not None:
                results = Measures(books[sid][0].values, "%").reading(pd.Timestamp(row["end"]), peers[sid])
                row["check"] = results["check"]


def winners(lines, date):
    current = [t for t in lines if date in t.cuts]
    if not current:
        return []
    end = max(t.cuts[date] for t in current)
    return sorted((t for t in current if t.cuts[date] == end),
                  key=lambda t: t.volume.at[end] if t.volume is not None else 0, reverse=True)


def build(rows, now, books, fronts):
    bar = latest(now)
    dates = sorted({d for lines in books.values() for t in lines for d in t.cuts if d}, reverse=True)[:20]
    built = now.isoformat()
    last = {d: max(t.cuts[d] for lines in books.values() for t in lines if d in t.cuts) for d in dates}
    last[None] = bar
    docs = {d: dict(version=1, built_at=built, bar_end=e.isoformat(), grid=GRID, horizons=HORIZONS,
                    rows=[], excluded=[]) for d, e in last.items()}
    docs[None]["dates"] = dates
    for d in dates:
        docs[d]["date"] = d
    cache = {}

    def measures(t, unit):
        if id(t) not in cache:
            cache[id(t)] = Measures(t.values, unit)
        return cache[id(t)]

    for r in rows:
        sid, unit = r["id"], r["unit"]
        base = dict(name=r["name"], group=r["group"])
        front = Measures(fronts[sid], unit) if sid in fronts else None
        related = books.get(RELATED.get(sid), [])
        if not related and sid in moves.FUNDS:
            related = books.get("HYG" if r["group"] == "Credit" else "SPX", [])
        if not related and r["group"] == "Vol" and sid not in ("V2TX", "INDIAVIX"):
            related = books.get("VIX", [])
        for d, doc in docs.items():
            choices = winners(books.get(sid, []), d)
            if not choices:
                why = "No completed bar on this date" if sid in books else (
                    "Hourly feed unavailable or incomplete" if symbol_for(sid) or sid in moves.FUTURES
                    or sid in BONDS or sid in moves.CROSSES or sid in {"DXY", "BZZ", "CLZ", "ZQZ"}
                    else "No hourly source for this market")
                doc["excluded"].append(dict(base, why=why))
                continue
            t = choices[0]
            end = t.cuts[d]
            peer = (choices[1:] or related or [None])[0]
            result = measures(t, unit).reading(end, measures(peer, unit) if peer else None, front)
            behind = max(0, round((last[d] - end) / (4 * HOUR)))
            trade = t.trade_at(d)
            row = dict(base, id=sid, unit=unit, end=end.isoformat(), last_trade=trade.isoformat(),
                       behind=behind, **result)
            if t.contract:
                row["contract"] = t.contract
            doc["rows"].append(row)
    return docs


def encode(doc):
    moves.check_price_free(doc)
    body = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    if not doc["rows"] or len(body) >= 400_000:
        raise ValueError("Invalid edition size")
    return body


def publish(folder, docs):
    encoded = {d: encode(doc) for d, doc in docs.items()}
    dates = folder / "moves_h4_dates"
    dates.mkdir(parents=True, exist_ok=True)
    for day in docs[None]["dates"]:
        (dates / f"{day}.json").write_bytes(encoded[day])
    for old in dates.glob("????-??-??.json"):
        if old.stem not in docs:
            old.unlink()
    (folder / "moves_h4.json").write_bytes(encoded[None])


def due(folder, now):
    try:
        doc = json.loads((folder / "moves_h4.json").read_bytes())
        return not doc["rows"] or pd.Timestamp(doc["bar_end"]) < latest(now)
    except (OSError, ValueError, TypeError, KeyError):
        return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    now = pd.Timestamp.now(tz="UTC")
    previous = args.previous or args.out
    if not due(previous, now):
        return
    start = time.monotonic()
    rows = inventory(h4.get_json(PUBLISHED + "moves.json"))
    books, fronts = fetch(rows, latest(now), start + 200)
    print(f"Movers 4H hourly inputs: {len(books)} markets in {time.monotonic()-start:.1f}s")
    try:
        old = json.loads((previous / "moves_h4.json").read_bytes())
    except (OSError, ValueError):
        old = {}
    if old.get("rows"):
        active = {r["id"] for r in rows}
        lost = [r["id"] for r in old.get("rows") or [] if r["id"] in active and r["id"] not in books]
        if len(lost) > max(3, len(old["rows"]) // 20):
            raise RuntimeError("Incomplete hourly coverage")
    docs = build(rows, now, books, fronts)
    verify_fx(docs, books, latest(now))
    count = len(docs[None]["rows"])
    if (count < 50 or time.monotonic() - start > 232 or
            max(r["end"] for r in docs[None]["rows"]) < docs[None]["bar_end"]):
        raise RuntimeError("Incomplete edition")
    publish(args.out, docs)
    from seasonality import moves_closes
    moves_closes.send("h4", docs, books)
    print(f"Movers 4H: {count} rows, {len(docs)-1} dates in {time.monotonic()-start:.1f}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Keeping previous Movers 4H ({type(exc).__name__})")
        raise SystemExit(1)
