"""Fast correlation shifts: daily-return correlation over the last 20 sessions vs the 250 sessions before them.

His ask (3 Dec 2026): "250-day versus 20-day to make it faster". The recent 20 sessions are excluded from the
base so the two windows are disjoint and a Fisher z test applies. Derived statistics only; no prices or returns.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

from . import evolving

RECENT, BASE, TOP = 20, 250, 50
STALE_DAYS = 10


def _window_corr(prefix, lo, hi):
    n = hi - lo
    x, y, xx, yy, xy = prefix[hi] - prefix[lo]
    den = math.sqrt(max(0.0, n * xx - x * x) * max(0.0, n * yy - y * y))
    return (max(-1.0, min(1.0, (n * xy - x * y) / den)) if den > 0 and n >= 3 else None), int(n)


def _p_two_sided(z):
    return math.erfc(abs(z) / math.sqrt(2))


def build(mechanical):
    """Rank pairs by |rho_20 - rho_250| after evolving.build has filled evolving.CTX."""
    books, endday = evolving.CTX["assets"], evolving.CTX["endday"]
    rows = []
    for a, b in itertools.combinations(sorted(books), 2):
        left, right = books[a], books[b]
        days, ia, ib = np.intersect1d(left[0], right[0], assume_unique=True, return_indices=True)
        if len(days) < RECENT + BASE + 5:
            continue
        start, end, prefix = evolving._corr_series(days, left[1][ia], right[1][ib], left[5][ia], right[5][ib],
                                                   left[2], right[2], ia, ib)
        n = len(end)
        if n < RECENT + BASE or endday - int(end[-1]) > STALE_DAYS:
            continue
        r20, n20 = _window_corr(prefix, n - RECENT, n)
        r250, n250 = _window_corr(prefix, n - RECENT - BASE, n - RECENT)
        if r20 is None or r250 is None:
            continue
        z = (math.atanh(max(-.999999, min(.999999, r20))) - math.atanh(max(-.999999, min(.999999, r250)))) \
            / math.sqrt(1 / (n20 - 3) + 1 / (n250 - 3))
        p = _p_two_sided(z)
        rows.append(dict(a=a, b=b, r250=round(r250, 4), r20=round(r20, 4), delta=round(r20 - r250, 4),
                         p=round(p, 6), sig=bool(p < 0.05), n20=n20, n250=n250,
                         end=evolving.scanner._iso(int(end[-1])), related=bool(mechanical.get(a + "__" + b))))
    rows.sort(key=lambda r: (-abs(r["delta"]), r["a"], r["b"]))
    unrelated = [r for r in rows if not r["related"]]
    return dict(v=1, as_of=evolving.CTX["as_of"], recent=RECENT, base=BASE, pairs=len(rows),
                significant=sum(r["sig"] for r in unrelated),
                unrelated=unrelated[:TOP], all=rows[:TOP])
