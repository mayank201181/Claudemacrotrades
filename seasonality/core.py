"""Seasonal statistics for one series. Pure functions on (dates, closes); no I/O.

Conventions (owner's screenshots of 15 Dec 2026, a Bloomberg seasonality dashboard):
- A seasonal window enters at the close on or before the same calendar day in each prior year and exits H sessions
  later in that series' own trading calendar. Year j means "j years before the anchor's year".
- Moves are in the series' natural unit: % for prices, bp for yields and spreads, points for vols and forward pips.
- Everything published is a derived statistic (moves, hit counts, dates). No price level leaves the runner.
"""
from __future__ import annotations

from bisect import bisect_right
from datetime import date, timedelta

import numpy as np

from scripts.freshness import is_session

HORIZONS = (3, 5, 10, 20)
OFFSETS = 11            # entries today and on the next 10 weekdays
YEARS = 20              # per-year detail kept for the scanners (lookbacks 3/5/10/20)
DEEP_YEARS = 40         # per-year detail kept for the deep dive
LOOKBACKS = (3, 5, 10, 20)
HITS = (60, 70, 80, 90, 100)
MEDS = (0.2, 0.4, 0.6, 0.8)  # in display units; bp series use x10 (2/4/6/8 bp)
BT_SESSIONS = 252
PATHS = (21, 42, 63)
ANALOG_FWD = (10, 21, 63)


def kind(meta, closes):
    """Return (label, scale, mover). scale turns a move into the stored integer."""
    unit = meta.get("unit") or "price"
    cls = meta.get("asset_class") or ""
    sid = meta.get("id") or ""
    if sid.startswith("FWD_") or unit == "pips":
        return "pips", 100, lambda a, b: b - a
    if cls == "Rates" and unit in ("bp", "%"):
        # History stores unit "bp" series already in basis points (history/sources.py, country_feed.py) and unit "%"
        # rate series in percent; same convention as the app's History chart.
        factor = 1.0 if unit == "bp" else 100.0
        return "bp", 10, lambda a, b: (b - a) * factor
    if unit in ("%", "vol_pt") or cls == "Vol":
        return "pts", 100, lambda a, b: b - a
    if unit in ("count", "rho"):
        return unit, 100, lambda a, b: b - a
    if len(closes) and np.nanmin(closes) <= 0:
        return "pts", 100, lambda a, b: b - a
    return "%", 100, lambda a, b: (b / a - 1.0) * 100.0


def threshold(label, med):
    return med * 10 if label == "bp" else med


def shift_year(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year - years, day=28)


def weekdays_after(d: date, n: int):
    out, cur = [d], d
    while len(out) < n:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            out.append(cur)
    return out


class Series:
    def __init__(self, meta, dates, closes):
        self.meta = meta
        self.d = np.asarray(dates, dtype="datetime64[D]")
        self.c = np.asarray(closes, dtype=float)
        ok = np.isfinite(self.c)
        self.d, self.c = self.d[ok], self.c[ok]
        self.label, self.scale, self.mover = kind(meta, self.c)
        self.n = len(self.c)

    def at_or_before(self, target: date, slack=6):
        i = int(np.searchsorted(self.d, np.datetime64(target, "D"), side="right")) - 1
        if i < 0 or (np.datetime64(target, "D") - self.d[i]).astype(int) > slack:
            return None
        return i

    def move(self, i, j):
        return self.mover(self.c[i], self.c[j])

    def window(self, target: date, h: int):
        """Move from the close on or before target to h sessions later, or None."""
        i = self.at_or_before(target)
        if i is None or i + h >= self.n:
            return None
        # A long gap inside the window means a broken history, not a seasonal move.
        if (self.d[i + h] - self.d[i]).astype(int) > h * 2 + 12:
            return None
        return self.move(i, i + h)

    def windows(self, targets, h):
        """Vectorised window(): array of moves (nan where unavailable) for a list of target dates."""
        t = np.array(targets, dtype="datetime64[D]")
        i = np.searchsorted(self.d, t, side="right") - 1
        ok = (i >= 0) & (i + h < self.n)
        ic = np.clip(i, 0, self.n - 1)
        jc = np.clip(i + h, 0, self.n - 1)
        ok &= (t - self.d[ic]).astype(int) <= 6
        ok &= (self.d[jc] - self.d[ic]).astype(int) <= h * 2 + 12
        a, b = self.c[ic], self.c[jc]
        with np.errstate(all="ignore"):
            m = self.mover(a, b)
        return np.where(ok, m, np.nan)

    def q(self, x):
        return None if x is None or not np.isfinite(x) else int(round(x * self.scale))


def per_year(s: Series, entries, years=YEARS):
    """r[k][hi] = list over j=1..years of the stored move for entry k, horizon HORIZONS[hi]."""
    out = []
    for e in entries:
        row = []
        for h in HORIZONS:
            row.append([s.q(s.window(shift_year(e, j), h)) for j in range(1, years + 1)])
        out.append(row)
    return out


def _complete_through(s: Series, asof: date, slack: int):
    """Stop at the first missing market session, within the existing lookup tolerance."""
    stop = int(np.searchsorted(s.d, np.datetime64(asof), side="right"))
    if stop == 0:
        return date.min
    last = s.d[stop - 1].astype(object)
    cal = s.meta.get("calendar")
    # A trade-driven tape has no guaranteed daily print. Keep its last-print convention.
    limit = last + timedelta(days=slack)
    end = min(asof, limit) if s.meta.get("cadence") == "print" else last
    while end < limit:
        day = end + timedelta(days=1)
        open_day = is_session(cal, day) if cal else day.weekday() < 5
        if open_day:
            break
        end = day
    return end


def calendar_years(s: Series, asof: date, years=YEARS):
    """Completed calendar-month and ISO-week moves, per year (newest year first)."""
    # Share the month-end calendar, including official overrides and joint
    # sessions. Import locally because alignment also consumes Series.
    from .alignment import _month

    calendar = s.meta.get("calendar")

    def week_close(sunday):
        # Resolve the scheduled close first. A missing quote on an open day
        # must not turn the preceding observation into a holiday close.
        if calendar:
            sessions = _month(calendar, sunday.year, sunday.month)
            if not sessions:
                return None
            end = bisect_right(sessions, sunday)
            if not end:  # The first week can finish during a month-opening closure.
                prev = sunday.replace(day=1) - timedelta(days=1)
                sessions = _month(calendar, prev.year, prev.month)
                if not sessions:
                    return None
                end = len(sessions)
            close = sessions[end - 1]
        else:
            close = sunday - timedelta(days=2)  # weekday-only synthetic series
        if close > asof:
            return None
        # Only trade-driven tapes can lack a print on a scheduled session.
        # Preserve their four-day Sunday tolerance plus the actual close.
        slack = max(0, 4 - (sunday - close).days) if s.meta.get("cadence") == "print" else 0
        return s.at_or_before(close, slack)

    through = _complete_through(s, asof, 4)
    months, weeks = {}, {}
    y0 = asof.year
    for y in range(y0, y0 - years - 1, -1):
        mrow = []
        for m in range(1, 13):
            end = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
            start = date(y, m, 1) - timedelta(days=1)
            if end > through:
                mrow.append(None)
                continue
            i, j = s.at_or_before(start, 10), s.at_or_before(min(end, asof), 10)
            mrow.append(None if i is None or j is None or j <= i else s.q(s.move(i, j)))
        months[y] = mrow

    # A December close can already complete ISO week 1 of the next year.
    iso = asof.isocalendar().year
    for y in range(max(y0, iso), min(y0 - years, iso) - 1, -1):
        wrow = []
        nweeks = date(y, 12, 28).isocalendar()[1]
        i = week_close(date.fromisocalendar(y, 1, 7) - timedelta(days=7))
        for w in range(1, nweeks + 1):
            j = week_close(date.fromisocalendar(y, w, 7))
            wrow.append(None if i is None or j is None or j <= i else s.q(s.move(i, j)))
            i = j
        weeks[y] = wrow + [None] * (53 - nweeks)
    return months, weeks


def year_paths(s: Series, asof: date, years=DEEP_YEARS):
    """Cumulative move from the prior year-end close at 52 weekly points, per year (completed points only)."""
    through = min(asof, _complete_through(s, asof, 6))
    out = {}
    for y in range(asof.year, asof.year - years - 1, -1):
        base = s.at_or_before(date(y - 1, 12, 31), 10)
        if base is None:
            continue
        row = []
        for k in range(1, 53):
            t = date(y, 1, 1) + timedelta(days=7 * k - 1)
            if t > through:
                row.append(None)
                continue
            j = s.at_or_before(t, 6)
            row.append(None if j is None or j <= base else s.q(s.move(base, j)))
        if any(v is not None for v in row):
            out[y] = row
    return out


def stats(vals):
    v = np.array([x for x in vals if x is not None], dtype=float)
    n = v.size
    if n == 0:
        return None
    med = float(np.median(v))
    sign = 1 if med > 0 else -1 if med < 0 else 0
    hit = int(np.sum(np.sign(v) == sign)) if sign else 0
    return dict(n=n, med=med, avg=float(v.mean()), hit=hit, sign=sign)


def backtest(s: Series, years=YEARS):
    """Walk-forward check over the last BT_SESSIONS closes. For each close t the rule uses only the prior lookback
    years at that calendar day, trades H sessions in the median's direction, non-overlapping, completed only.
    Returns a flat list of [won, completed, pending] triples in the order lookback, horizon, hit, med (see
    LOOKBACKS, HORIZONS, HITS, MEDS); all zeros when the rule never fired."""
    n = s.n
    flat = [0] * (len(LOOKBACKS) * len(HORIZONS) * len(HITS) * len(MEDS) * 3)
    if n < 300:
        return flat
    t0 = max(0, n - BT_SESSIONS)
    ts = np.arange(t0, n)
    tdates = [s.d[t].astype(object) for t in ts]
    for hi, h in enumerate(HORIZONS):
        # R[t, j-1]: move of the window that started j years before t's date.
        targets = [shift_year(dt, j) for dt in tdates for j in range(1, years + 1)]
        # The scanner consumes per_year() rounded to integer display ticks. Select
        # historical signals on exactly that grid. A quoted yield change of 2 bp
        # otherwise straddles the inclusive cut depending on float subtraction.
        R = np.rint(s.windows(targets, h).reshape(len(ts), years) * s.scale)
        fwd = np.array([s.move(t, t + h) if t + h < n else np.nan for t in ts])
        for li, lb in enumerate(LOOKBACKS):
            sub = R[:, :lb]
            cnt = np.sum(np.isfinite(sub), axis=1)
            med = np.nanmedian(np.where(cnt[:, None] > 0, sub, 0.0), axis=1)
            med = np.where(cnt > 0, med, np.nan)
            sgn = np.sign(med)
            same = np.sum(np.sign(sub) == sgn[:, None], axis=1)
            full = cnt >= lb  # the scanner's full-history requirement
            rate = np.where(cnt > 0, same / np.maximum(cnt, 1) * 100, 0)
            for ki, hit in enumerate(HITS):
                for mi, m in enumerate(MEDS):
                    thr = round(threshold(s.label, m) * s.scale)
                    fire = full & (sgn != 0) & (rate >= hit - 1e-9) & (np.abs(med) >= thr)
                    idx = np.flatnonzero(fire)
                    if not idx.size:
                        continue
                    won = done = pend = 0
                    nxt = -1
                    for a in idx:
                        if a < nxt:
                            continue
                        if not np.isfinite(fwd[a]):
                            pend += 1
                            nxt = a + h
                            continue
                        r = fwd[a] * sgn[a]
                        done += 1
                        won += r > 0
                        nxt = a + h
                    at = (((li * len(HORIZONS) + hi) * len(HITS) + ki) * len(MEDS) + mi) * 3
                    flat[at:at + 3] = [int(won), int(done), int(pend)]
    return flat


def analogs(s: Series, top=5):
    """Shape matches of the latest L-session path against all earlier paths (ending more than a year ago).
    distance = 1 - Pearson correlation of the two paths. Forward moves after each match in stored units."""
    if s.n < 600:
        return {}
    x = np.log(s.c) if s.label == "%" else s.c.copy()
    out = {}
    for L in PATHS:
        cur = x[-(L + 1):]
        cz = (cur - cur.mean())
        cs = np.sqrt(np.sum(cz ** 2))
        if cs == 0:
            continue
        last_end = s.n - 1 - 252
        ends = np.arange(L, last_end - max(ANALOG_FWD) + 1)
        if ends.size < 50:
            continue
        win = np.lib.stride_tricks.sliding_window_view(x, L + 1)[ends - L]
        wz = win - win.mean(axis=1, keepdims=True)
        ws = np.sqrt(np.sum(wz ** 2, axis=1))
        ok = ws > 0
        corr = np.full(ends.size, -1.0)
        corr[ok] = (wz[ok] @ cz) / (ws[ok] * cs)
        dist = 1 - corr
        order = np.argsort(dist)
        picked = []
        for o in order:
            e = ends[o]
            if all(abs(e - p) > L for p in picked):
                picked.append(e)
            if len(picked) == top:
                break
        rows = []
        for e in picked:
            o = int(np.searchsorted(ends, e))
            amp = float(ws[o] / cs) if cs else None
            rows.append(dict(start=str(s.d[e - L]), end=str(s.d[e]), dist=round(float(dist[o]), 3),
                             amp=None if amp is None else round(amp, 2),
                             fwd=[s.q(s.move(e, e + f)) for f in ANALOG_FWD]))
        out[str(L)] = rows
    return out
