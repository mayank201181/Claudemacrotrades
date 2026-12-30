"""FX option maps. Each observation is one dated tuple, never an as-of join."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
import math
from statistics import median

import numpy as np
import pandas as pd

from scripts.freshness import is_session, prior_close
from . import dtcc, engine, quality
from .publish import MATURITY

LABEL = {**MATURITY, 504: '2Y'}
LOOKS = ('1Y', '2Y')
CARRY = set('JPY BRL MXN ZAR HUF TRY INR'.split())
MIN_HISTORY = 20
SPECS = {
    'gamma': {LABEL[t]: (t,) for t in (5, 10, 21, 42, 63)},
    'vega': {LABEL[t]: (t, 63) for t in (126, 252, 504)},
    # Start, end and (when different from start) the length of the forward.
    'fva': {'1M1M': (21, 42), '2M1M': (42, 63, 21), '3M3M': (63, 126), '6M6M': (126, 252)},
    'correlation': {LABEL[t]: (t,) for t in (63, 126, 252)},
    'spread': {LABEL[t]: (t,) for t in (63, 126, 252)},
}


class Unavailable(ValueError):
    """A controlled, public exclusion. Unexpected failures omit the file."""


class MissingWindow(Unavailable):
    """A missing close prevents a date match. An invalid IV tuple is different."""


def implied_correlation(cross, a, b):
    rho = (a*a + b*b - cross*cross) / (2*a*b)
    if not -1 <= rho <= 1:
        raise Unavailable('Implied correlation outside −1 to 1')
    return rho


def forward_vol(t1, t2, v1, v2):
    # Business time T = sessions / 252. The common divisor cancels.
    variance = (t2 * v2**2 - t1 * v1**2) / (t2 - t1)
    if variance < 0:
        raise Unavailable('Negative forward variance')
    return math.sqrt(variance)


def score(x, y):
    side = 'Buy watch' if max(x, y) < 50 else 'Sell watch' if min(x, y) > 50 else 'Mixed'
    return dict(watch=side, score=engine.num(100 - x - y))


def order(r):
    return r['watch'] == 'Mixed', -abs(r['score']), r['pair']


def forward_rows(mix):
    """Recover pure medians only inside the job. Check the original receipt first.

    A forward subsample needs three actual same-day prints. Do not stitch
    sparse legs together across days or price anything again at a guessed carry.
    """
    by_day = defaultdict(dict)
    for (s, t, day), r in mix.quotes.items():
        if int(r['n_forward']) >= 3 and int(r['pool_sessions']) == 1 and day not in mix.partial:
            by_day[day][s, t] = r
    for day, original in sorted(by_day.items()):
        tape, gaps = mix.day(day)
        if not tape:
            continue
        groups = defaultdict(list)
        for s, trades in tape.items():
            for v in trades:
                t = dtcc.BY_DTE[v[1]]
                if (s, t) in original and f'{s}/{t}' not in (gaps or []):
                    groups[s, t].append(v)
        pure = {}
        for r in dtcc.quote_rows(day, {day: groups}):
            key = r['symbol'], r['tenor']
            if all(str(original[key][k]) == str(r[k]) for k in dtcc.FIELDS):
                pure[key] = [v for v in groups[key] if v[3]]
        yield from dtcc.quote_rows(day, {day: pure})


def books(rows, as_of, known_on):
    out = defaultdict(dict)
    for r in rows:
        day = r['date']
        # One consistent next-morning clock for historical and current reports.
        if day <= as_of and day <= r['available_date'] <= known_on and (
                engine.day(r['available_date']) <= engine.day(day) + 1 and 0 < float(r['iv']) < 2000):
            out[r['symbol'], int(r['tenor'])][day] = r
    return out


@lru_cache(maxsize=4096)
def fx_window(stamp):
    """The five FX sessions ending on stamp, oldest first."""
    d = date.fromisoformat(stamp)
    if not is_session('FX', d):
        return ()
    days = [stamp]
    for _ in range(4):
        d = prior_close(d, 'FX', 'daily')
        days.append(d.isoformat())
    return tuple(reversed(days))


def five_session_book(book):
    # A pooled NDO can reuse prints and reach outside the five sessions.
    # Evaluate each leg on candidate dates across the book. Panel.series
    # requires a fresh quote from the actual tuple on each accepted date.
    windows = {d: fx_window(d) for d in {d for series in book.values() for d in series}}
    out = defaultdict(dict)
    for key, series in book.items():
        daily = {d: r for d, r in series.items() if int(r['pool_sessions']) == 1}
        for stamp, window in windows.items():
            days = [d for d in window if d in daily]
            if len(days) < 3:
                continue
            latest = daily[days[-1]]
            out[key][stamp] = dict(
                iv=median(float(daily[d]['iv']) for d in days),
                days=len(days), first=days[0], last=days[-1], last_iv=float(latest['iv']),
                prints=sum(int(daily[d]['n']) for d in days),
                # Keep the original thin / forward checks on the latest daily mark.
                n=latest['n'], n_forward=latest['n_forward'], pool_sessions=1)
    return out


def leg_input(s, t, r):
    def count(k):
        return int(r[k]) if r.get(k) is not None else None
    leg = dict(symbol=s, tenor=LABEL[t], iv=engine.num(float(r['iv'])), n=count('n'),
               forward=count('n_forward'), pool=count('pool_sessions'))
    if 'last_iv' in r:
        leg.update(days=r['days'], first=r['first'], last=r['last'],
                   prints=r['prints'], last_iv=engine.num(r['last_iv']))
    return leg


def curve_issue(book, s, t, stamp):
    """Apply the desk's adjacent-tenor checks without using a later neighbour."""
    tenors = {}
    for term in MATURITY:
        series = book.get((s, term), {})
        # A resting leg is valid within today's tuple. Earlier candidate
        # dates from unrelated pairs must not make an old neighbour newer.
        d = stamp if stamp in series else max(
            (day for day, r in series.items() if day < stamp and r.get('last', day) == day), default=None)
        tenors[str(term)] = {'current': dict(iv_date=d, iv=float(series[d]['iv']) if d else None,
                                             iv_source=dtcc.SOURCE)}
    return quality.problem({'tenors': tenors}, t)


def flags(inputs, age, n, issues, preview):
    marks = []
    if age:
        marks.append(f'Stale by {age} days')
    if n < MIN_HISTORY:
        marks.append(f'Under {MIN_HISTORY} prior days')
    if any(i['n'] is None or i['forward'] is None for i in inputs):
        marks.append('Print mix unavailable')
    if any(i['n'] is not None and i['n'] < quality.MIN_PRINTS for i in inputs):
        marks.append(f'Under {quality.MIN_PRINTS} prints')
    if any(i['forward'] is not None and 2*i['forward'] <= i['n'] for i in inputs):
        marks.append('At most half forward')
    if any((i['pool'] or 1) > 1 for i in inputs):
        marks.append('Pooled NDO')
    if preview:
        marks.append('Partial history')
    return marks + sorted(set(filter(None, issues)))


def ranks(value, days, values, cut):
    stats = engine._percentiles(value, days, values, cut)
    return {look: dict(value=engine.num(value), p=r['p'], n=r['n'], first=r['first'])
            for look in LOOKS if (r := stats[look])['n']}


@lru_cache(maxsize=4096)
def sessions(stamp, n):
    d = date.fromisoformat(stamp)
    result = []
    while len(result) < n:
        d += timedelta(days=1)
        if is_session('FX', d):
            result.append(d.isoformat())
    return result


def gamma_panel(frame, stamp, t, iv, days, ratios):
    window = frame.loc[:stamp].tail(t + 1).copy()
    future = sessions(stamp, t + 1)
    panel = {}
    for field, fn in [('high', max), ('low', min)]:
        # The opening anchor contributes only its close. A tied extreme
        # survives until its last occurrence also leaves the window.
        levels = [window.close.iloc[0], *window[field].iloc[1:]]
        extreme = fn(levels)
        i = max(j for j, v in enumerate(levels) if v == extreme)
        panel[field + '_date'] = window.index[i].date().isoformat()
        # A bar becomes the anchor before exiting if it closed at the extreme.
        shifts = i + int(window.close.iloc[i] == extreme)
        panel[field + '_out'] = future[shifts - 1]
    window.loc[pd.Timestamp(future[0])] = window.close.iloc[-1]
    travel = engine.outcomes(window, {}, t)['range']
    premium = engine.straddle(iv, t)
    panel.update(range=engine.num(travel[-2]), premium=engine.num(premium))
    flat = ranks(premium / travel[-1], days, ratios, engine.day(future[0])) if travel[-1] > 0 else {}
    return {look: dict(panel, flat=flat.get(look)) for look in LOOKS}


class Panel:
    def __init__(self, private, metadata, as_of):
        self.meta = {r['symbol']: r for r in metadata if r['asset_class'] == 'fx'}
        self.as_of = as_of
        self.root = private
        # Per-build caches, never shared between editions.
        self.frame = lru_cache(maxsize=None)(self._frame)
        self.outcome = lru_cache(maxsize=None)(self._outcome)
        self.common = lru_cache(maxsize=None)(self._common)

    def _frame(self, s):
        return engine._book(self.root, self.meta[s], engine.day(self.as_of))

    def _outcome(self, s, t):
        o = engine.outcomes(self.frame(s), self.meta[s], t)
        # Noon-only bridge observations cannot stand in for daily closes.
        for start, end in self.meta[s].get('fx_coverage', {}).get('h10_ranges', []):
            overlap = (o['start'] <= engine.day(end)) & (o['end'] >= engine.day(start))
            o['classic_rv'][overlap] = np.nan
            o['range'][overlap] = np.nan
        # Retain only the part of the close archive overlapping the DTCC tape.
        first = o['end'].searchsorted(engine.day(self.as_of) - 731)
        dates = o['end'][first:].astype('datetime64[D]').astype(str)
        return dict(zip(dates, zip(o['range'][first:], o['classic_rv'][first:])))

    def usd_leg(self, currency):
        return currency+'USD' if currency+'USD' in self.meta else 'USD'+currency

    def _common(self, legs):
        # Intersect closes before differencing. A return spans exactly the
        # same interval on both legs, even across a local holiday.
        frames = []
        for s, excluded in legs:
            f = self.frame(s)['close'].copy()
            for start, end in excluded:
                f.loc[start:end] = np.nan
            frames.append(f)
        frame = pd.concat(frames, axis=1, join='inner').dropna()
        dates = frame.index.to_numpy('datetime64[D]').astype(int)
        return dates, frame.to_numpy()

    def realised(self, a, b, stamp, t):
        legs = tuple((s, tuple(map(tuple, self.meta[s].get('fx_coverage', {}).get('h10_ranges', []))))
                     for s in (a, b))
        dates, prices = self.common(legs)
        end = engine.day(stamp)
        i = dates.searchsorted(end)
        if (i < t or i == len(dates) or dates[i] != end or
                (np.diff(dates[i-t:i+1]) > 20).any() or (prices[i-t:i+1] <= 0).any()):
            raise MissingWindow('Missing common USD closes')
        changes = np.diff(np.log(prices[i-t:i+1]), axis=0)
        # USD per foreign currency for both legs.
        changes *= [-1 if s.startswith('USD') else 1 for s in (a, b)]
        if (np.ptp(changes, axis=0) == 0).any():
            raise Unavailable('Constant USD leg')
        return float(np.corrcoef(changes.T)[0, 1])

    def legs(self, kind, pair, terms):
        if kind == 'correlation':
            return [(pair, terms[0])] + [(self.usd_leg(c), terms[0]) for c in (pair[:3], pair[3:])]
        return [(pair, t) for t in terms]

    def values(self, kind, pair, terms, stamp, vols):
        t, iv = terms[0], vols[0]
        if kind == 'gamma':
            width, _ = self.outcome(pair, t).get(stamp, (None, None))
            if not width or not math.isfinite(width):
                raise MissingWindow('No complete positive range on IV date')
            return iv, engine.straddle(iv, t) / width, {}
        if kind == 'vega':
            return iv, iv / vols[1], {}
        if kind == 'fva':
            fwd = forward_vol(t, terms[1], iv, vols[1])
            return fwd, fwd / vols[terms.index(terms[1] - t)], {}
        if kind == 'correlation':
            rho = implied_correlation(*vols)
            a, b = (self.usd_leg(c) for c in (pair[:3], pair[3:]))
            realised = self.realised(a, b, stamp, t)
            return rho, rho - realised, dict(realised=engine.num(realised))
        if kind == 'spread':
            _, rv = self.outcome(pair, t).get(stamp, (None, None))
            if rv is None or not math.isfinite(rv):
                raise MissingWindow('Missing daily closes on IV date')
            return iv, iv - rv, dict(rv=engine.num(rv))
        raise KeyError(kind)

    def series(self, kind, pair, terms, book, *, required=None):
        keys = self.legs(kind, pair, terms)
        if 504 in terms:
            raise Unavailable('No 2Y DTCC bucket')
        if not all(s in self.meta for s, _ in keys):
            raise Unavailable('No USD leg in Vol')
        if not all(book.get(k) for k in keys):
            raise Unavailable('Missing IV on a required leg')
        stamps = sorted(set.intersection(*(set(book[k]) for k in keys)))
        stamps = [d for d in stamps if any(book[k][d].get('last', d) == d for k in keys)]
        if required:
            stamps = [d for d in stamps if d <= required]
        if not stamps or required and stamps[-1] != required:
            raise Unavailable('No common IV date')
        stamp = missing = invalid = None
        days, xs, ys = [], [], []
        for d in stamps:
            vols = [float(book[k][d]['iv']) for k in keys]
            try:
                x, y, extra = self.values(kind, pair, terms, d, vols)
            except MissingWindow as exc:
                # Select the latest date shared by the whole tuple, including spot.
                missing = f'{exc} · {d}'
                continue
            except Unavailable as exc:
                # An invalid triangle or variance must not revive an older dot.
                stamp, invalid = d, f'{exc} · {d}'
                continue
            stamp, invalid = d, None
            days.append(engine.day(d))
            xs.append(x)
            ys.append(y)
        if stamp is None or required and stamp != required:
            raise MissingWindow(missing)
        if invalid:
            raise Unavailable(invalid)
        inputs = [leg_input(s, t, book[s, t][stamp]) for s, t in keys]
        issues = [curve_issue(book, s, t, stamp) for s, t in keys]
        xr, yr = ranks(xs[-1], days, xs, days[-1]), ranks(ys[-1], days, ys, days[-1])
        details = (gamma_panel(self.frame(pair), stamp, terms[0], xs[-1], days, ys)
                   if kind == 'gamma' else dict.fromkeys(LOOKS, extra))
        return stamp, {look: dict(x=xr[look], y=yr[look], inputs=inputs, extra=details[look],
                                  **score(xr[look]['p'], yr[look]['p']))
                       for look in xr}, issues

    def view(self, kind, terms, mixed, pure, preview):
        result = {look: dict(rows=[], missing=[]) for look in LOOKS}
        for pair in sorted(self.meta):
            if kind == 'correlation' and 'USD' in pair:
                continue
            try:
                stamp, baseline, issues = self.series(kind, pair, terms, mixed)
            except Unavailable as exc:
                for group in result.values():
                    group['missing'].append(dict(pair=pair, reason=str(exc)))
                continue
            try:
                _, matched, clean_issues = self.series(kind, pair, terms, pure, required=stamp)
            except Unavailable:
                matched = {}
            for look, group in result.items():
                clean = look in matched
                if not clean and look not in baseline:
                    group['missing'].append(dict(pair=pair, reason=f'No earlier matched day in {look} · {stamp}'))
                    continue
                row = (matched if clean else baseline)[look]
                if clean and look in baseline:
                    row['comparison'] = {k: baseline[look][k] for k in ('x', 'y', 'score')}
                age = engine.day(self.as_of) - engine.day(stamp)
                warnings = flags(row['inputs'], age, row['x']['n'], clean_issues if clean else issues, preview)
                group['rows'].append(dict(row, pair=pair, date=stamp, age=age, flags=warnings,
                                          carry=bool({pair[:3], pair[3:]} & CARRY),
                                          basis='forward' if clean else 'mixed'))
        for group in result.values():
            group['rows'].sort(key=order)
        return result


def build(private, metadata, fx, as_of, known_on, build_id, *, mix=None, preview=False, five_day=False):
    panel = Panel(private, metadata, as_of)
    mixed = books((r for r in fx if not mix or r['date'] not in mix.partial), as_of, known_on)
    pure = books(forward_rows(mix), as_of, known_on) if mix else {}
    if five_day:
        mixed = five_session_book(mixed)
        pure = five_session_book(pure)
    maps = {kind: {label: panel.view(kind, terms, mixed, pure, preview) for label, terms in specs.items()}
            for kind, specs in SPECS.items()}
    return dict(v=1, as_of=as_of, build_id=build_id, preview=preview, maps=maps)
