"""Report 035 check (owner's ask 19 Dec 2026): does a strong two-day rebound off an S&P 500 low of 10%+ tell us whether
the low is final, and does knowing that make money?

Milton Berg's Report 035 (18 Dec 2026) lists 15 NDR conditions of the form "S&P 500 down 11%, low held two days, big
day-2 gain" whose few precedents (1 to 11 each) were followed by lower lows, and reads the 15-17 Dec rebound as not yet
a high-probability low. This module tests the general claim on every decline since 1928, not only the matching dates:

- reaction low: an S&P 500 close at least 10% below its 250-session high close that is the lowest close since that high,
  followed by two closes above it; the event day is the second of those ("day 2"). Only the first such low in each
  decline counts (a decline is identified by the date of its 250-session high).
- retest low: a close that is the lowest of 20 sessions, held for two days, within 3% of the lowest close of the same
  decline set 10 to 80 sessions earlier (that earlier low itself 10%+ below the high); one per 20 sessions.
- thrust: the S&P 500 rose 2.5% or more from the low close to the day-2 close.
Outcomes are measured from the day-2 close. 1950 to last year is the main sample; 1928-1949 is a holdout the rule was
not looked at on. All returns are price only."""
import numpy as np, pandas as pd

DD, HOLD, THRUST, H = 0.10, 2, 0.025, 250


def _events(c):
    a = c.values; n = len(a)
    hi = c.rolling(250, min_periods=1).max().values
    lo20 = c.rolling(20, min_periods=1).min().values
    first, retest, seen, last_rt = [], [], set(), -99
    for t in range(HOLD + 1, n):
        L = t - HOLD
        if (a[L + 1:t + 1] <= a[L]).any() or a[L] / hi[L] - 1 > -0.08:
            continue
        ep = int(np.where(a[:L + 1] == hi[L])[0][-1])
        if a[L] / hi[L] - 1 <= -DD and a[L] <= a[ep:L + 1].min() + 1e-9 and ep not in seen:
            seen.add(ep); first.append((t, ep))
        if a[L] <= lo20[L] + 1e-9 and L - ep >= 12 and t - last_rt >= 20:
            seg = a[ep:L - 9]
            p = ep + int(seg.argmin())
            if a[p] / hi[L] - 1 <= -DD and L - p <= 80 and abs(a[L] / a[p] - 1) <= 0.03:
                retest.append((t, p)); last_rt = t
    return first, retest


def _outcome(a, t, prior_low):
    n = len(a)
    f = lambda h: a[t + h] / a[t] - 1 if t + h < n else np.nan
    w = a[t + 1:t + H + 1]
    full = len(w) == H
    return {'g2': a[t] / a[t - HOLD] - 1, 'f60': f(60), 'f250': f(H),
            'worst': (w.min() / a[t] - 1) if full else np.nan,
            'broken': float((w < prior_low).any()) if full else np.nan}


def _ladder(a, t, k=0.05):
    """Buy at the day-2 close vs a resting order k below it (filled at the first close through it within 120 sessions,
    else bought at session 120); both held to session 250."""
    now = a[t + H] / a[t] - 1
    hit = np.where(a[t + 1:t + 121] <= a[t] * (1 - k))[0]
    px = a[t + 1 + hit[0]] if len(hit) else a[t + 120]
    return now, a[t + H] / px - 1, bool(len(hit))


def _summ(rows, label):
    d = pd.DataFrame(rows)
    if d.empty:
        return {'set': label, 'n': 0}
    full = d.dropna(subset=['f250'])
    med = lambda s: float(s.median()) if len(s.dropna()) else None
    return {'set': label, 'n': int(len(d)), 'f60': med(d.f60), 'f250': med(full.f250),
            'hit250': float((full.f250 > 0).mean()) if len(full) else None, 'worst': med(full.worst),
            'broken': float(full.broken.mean()) if len(full) else None}


def study(close):
    c = close.dropna().astype(float)
    a = c.values; idx = c.index; n = len(a)
    first, retest = _events(c)
    cutoff = idx[-1] - pd.Timedelta(days=365)
    periods = {'1950-last year': (pd.Timestamp('1950-01-01'), cutoff), '1928-1949 (holdout)': (pd.Timestamp('1928-01-01'), pd.Timestamp('1949-12-31'))}
    tables = []
    for kind, evs in (('First 10%+ low of the decline', first), ('Retest of the decline low (within 3%)', retest)):
        for pname, (s, e) in periods.items():
            rows = [{'date': idx[t], **_outcome(a, t, min(a[t - HOLD], a[p]))} for t, p in evs if s <= idx[t] <= e]
            th = [r for r in rows if r['g2'] >= THRUST]; no = [r for r in rows if r['g2'] < THRUST]
            tables.append({'kind': kind, 'period': pname, 'rows': [_summ(rows, 'all'), _summ(th, f'rebound {THRUST:.1%}+ by day 2'), _summ(no, 'smaller rebound')]})
    ladder = []
    for pname, (s, e) in periods.items():
        L = [_ladder(a, t) for t, _ in first if s <= idx[t] <= e and t + H < n]
        if L:
            L = np.array(L, dtype=float)
            ladder.append({'period': pname, 'n': int(len(L)), 'now': float(np.median(L[:, 0])), 'wait5': float(np.median(L[:, 1])),
                           'now_mean': float(L[:, 0].mean()), 'wait5_mean': float(L[:, 1].mean()), 'fill': float(L[:, 2].mean())})
    # The latest event (within 10 sessions) and how it is classified
    latest = None
    cand = [(t, p, 'first') for t, p in first] + [(t, p, 'retest') for t, p in retest]
    cand = [x for x in cand if x[0] >= n - 10]
    if cand:
        t, p, k = max(cand, key=lambda x: (x[0], x[2] == 'retest'))
        hi = c.rolling(250, min_periods=1).max().values
        latest = {'day2': str(idx[t].date()), 'low_date': str(idx[t - HOLD].date()), 'low': float(a[t - HOLD]),
                  'dd': float(a[t - HOLD] / hi[t - HOLD] - 1), 'g2': float(a[t] / a[t - HOLD] - 1), 'kind': k,
                  'prior_low_date': str(idx[p].date()) if k == 'retest' else None, 'prior_low': float(a[p]) if k == 'retest' else None,
                  'since': float(a[-1] / a[t] - 1)}
    return {'latest': latest, 'tables': tables, 'ladder': ladder, 'thrust': THRUST, 'dd': DD}
