"""Causal correction episodes and first-passage controls for D17 topic 1.

All integer positions denote local trading sessions. Do not compact missing bars.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

SPECS = ((10, 50), (8, 50), (12, 50), (15, 50), (10, 38), (10, 62))
MONTHS = (21, 63, 126, 252)
HORIZONS = (2, 5, 10) + MONTHS
RT_COST = .05  # percentage points
BLOCK, SIMS, LIMIT = 21, 4096, 2520


@dataclass
class Episode:
    peak: int
    low1: int
    qualify: int = -1
    bounce: int = -1
    undercut: int = -1
    low2: int = -1
    signal: int = -1
    ambiguity: str = ""
    exit: str = ""
    last: int = -1

    def flag(self, text):
        if text not in self.ambiguity:
            self.ambiguity = (self.ambiguity + " " + text).strip()


class Series:
    """Market path with one clock. H/L use the prior bar for successive stages."""

    def __init__(self, data, mode):
        assert data.index.is_monotonic_increasing and data.index.is_unique
        self.index, self.mode = data.index, mode
        self.c = data.close.to_numpy(float)
        self.h = data.high.to_numpy(float) if mode == 'HL' else self.c
        self.l = data.low.to_numpy(float) if mode == 'HL' else self.c
        self.n = n = len(self.c)
        self.j = j = np.arange(n)
        self.valid = (self.l > 0) & (self.l <= self.c) & (self.c <= self.h)
        self.stop = np.minimum.accumulate(np.where(self.valid, n, j)[::-1])[::-1]
        # Max/min tables allow all first passage times to be evaluated vectorially.
        self.tables = [(1, self.h, self.l)]
        block = 1
        while block * 2 <= n:
            _, hi, lo = self.tables[-1]
            self.tables.append((2 * block, np.maximum(hi[:-block], hi[block:]),
                                np.minimum(lo[:-block], lo[block:])))
            block *= 2
        # A flat vendor OHLC is insufficient to test a barrier touch but the
        # dated close remains a legitimate input to the expanding drift fit.
        self.ret = np.log(data.close.where(data.close > 0)).diff()
        self.mu = self.ret.expanding(2).mean().to_numpy()
        self.var = self.ret.expanding(2).var().to_numpy()
        self.fwd = {}
        for k in HORIZONS:
            end = j + k
            ok = end < self.stop
            r = np.full(n, np.nan)
            r[ok] = 100 * (self.c[end[ok]] / self.c[ok] - 1)
            self.fwd[k] = r

    def day(self, i):
        return self.index[i].strftime('%Y-%m-%d') if 0 <= i < self.n else ''

    def races(self, start, top, bottom):
        """Return first strict hit after each start. Simultaneous breaches stay NaN."""
        start = np.asarray(start, int)
        top, bottom = np.broadcast_to(top, start.shape), np.broadcast_to(bottom, start.shape)
        p = start + 1
        limit = self.stop[start]
        for size, hi, lo in reversed(self.tables):
            q = np.flatnonzero(p + size <= limit)
            ii = p[q]
            inside = (hi[ii] <= top[q]) & (lo[ii] >= bottom[q])
            p[q[inside]] += size
        result = np.full(len(start), np.nan)
        q = np.flatnonzero(p < limit)
        above, below = self.h[p[q]] > top[q], self.l[p[q]] < bottom[q]
        result[q[above & ~below]] = 1
        result[q[below & ~above]] = 0
        return result, p

    def episodes(self, fall=10, bounce=50):
        """Return the ≥fall% funnel, real-time record/trough and nonpattern eligibility."""
        h, l = self.h, self.l
        rec = np.full(self.n, -1, int)
        trough = rec.copy()
        normal = np.zeros(self.n, bool)
        episodes = []
        ath = -np.inf
        e = None

        def finish(reason, when):
            if e is not None and l[e.low1] <= h[e.peak] * (1 - fall/100):
                e.last, e.exit = when, reason
                episodes.append(e)

        for i in self.j:
            if not self.valid[i]:
                finish('missing_bar', i - 1)
                e = None
                # A known close is a lower bound on the missing session high.
                # Never infer a new record below a prior known close.
                ath = max(ath, self.c[i], self.h[i])
                continue
            if e is not None and e.signal == -1:
                if e.low2 != -1:
                    if h[i] > h[e.bounce]:
                        e.signal = i
                        if l[i] < l[e.low2]:
                            e.flag('low_and_breakout')
                    elif l[i] < l[e.low2]:
                        e.low2 = i
                elif e.bounce != -1:
                    if l[i] < l[e.low1]:
                        e.undercut = e.low2 = i
                        if h[i] > h[e.bounce]:
                            e.flag('bounce_extension_and_undercut')
                    elif h[i] > h[e.bounce]:
                        e.bounce = i
                else:
                    threshold = l[e.low1] + (h[e.peak] - l[e.low1]) * bounce/100
                    deep = l[e.low1] <= h[e.peak] * (1 - fall/100)
                    if l[i] < l[e.low1]:
                        if deep and h[i] > threshold:
                            e.flag('lower_L1_and_rally')
                        e.low1 = i
                    elif deep and h[i] > threshold:
                        e.qualify = e.bounce = i
            on_signal = e is not None and e.signal == i
            if h[i] > ath:
                finish('record', i)
                ath, e = h[i], Episode(i, i)
                t = i
            if e is not None:
                if l[i] < l[t]:
                    t = i
                rec[i], trough[i] = e.peak, t
                normal[i] = not on_signal and e.signal == -1
        finish('sample_end', self.n - 1)
        return episodes, rec, trough, normal

    def blocks(self, i, high, low, seed):
        """Resample historical 21-day OHLC blocks through entry, rebasing at each turn."""
        # A block starts immediately after 'base' and must be fully known at i.
        eligible = self.j[(self.j + BLOCK <= i) & (self.j + BLOCK < self.stop)]
        if not len(eligible):
            return np.nan, 0
        rng = np.random.default_rng(seed)
        level = np.ones(SIMS)
        n = successes = 0
        steps = np.arange(1, BLOCK + 1)
        for _ in range(LIMIT // BLOCK):
            base = rng.choice(eligible, size=len(level))
            bars = base[:, None] + steps
            factor = self.c[base] / level
            up = self.h[bars] > (high * factor)[:, None]
            dn = self.l[bars] < (low * factor)[:, None]
            first = np.argmax(up | dn, axis=1)
            row = np.arange(len(level))
            above, below = up[row, first], dn[row, first]
            successes += np.count_nonzero(above & ~below)
            n += np.count_nonzero(above ^ below)
            alive = ~(above | below)
            if not alive.any():
                break
            level = self.c[base[alive] + BLOCK] / factor[alive]
        return (successes/n if n else np.nan), n

    def turns(self, start, end):
        """Split even multi-year windows at every last local close of the year."""
        if end <= start or self.index[start].year == self.index[end].year:
            return
        assert end < self.stop[start]
        times = self.index[start:end+1]
        boundaries = np.flatnonzero(times.year[1:] > times.year[:-1]) + start
        # Retain a zero first leg if entry itself is the calendar year's last close.
        cuts = [start, *boundaries, end]
        for a, b in zip(cuts, cuts[1:]):
            yield dict(leg_from=self.day(a), leg_to=self.day(b), sessions=b-a,
                       leg_pct=100*(self.c[b]/self.c[a]-1), start_close=self.c[a], end_close=self.c[b])


class Controls:
    """Projected first-passage C and own-record D, plus direct distance calipers E."""

    def __init__(self, s, rec, trough, normal, scope):
        self.s = s
        self.record = rec
        self.starts = j = s.j[normal & scope]
        self.all_starts = u = s.j[(rec >= 0) & scope]
        self.all_up = s.h[rec[u]] / s.c[u] - 1
        self.all_above = s.c[u] / s.l[trough[u]] - 1
        self.all_d, self.all_end = s.races(u, s.h[rec[u]], s.l[trough[u]])
        self.top = s.h[rec[j]]
        self.bottom = s.l[trough[j]]
        self.admissible = ((self.bottom <= self.top * .90) & (self.top > s.c[j]) &
                           (self.bottom <= s.c[j]))
        self.above = s.c[j] / self.bottom - 1
        self.up = self.top / s.c[j] - 1
        self.d, self.end = s.races(j, self.top, self.bottom)

    def estimate(self, i, high, low, seed, sim=True):
        """Full-sample empirical frequencies and estimates using only prior resolved paths."""
        s, j = self.s, self.starts
        x = s.c[i]
        a, b = np.log(x/low), np.log(high/x)
        gamma = 2 * s.mu[i] / s.var[i] if s.var[i] > 0 else np.nan
        p0 = a/(a+b)
        p1 = (p0 if abs(gamma) < 1e-10 else
              np.expm1(-gamma*a)/np.expm1(-gamma*(a+b)))
        out = dict(p_A=p0, p_B=p1, drift_log_daily=s.mu[i], vol_log_daily=np.sqrt(s.var[i]))
        c, c_end = s.races(j, s.c[j]*(high/x), s.c[j]*(low/x))
        self.projected = c
        dmask = self.admissible & (np.abs(self.above - (x/low-1)) <= .02)
        emask = (np.abs(self.above - (x/low-1)) <= .02) & (np.abs(self.up - (high/x-1)) <= .02)
        # Direct two-distance cross-check including all pattern dates. Strictly descriptive.
        amask = ((np.abs(self.all_above - (x/low-1)) <= .02) &
                 (np.abs(self.all_up - (high/x-1)) <= .02) & np.isfinite(self.all_d))
        out['n_E_all_dates'] = int(amask.sum())
        out['p_E_all_dates'] = self.all_d[amask].mean() if amask.any() else np.nan
        for label, r, ends, mask in [('C', c, c_end, np.ones(len(j), bool)),
                                     ('D', self.d, self.end, dmask),
                                     ('E', self.d, self.end, emask)]:
            for suffix, filt in [('', mask), ('_asof', mask & (ends <= i) & (j < i))]:
                valid = filt & np.isfinite(r)
                n = int(valid.sum())
                out['n_' + label + suffix] = n
                out['p_' + label + suffix] = r[valid].mean() if n else np.nan
                if not suffix:
                    out['unresolved_' + label] = int(filt.sum() - n)
                if label == 'D':
                    keys, inv = np.unique(self.record[j[valid]], return_inverse=True)
                    out['cycles_D' + suffix] = len(keys)
                    out['p_D_equal_cycle' + suffix] = (np.mean(np.bincount(inv, weights=r[valid])
                                                                / np.bincount(inv)) if n else np.nan)
                    others = valid & (self.record[j] != self.record[i])
                    out['n_D_other_cycles' + suffix] = int(others.sum())
                    out['p_D_other_cycles' + suffix] = r[others].mean() if others.any() else np.nan
            # Fixed 63-session clock. An unfinished race counts as no high by 63.
            # All rows need a full window; ambiguous dual breaches stay unknown.
            for suffix, cutoff in [('', s.n-1), ('_asof', i)]:
                complete = (mask & (j+63 < s.stop[j]) & (j+63 <= cutoff) &
                            ((ends > j+63) | np.isfinite(r)))
                out['n_63_' + label + suffix] = int(complete.sum())
                won = (r == 1) & (ends <= j+63)
                out['p_63_' + label + suffix] = won[complete].mean() if complete.any() else np.nan
        if sim:
            out['p_block'], out['n_block'] = s.blocks(i, high/x, low/x, seed)
        return out, j[dmask]


def tail(ps, k):
    """Poisson-binomial right tail. Do not fill an unmatched observation."""
    if not len(ps) or not np.isfinite(ps).all():
        return np.nan
    mass = np.ones(1)
    for p in ps:
        mass = np.convolve(mass, [1 - p, p])
    return mass[k:].sum()
