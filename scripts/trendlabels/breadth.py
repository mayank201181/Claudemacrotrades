"""Class breadth and quoted-pair currency strength on completed desk sessions.

See docs/ta_summary.md. No levels are serialized. A missing endpoint never
becomes a carry-forward or a longer return under a shorter horizon label.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from itertools import pairwise
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from scripts import freshness

from .ta_metrics import calendar_for

CLASSES = ("g10_fx", "asia_fx", "em_fx", "rates", "equities", "commodities")
CURRENCIES = [
    "USD",
    "EUR",
    "JPY",
    "GBP",
    "AUD",
    "NZD",
    "CAD",
    "CHF",
    "NOK",
    "SEK",
    "CNH",
    "KRW",
    "SGD",
    "INR",
]
HORIZONS = (5, 20, 60)
METRICS = ("primary_up", "short_up", "turned_week")
# Avoid counting fund proxies alongside the underlying markets, or combining
# yield direction with the direction of a slope or a volatility index.
EXCLUDE = {"TLT", "GLD", "CPER", "EWZ", "USO", "VIX", "VXN", "OVX", "MOVE", "US2Y10Y", "US5Y30Y", "US2Y30Y"}


def _iso(date):
    return date.date().isoformat() if date is not None else None


def _fx_days(now):
    local = now.astimezone(ZoneInfo("America/New_York"))
    day = local.date() - dt.timedelta(days=local.hour < 17)
    days = []
    while len(days) < 1262:
        if freshness.is_session("FX", day):
            days.append(day)
        day -= dt.timedelta(days=1)
    return pd.DatetimeIndex(days[::-1])


def _signals(name, frame, history, calendar):
    """Use native observations and TL1's exact against-trend transition."""
    rows = history[-1280:]  # prior day + 1,260 prior observations + weekly warmup
    dates = pd.DatetimeIndex([r["date"] for r in rows])
    if not dates.equals(frame.index[-len(rows) :]):
        raise ValueError(f"{name}: TL1 sessions differ from the input history")
    p = pd.Series([r["primary"] for r in rows], index=dates, dtype=float)
    s = pd.Series([r["short"] for r in rows], index=dates)
    m = pd.Series([r["mom"] for r in rows], index=dates)
    if not (p.dropna().isin([-1, 0, 1]).all() and s.isin([-1, 1]).all() and m.isin(range(-2, 3)).all()):
        raise ValueError(f"{name}: invalid TL1 state")
    turns = m.eq(-2 * s) & m.ne(m.shift())
    weeks = dates.to_period("W-SUN")
    # Require every transition this week including the lead-in close. A
    # scheduled venue holiday is fine. A missing Monday makes Tuesday's
    # week-to-date flag unknowable, even if both Tuesday states are valid.
    day = dates.date
    gaps = pd.Series(
        [True]
        + [
            prev != freshness.prior_close(today, calendar, "daily")
            or not freshness.is_session(calendar, today)
            for prev, today in pairwise(day)
        ],
        index=dates,
    )
    incomplete = gaps.groupby(weeks).cummax()
    turned = turns.groupby(weeks).cummax().astype(float).mask(incomplete)
    return p.gt(0).astype(float).mask(p.isna()), s.gt(0).astype(float), turned


def _rank(share, i, weekly):
    """Same-weekday ranks for week-to-date counts avoid a mechanical Friday peak."""
    if i < 0:
        return None, 0
    history = share.iloc[max(0, i - 1260) : i].dropna()
    if weekly:
        history = history[history.index.weekday == share.index[i].weekday()]
    n = len(history)
    value = share.iloc[i]
    if n < (52 if weekly else 252) or pd.isna(value):
        return None, n
    return round(100 * float((history < value).sum() + 0.5 * (history == value).sum()) / n, 4), n


def _fixed_rank(panel, i, weekly):
    # Freeze the observed names independently at each endpoint, so yesterday's
    # comparison cannot depend on today's coverage. With a fixed denominator
    # ranking the integer numerator avoids floating point share ties.
    cohort = panel.iloc[i].dropna() if i >= 0 else pd.Series(dtype=float)
    if cohort.empty:
        return cohort, None, 0
    counts = panel.loc[:, cohort.index].sum(axis=1, skipna=False)
    return cohort, *_rank(counts, i, weekly)


def _measure(panel, weekly, members):
    """Require the same assets on both sides of each change in share."""
    current, rank, n5y = _fixed_rank(panel, len(panel) - 1, weekly)
    previous, prior, prior_n5y = _fixed_rank(panel, len(panel) - 2, weekly)
    same = current.index.equals(previous.index)
    result = {
        "share_pct": round(100 * float(current.mean()), 2) if len(current) else None,
        "n": len(current),
        "pct5y": rank,
        "n5y": n5y,
        "prior_pct5y": prior,
        "prior_n5y": prior_n5y,
        "partial": current.empty or len(current) < members,
        "prior_n": len(previous),
        "prior_partial": previous.empty or len(previous) < members,
        "delta_pctile_1d": round(rank - prior, 4)
        if same and rank is not None and prior is not None
        else None,
    }
    result["n_turned" if weekly else "n_up"] = int(current.sum())
    for h, label in ((5, "1w"), (20, "1m")):
        delta = (current - panel.iloc[-1 - h]).dropna() if len(panel) > h else pd.Series(dtype=float)
        result[f"n_{label}"] = len(delta)
        result[f"delta_{label}_pp"] = round(100 * float(delta.mean()), 2) if len(delta) else None
    return result


def _clock(names, frames, behind, fx_days=None):
    """A different local holiday is visible as missing common-date coverage."""
    dates = {s: frames[s].index[-1] for s in names if frames.get(s) is not None and len(frames[s])}
    end = max(dates.values(), default=None)
    latest = {s for s in dates if dates[s] == end}
    if end is None:
        return None, None, set()
    lags = [behind[s] for s in latest if behind.get(s) is not None]
    lag = int(min(lags)) if lags else None
    if fx_days is not None:
        if end > fx_days[-1]:
            raise ValueError("Unfinished FX session")
        overdue = freshness.lag("FX", end.date(), fx_days[-1].date())
        if overdue:
            return end, max(lag or 0, overdue), set()
    return end, lag, {s for s in latest if behind.get(s) == 0}


def _breadth(cls, names, frames, states, behind, as_of, days):
    fx = cls.endswith("_fx")
    end, lag, fresh = _clock(names, frames, behind, days if fx else None)
    history = {
        s: _signals(s, frames[s], states[s], "FX" if fx else calendar_for(s))
        for s in names
        if frames.get(s) is not None and len(frames[s]) and states.get(s)
    }
    active = sorted(fresh & history.keys())
    pending = len(names) - len(active)
    result = {
        "as_of": as_of,
        "last_bar_date": _iso(end),
        "sessions_behind": lag,
        "n_members": len(names),
        "n_fresh": len(active),
        "partial": bool(pending) or not active,
    }
    if not active:
        index = pd.DatetimeIndex([])
    elif fx:
        index = days
    else:
        # The observed union allows non-US holidays without inserting phantom
        # observations. A missing member on either endpoint has zero weight.
        index = pd.DatetimeIndex(sorted({d for s in history for d in frames[s].index[-1262:]}))[-1262:]
    for d, label in ((1, "prior_date"), (5, "date_1w"), (20, "date_1m")):
        result[label] = _iso(index[-1 - d]) if len(index) > d else None
    for j, metric in enumerate(METRICS):
        panel = pd.DataFrame({s: row[j] for s, row in history.items()}, index=index)
        if active:
            panel.loc[end, panel.columns.difference(active)] = np.nan
        result[metric] = _measure(panel, metric == "turned_week", len(names))
        result["partial"] |= result[metric]["partial"]
    return result


def _crosses(classes):
    pairs = defaultdict(list)
    for name, cls in sorted(classes.items()):
        base, quote = name[:3], name[3:]
        if cls in CLASSES[:3] and base != quote and base in freshness.ISO and quote in freshness.ISO:
            pairs[tuple(sorted((base, quote)))].append(name)
    return pairs


def _window(returns, start, available):
    used = sorted(s for s in returns if pd.notna(returns[s].iloc[-1])) if available else []
    value, z, stronger, n2y = None, None, None, 0
    if used:
        # Match the active counterparties at every historical endpoint. A
        # single live cross must never be standardized against a broad basket.
        aggregate = pd.DataFrame(returns).mean(axis=1, skipna=False)
        value = float(aggregate.iloc[-1])
        stronger = round(100 * sum(bool(returns[s].iloc[-1] > 0) for s in used) / len(used), 2)
        prior = aggregate.iloc[-505:-1].dropna()
        n2y = len(prior)
        if n2y >= 126:
            sigma = float(prior.std(ddof=1))
            if sigma > 1e-12:
                z = round((value - float(prior.mean())) / sigma, 4)
    return {
        "log_pct": round(value, 6) if value is not None else None,
        "z2y": z,
        "n2y": n2y,
        "n": len(used),
        "pairs": used,
        "stronger_pct": stronger,
        "start": _iso(start) if available else None,
    }


def _strength(frames, classes, behind, as_of, days):
    """Every bilateral contributes once, in the focal currency's direction."""
    edges = _crosses(classes)
    index = days[-(504 + max(HORIZONS) + 1) :]
    prices = pd.DataFrame(
        {
            s: frames[s].close
            for names in edges.values()
            for s in names
            if frames.get(s) is not None and len(frames[s])
        },
        index=index,
    )
    log = np.log(prices.where((prices > 0) & np.isfinite(prices)))
    # The stale observation remains part of its historical sample only.
    log.loc[index[-1], [s for s in log if behind.get(s) != 0]] = np.nan
    returns = {h: 100 * log.diff(h) for h in HORIZONS}
    output = {}
    for ccy in CURRENCIES:
        peers = {edge: names for edge, names in edges.items() if ccy in edge}
        names = [s for quotes in peers.values() for s in quotes]
        end, lag, fresh = _clock(names, frames, behind, days)
        windows = {}
        for h, panel in returns.items():
            signed = {}
            for quotes in peers.values():
                # A direct and an inverse are one counterparty. Prefer the
                # lexically first complete quote for the current window
                # and keep exactly that same quote for the z-score history.
                for symbol in quotes:
                    if symbol in panel and pd.notna(panel[symbol].iloc[-1]):
                        sign = 1 if symbol[:3] == ccy else -1
                        signed[symbol] = sign * panel[symbol]
                        break
            windows[str(h)] = _window(signed, index[-1 - h], bool(fresh))
        partial = not peers or any(w["n"] < len(peers) for w in windows.values())
        output[ccy] = {
            "as_of": as_of,
            "last_bar_date": _iso(end),
            "sessions_behind": lag,
            "n_pairs": len(peers),
            "partial": partial,
            "windows": windows,
        }
    return output


def _common_fx(frames, states, classes):
    """Leave out closes made on a global FX closure (25 December, 1 January).

    An onshore pair can trade then on its own calendar (USDTWD, 25 Dec 2026), but the common FX panel has no such
    session. An unfinished FX session is not touched here, and _clock still refuses it.
    """
    frames, states = dict(frames), dict(states)
    for name, cls in classes.items():
        frame = frames.get(name)
        if not cls.endswith("_fx") or frame is None or not len(frame):
            continue
        closed = {d for d in frame.index[frame.index.weekday < 5] if not freshness.is_session("FX", d.date())}
        if closed:
            frames[name] = frame[~frame.index.isin(closed)]
            if states.get(name):
                states[name] = [r for r in states[name] if pd.Timestamp(r["date"]) not in closed]
    return frames, states


def build_breadth(frames, classes, as_of, *, states, behind):
    """Build E3 from E1's canonical frames, internal states and native lags."""
    now = dt.datetime.fromisoformat(as_of)
    if now.tzinfo is None:
        raise ValueError("as_of must have a timezone")
    days = _fx_days(now)
    for name, frame in frames.items():
        if frame is None or not len(frame):
            continue
        idx = frame.index
        if (
            not isinstance(idx, pd.DatetimeIndex)
            or idx.tz is not None
            or idx.hasnans
            or not idx.is_unique
            or not idx.is_monotonic_increasing
            or not idx.equals(idx.normalize())
            or idx[-1].date() > now.astimezone(dt.UTC).date()
        ):
            raise ValueError(f"{name}: invalid session index")
    frames, states = _common_fx(frames, states, classes)
    breadth = {}
    for cls in CLASSES:
        names = sorted(s for s, group in classes.items() if group == cls and s not in EXCLUDE)
        breadth[cls] = _breadth(cls, names, frames, states, behind, as_of, days)
    return {"breadth": breadth, "strength": _strength(frames, classes, behind, as_of, days)}
