"""Walk the C11 Technicals study tapes forward, one winner per asset/frame/bar.

The deployed builder scores only the last bar. Compute its causal ranks,
rare flag counts and calendars once for all prefixes. Feed the validated
prior slices to the very same score calculation and winner selector. H4
compares like New York grid hours and enters at the completed 4H close.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from heapq import merge

import exchange_calendars as xc
import numpy as np
import pandas as pd

from attention.score import _score_slots
from scripts import freshness
from technicals import attention as live, data, feeds, h4, h4_calendar, indicators
from .analogs import _published

NY = h4_calendar.NY
HOUR = h4_calendar.HOUR
RELEASES = {"AU10Y", "UK10Y", "JP10Y", *feeds.ECB_CURVE}


def unit(asset):
    """Preserve the units of absent tapes when looking up a pooled row type."""
    return "bp" if feeds.assets()[asset][0] == "Rates" and asset != "TLT" else "%"


def event_signs():
    """Recover direction for pre-C13 NEW/RARE reports from the same catalogue."""
    signs = {}
    for study, spec in live.STUDIES.items():
        for flag in spec["flags"].values():
            event = live._event_label(flag)
            key = study + "." + event
            if key in signs:
                raise ValueError("Ambiguous Technicals event " + key)
            signs[key] = live._direction(dict(signal="NEW", x=dict(study=study, event=event)))
    return signs


def _release(asset, tf, obs):
    """First eligible close for an observation, skipping superseded batch prints."""
    if asset in RELEASES:
        return _published(asset[:2], date.fromisoformat(obs), weekly=tf == "W")
    return obs


def _calendar(asset, tf, dates):
    """Map observed slots to a calendar that preserves gaps for changes only."""
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("Non-increasing Technicals dates")
    if tf == "W":
        full = pd.date_range(dates[0], dates[-1], freq="W-FRI")
    else:
        venue = freshness.symbol_calendar(asset, "technicals")
        days = pd.date_range(dates[0], dates[-1])
        full = days[[freshness.is_session(venue, d) for d in days.date]]
    return full.union(dates).get_indexer(dates)


def _rarest(tape, study, sample, valid, n, window):
    """Same cutoff, tie break and valid prior denominator as attention.scan."""
    out = {}
    i = np.arange(len(sample))
    for key, flags in tape.flags.items():
        fired = flags.to_numpy()[sample]
        hits = np.r_[0, (fired & valid).cumsum()]
        count = hits[i] - hits[np.maximum(0, i - window)]
        for j in np.flatnonzero(fired & valid & (count <= .02 * n)):
            candidate = (int(count[j]), live._event_label(study["flags"][key]))
            if j not in out or candidate < out[j]:
                out[j] = candidate
    return out


def _walk(asset, tf, frame, sample, tapes, readings, observed, verified):
    window, minimum, lags = live.WINDOWS[tf]
    if len(sample) <= minimum:
        return
    dates = frame.index[sample].tz_localize(None).normalize()
    slots = _calendar(asset, tf, dates)
    starts = slots[np.maximum(0, np.arange(len(slots)) - window)]

    def pad(values):
        # Each prefix now has strictly prior float/None slots in the exact
        # order of score()'s date sort, including scheduled missing periods.
        buf = np.full(slots[-1] + 1, np.nan)
        buf[slots] = values
        return [x if np.isfinite(x) else None for x in buf.tolist()]

    raw = {s: v[sample] for s, v in readings.items()}
    pct, counts = live._percentiles(raw, window, minimum)
    active = np.zeros(pct.shape, dtype=bool)
    tails = np.zeros(pct.shape, dtype=int)  # -1 in the low 2%, +1 in the high 2%
    pending = [[] for _ in sample]
    for k, (sid, tape) in enumerate(tapes.items()):
        study = live.STUDIES[sid]
        values = raw[sid]
        valid = np.isfinite(values)
        pc, n = pct[sid].to_numpy(), counts[sid].to_numpy()
        if study["unit"] not in {"Pattern", "Direction", "Count"}:
            active[:, k] = np.isfinite(pc)
            # rank() reports four decimal places. Breadth (below) uses
            # the same unrounded rolling midranks as live._breadth.
            tails[:, k] = (pc.round(4) >= 98).astype(int) - (pc.round(4) <= 2)
        events = _rarest(tape, study, sample, valid, n, window)
        rare = np.zeros(len(sample), dtype=bool)
        rare[list(events)] = True
        fired = np.flatnonzero((rare | (tails[:, k] != 0)) & np.isfinite(pc))
        if len(fired):
            history = pad(values)
            for j in fired:
                hits, event = events.get(j, (None, None))
                pending[j].append((sid, history, event, hits, False))
        if not valid.all():
            # Close-only curves can still cross a moving average. Count
            # *prior state* flags in this case, not prior ATR readings.
            state = tape.state.to_numpy()[sample]
            state_n = pd.Series(state).rolling(window, min_periods=minimum).count().shift().to_numpy()
            state_valid = np.isfinite(state)
            states = _rarest(tape, study, sample, state_valid, state_n, window)
            if states:
                history = pad(state)
                for j, (hits, event) in states.items():
                    if not valid[j]:
                        pending[j].append((sid, history, event, hits, True))

    @lru_cache(maxsize=32)
    def breadth(eligible):
        # As in scan(), require each *currently* eligible study at each
        # historical count. No future membership affects earlier prefixes.
        q = pct.to_numpy()[:, eligible]
        total = ((q <= 2) | (q >= 98)).sum(axis=1)
        return pad(np.where(np.isfinite(q).all(axis=1), total, np.nan))

    symbols = list(tapes)
    base = dict(tab="technicals", item_id=asset, label=asset, stale=False, age=0, min_n=minimum, lags=lags)
    for j, probes in enumerate(pending):
        i = sample[j]
        if not probes or not verified[i]:
            continue
        obs = observed[i]
        x = dict(instrument=live.ALIASES.get(asset, asset), frame=tf)
        if tf == "H4":
            x.update(bar_end_utc=frame.index[i].isoformat())
        start, end = starts[j], slots[j]

        def scored(sid, history, event=None, hits=None, state_only=False):
            if history[end] is None:
                return None
            return _score_slots(history[end], history[start:end], obs=obs, cutoff=obs,
                                x=dict(x, study=sid, event=event, hits=hits, state_only=state_only),
                                signal=("NEW" if not hits else "RARE EVENT") if event else None, **base)

        candidates = [r for p in probes if (r := scored(*p)) and r["signal"]]
        extremes = {symbols[k]: int(tails[j, k]) for k in np.flatnonzero(tails[j])}
        best = live._best(candidates, extremes, int(active[j].sum()),
                          lambda sid: scored(sid, breadth(tuple(np.flatnonzero(active[j])))))
        if best:
            yield int(i), best


def _rows(asset, tf, frame, *, observed=None, verified=None):
    """Yield (bar index, row) in time order, never the leaderboard truncation."""
    if frame.empty or asset in live.PEGGED:
        return
    if observed is None:
        observed = frame.index.date
    if verified is None:
        verified = np.ones(len(frame), dtype=bool)
    if tf == "H4":
        tapes = {}
        h4.h4_readings(frame, keep=tapes)
        hours = frame.index.tz_convert(NY).hour
        samples = [np.flatnonzero(hours == h) for h in hours.unique()]
    else:
        tapes = indicators.evaluate(frame, tf)[1]
        samples = [np.arange(len(frame))]
    readings = {sid: live._reading(sid, t, frame).to_numpy(dtype=float) for sid, t in tapes.items()}
    streams = [_walk(asset, tf, frame, s, tapes, readings, observed, verified) for s in samples]
    yield from merge(*streams, key=lambda p: p[0])


def _h4_sessions(asset, hours, bars):
    """Venue day of the actual last hour. Mirror h4_calendar's end-hour veto."""
    fx = h4.ticker(asset).endswith("=X")
    ends = hours.index + HOUR
    last = ends.searchsorted(bars.index, side="right") - 1
    zone = data.CLOCKS.get(asset, (NY,))[0]
    wall = hours.index[last].tz_convert(zone).tz_localize(None)
    if fx or asset in feeds.FUTURES or asset == "DXY":
        wall += 7 * HOUR  # Sunday evening belongs to Monday's NY session.
    dates = wall.normalize()
    if fx:
        good = (ends[last] == bars.index) & np.array([freshness.is_session("FX", d) for d in dates.date])
    else:
        good = np.ones(len(bars), dtype=bool)
        venue = data.WEEK_CALENDARS.get(asset)
        for year in np.unique(dates.year):
            if not venue:
                continue
            try:
                schedule = h4_calendar._schedule(venue, year, asset if asset in {"ASX200", "VIX"} else None)
            except (ValueError, KeyError, xc.errors.InvalidCalendarName):
                continue  # As in compare, an unavailable calendar isn't a verified missing candle.
            loc = np.flatnonzero((dates.year == year) & dates.isin(schedule.index))
            bells = pd.DatetimeIndex(schedule.loc[dates[loc]])
            final = bells <= bars.index[loc]
            k = hours.index.searchsorted(bells, side="left") - 1
            seen = (k >= 0) & (ends[k] >= bells)
            if asset in {"ASX200", "VIX"}:
                seen &= hours.index[k] >= bells.floor("h")
            good[loc] &= ~final | seen
    return dates, good


def _asset(ctx, asset):
    key = "tech:" + asset
    note = "D/W completed session close, H4 completed NY grid bar to subsequent daily closes"
    if asset == "AU10Y":
        note = "D/W latest observation per frequency in the RBA weekly release. Entry on release day."
    elif asset in RELEASES:
        note = "D/W completed session. Entry waits for the next publisher session."
    ctx.map(dict(tab="technicals", id=asset, x=dict(instrument=live.ALIASES.get(asset, asset))), key, note=note)
    if asset not in ctx.bars or key not in ctx.prices:
        ctx.missing.add(f"Technicals {asset} no verified public session history")
        return

    def emit(row):
        available = _release(asset, row["x"]["frame"], row["obs_date"])
        if available:
            ctx.emit(row, key, available=available, direction=row["x"]["direction"], note=note)

    daily = ctx.bars[asset]
    for _, row in _rows(asset, "D", daily):
        emit(row)
    weekly = data.weekly_bars(daily, ctx.as_of)
    if not weekly.empty:
        weekly.attrs.update(daily.attrs)
        closes = daily.index.to_series().resample("W-FRI").last().loc[weekly.index]
        for _, row in _rows(asset, "W", weekly, observed=closes.dt.date.to_numpy()):
            emit(row)
    if asset not in ctx.hourly or asset in feeds.FX_METALS:
        return
    end = pd.Timestamp(ctx.as_of + " 17:00", tz=NY).tz_convert("UTC")
    fx = h4.ticker(asset).endswith("=X")
    hours = h4._finished_hours(ctx.hourly[asset], end, fx)
    bars = h4.four_hour(hours, end, fx=fx)
    if bars.empty:
        return
    days, good = _h4_sessions(asset, hours, bars)
    good &= days.isin(ctx.prices[key].index)
    for i, row in _rows(asset, "H4", bars, verified=good):
        ctx.emit(row, key, available=str(days[i].date()), entry=float(bars.close.iat[i]),
                 direction=row["x"]["direction"], note=note)


def replay(ctx):
    for asset in sorted(feeds.assets().keys() - live.PEGGED):
        _asset(ctx, asset)
