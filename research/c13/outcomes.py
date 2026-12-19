"""Close-to-close event paths, matched unconditional sessions and descriptive splits."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import math

import numpy as np
import pandas as pd

from attention.forward import BANDS, HORIZONS, PACKED, READS, direction, group

RISK = 60
GAP = 14  # Same maximum calendar gap as the public Analogs daily tape.
EPOCH = date(1970, 1, 1).toordinal()


@lru_cache(maxsize=50000)
def day_num(s):
    return date.fromisoformat(s).toordinal() - EPOCH


@lru_cache(maxsize=50000)
def iso(i):
    return date.fromordinal(int(i) + EPOCH).isoformat()


def change(a, b, unit):
    if unit == "bp":
        # Derived curve spreads can differ by ~1e-13 bp on two flat
        # observations. Retain far more than issuer precision while keeping
        # such ties out of both the up and down counts.
        return np.round(b - a, 10)
    with np.errstate(divide="ignore", invalid="ignore"):
        return (b - a) * 100 / np.abs(a)


@dataclass(slots=True)
class Event:
    identity: tuple
    instrument: str
    item: str
    obs: str
    available: str
    stamp: str
    score: float
    asset: str
    entry: float | None
    legs: tuple | None
    pos: int = -1
    tenor: int | None = None
    public_day: str | None = None

    @property
    def year(self):
        return int(self.available[:4])


def select(ctx, name, attrs, missing):
    """Freeze first alerts, before looking at any forward outcomes.

    One per source instrument and ten sessions across all bands and studies.
    D/W and H4 share a lock. On the same market date, take an intraday
    observation first, then the strongest C11 observation on tied clocks.
    Multiple mapped outcomes on the same signal do not compete for a slot.
    """
    candidates = defaultdict(list)
    for tab, item, signal, score, obs, x, target, when, entry, sign, role, legs in ctx.load(name):
        row = dict(tab=tab, id=item, signal=signal, score=score, x=x)
        if target not in ctx.prices and not legs:
            # Keep the full row-type catalogue even if one mapped country
            # has no daily series. Do not convert missing returns to zeros.
            missing.add(target)
            expected = "bp" if role == "yield" or item == "US_DE_10Y" else "%"
            attrs.add(group(row, role, expected, sign)[:-1])
            continue
        unit = "% strike" if legs else ctx.units[target]
        if sign is not None and sign != direction(row, role):
            raise ValueError(f"Historical and live direction differ for {tab} {item} {signal}")
        label = group(row, role, unit, sign)
        if label[-1] is None:
            raise ValueError("Out-of-range historical score")
        attrs.add(label[:-1])
        instrument = x["instrument"]
        leg_spec = tuple(tuple(leg) for leg in legs) if legs else None
        cot = tab == "cftc" or (tab == "scanner" and x.get("study") == "CFTC")
        c = Event(label, instrument, item, obs, when, x.get("bar_end_utc", ""), score,
                  target, entry, leg_spec, tenor=x.get("tenor"),
                  public_day=x.get("public_day") if cot else when)
        candidates[tab, instrument, role].append(c)
    calendars = {s: v.index.to_numpy(dtype="datetime64[D]").astype(np.int64) for s, v in ctx.prices.items()}
    for owner in sorted(candidates):
        alerts = candidates.pop(owner)
        last = None
        joint_dates = None
        for c in sorted(alerts, key=lambda x: (x.available, x.stamp or "~", -x.score, x.item, x.identity)):
            if c.legs:
                if any(leg[2] <= 0 for leg in c.legs):
                    missing.add("Hybrid joint with zero strike")
                    continue
                if joint_dates is None:
                    a, b = c.legs
                    joint_dates = np.intersect1d(calendars[a[0]], calendars[b[0]], assume_unique=True)
                dates = joint_dates
            else:
                dates = calendars[c.asset]
            day = day_num(c.available)
            pos = int(dates.searchsorted(day))
            if pos >= len(dates) or dates[pos] - day > (0 if c.entry is not None else 7):
                continue
            if last is not None and pos - dates.searchsorted(last) < 10:
                continue
            last = dates[pos]
            c.pos = pos
            c.available = iso(last)
            yield c


class Tape:
    """An observed session calendar and a point-in-time daily volatility scale."""
    def __init__(self, days, values, units, factors=None):
        self.days = days
        self.values = values
        self.units = units
        self.factors = factors
        self.segment = np.r_[0, np.cumsum(np.diff(days) > GAP)]
        moves = self.moves(slice(None, -1), slice(1, None))
        moves[~np.isfinite(moves)] = np.nan
        self.sd = np.full(len(days), np.nan)
        if len(moves) >= RISK:
            windows = np.lib.stride_tricks.sliding_window_view(moves, RISK)
            self.sd[RISK:] = np.std(windows, axis=1, ddof=1)
            self.sd[RISK:][self.segment[RISK:] != self.segment[:-RISK]] = np.nan
            self.sd[self.sd <= 1e-12] = np.nan

    def moves(self, start, end, entry=None):
        if self.factors is None:
            return change(self.values[start] if entry is None else entry, self.values[end], self.units)
        # Both legs at or beyond strike iff the weaker leg has reached 100.
        # Express unlike units in % of each leg's own event-time strike.
        weak = np.minimum(*(change(v[start], v[end], unit) * factor
                            for v, unit, factor in zip(self.values, self.units, self.factors)))
        return np.where(np.abs(weak - 100) < 1e-9, 100., weak)

    def path(self, pos, entry=None):
        # A 4H reading cannot see the closing price of the rest of its session.
        # Its session's settlement could also precede the bar. Count only
        # subsequent daily closes, relative to the actual 4H entry, for MFE/MAE.
        risk_day = pos - int(entry is not None)
        if risk_day < RISK or not math.isfinite(self.sd[risk_day]):
            return None
        if self.segment[risk_day] != self.segment[pos]:
            return None
        end = min(pos + HORIZONS[-1] + 1, len(self.days))
        path = self.moves(pos, slice(pos, end), entry)
        path[0] = 0.
        path[self.segment[pos:end] != self.segment[pos]] = np.nan
        return self.sd[risk_day], path

    def baseline(self, year, h):
        start, stop = self.days.searchsorted([day_num(f"{year}-01-01"), day_num(f"{year+1}-01-01")])
        pos = np.arange(start, min(stop, len(self.days) - h))
        pos = pos[(self.segment[pos] == self.segment[pos+h]) & np.isfinite(self.sd[pos])]
        moves = self.moves(pos, pos+h)
        return np.stack((moves, moves / (self.sd[pos] * math.sqrt(h))), axis=1)[np.isfinite(moves)]


class Outcomes:
    """Bound memory while aligning thousands of pairs to their common sessions."""
    def __init__(self, ctx):
        self.ctx = ctx
        self.days = {k: v.index.to_numpy(dtype="datetime64[D]").astype(np.int64) for k, v in ctx.prices.items()}
        # A few hundred daily tapes recur in many median/band comparisons.
        # Year and strike-specific pairs, by contrast, number in the thousands.
        self.single = lru_cache(maxsize=None)(self._single)
        self._control = lru_cache(maxsize=30000)(lambda s, y, h: self.single(s).baseline(y, h))
        self.pair = lru_cache(maxsize=8)(self._pair)
        self.joint = lru_cache(maxsize=16)(self._joint)

    def _single(self, symbol):
        return Tape(self.days[symbol], self.ctx.prices[symbol].to_numpy(), self.ctx.units[symbol])

    def _pair(self, a, b):
        dates, i, j = np.intersect1d(self.days[a], self.days[b], assume_unique=True, return_indices=True)
        return dates, (self.ctx.prices[a].to_numpy()[i], self.ctx.prices[b].to_numpy()[j])

    def _joint(self, legs, year):
        (a, adir, strike_a), (b, bdir, strike_b) = legs
        dates, prices = self.pair(a, b)
        lo, hi = dates.searchsorted([day_num(f"{year}-01-01"), day_num(f"{year+1}-01-01")])
        cut = max(0, lo - RISK)
        span = slice(cut, hi + max(HORIZONS))
        return Tape(dates[span], tuple(p[span] for p in prices), (self.ctx.units[a], self.ctx.units[b]),
                    (100 * adir / strike_a, 100 * bdir / strike_b)), cut

    def measure(self, event):
        tape, cut = self.joint(event.legs, event.year) if event.legs else (self.single(event.asset), 0)
        pos = event.pos - cut
        if iso(tape.days[pos]) != event.available:
            raise ValueError("Calendar mismatch")
        path = tape.path(pos, event.entry)
        if path is None:
            return None
        sd, changes = path
        side = event.identity[3] or 1
        values = {}
        for h in HORIZONS:
            if len(changes) <= h or not np.isfinite(changes[:h+1]).all():
                break
            moves = changes[:h+1] * side
            favourable, adverse = max(0., moves.max()), min(0., moves.min())
            scale = sd * math.sqrt(h)
            values[h] = (changes[h], changes[h] / scale, favourable, favourable / scale, adverse, adverse / scale)
        return (sd, values) if values else None

    def baseline(self, asset, year, h):
        if isinstance(asset, tuple):
            return self.joint(asset, year)[0].baseline(year, h)
        return self._control(asset, year, h)


def read(n, med, side, lower, upper):
    if n < 20:
        return "thin"
    if not side or not med or lower <= med <= upper:
        return "nothing"
    return "continuation" if med * side > 0 else "reversal"


def _summary(sample):
    n = len(sample)
    out = {"n": n, "up": int((sample > 0).sum()), "down": int((sample < 0).sum())}
    out["share_up"] = 100 * out["up"] / n if n else None
    return out


def _median(values):
    return float(np.median(values)) if len(values) else None


def statistics(entries, controls, side, joint=False):
    """Chronological equal-count halves, keeping a tied entry date together."""
    if not entries:
        return dict(n=0, entry_dates=0, up=0, down=0, read="thin", thin=True, first_n=0, second_n=0)
    entries.sort(key=lambda r: r[0])
    dates, raw, sigma, mfe, mfe_sd, mae, mae_sd = np.asarray(entries, dtype=float).T
    cut = int(np.searchsorted(dates, dates[len(dates)//2]))
    result = _summary(raw)
    result.update(entry_dates=1 + int(np.count_nonzero(np.diff(dates))),
                  start=iso(dates[0]), end=iso(dates[-1]), second_start=iso(dates[cut]),
                  thin=len(entries) < 20, mfe=_median(mfe_sd), mae=_median(mae_sd),
                  mfe_raw=_median(mfe), mae_raw=_median(mae))
    for suffix, sample, base in (("", sigma, controls[:, 1]), ("_raw", raw, controls[:, 0])):
        lo, med, hi = np.percentile(sample, (25, 50, 75))
        blo, bmed, bhi = np.percentile(base, (25, 50, 75))
        result.update({k + suffix: v for k, v in dict(
            mean=sample.mean(), median=med, q25=lo, q75=hi,
            worst=sample.max() if side == -1 else sample.min(), base_median=bmed,
            base_q25=blo, base_q75=bhi).items()})
    result.update({"base_" + k: v for k, v in _summary(controls[:, 0]).items()})
    if joint:
        result.update(hits=int((raw >= 100).sum()), base_hits=int((controls[:, 0] >= 100).sum()))
    for half, idx in (("first", slice(None, cut)), ("second", slice(cut, None))):
        section = _summary(raw[idx])
        section.update(med=_median(sigma[idx]), med_raw=_median(raw[idx]))
        result.update({half + "_" + k: v for k, v in section.items()})
    result["read"] = read(len(entries), result["median"], side, result["base_q25"], result["base_q75"])
    return result


def compact(stats):
    if not stats["n"]:
        return None
    result = []
    for field in PACKED:
        value = stats[field]
        if field == "read":
            value = READS.index(value)
        elif isinstance(value, (float, np.floating)):
            value = round(float(value), 4)
        result.append(value)
    if "hits" in stats:
        result.append(stats["hits"])
    return result
