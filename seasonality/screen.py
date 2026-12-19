"""Whole-year seasonal screen for the story study (owner's ask 19 Dec 2026).

For every series and every calendar day, the move from the close on or before that day to H sessions later
(H = 3/5/10/20) is taken in each of the last L completed years (L = 3/5/10/20, all required). A combination
passes the owner's bars (his 19 Dec 2026 message, 16 variations) when the share of years moving the same way is:
    3 years: 100% (3/3)     5 years: 80% (4/5)     10 years: 80% (8/10)     20 years: 80% (16/20)
Passing days next to each other (gap of two calendar days or less) in one series and one direction are merged into
an episode. Each episode keeps its best day (lowest chance against the series' own drift), every combination that
passed anywhere in it, and the per-year moves at the best day. These are the candidates whose reason (exporter
flows, fiscal year-end, dividends, index rebalances, ...) Gemini looks up on the web.

Honesty: on a fair coin 25% of 3Y tests, 37.5% of 5Y, 10.9% of 10Y and 1.2% of 20Y tests clear these bars by
luck, and the screen runs ~5,800 tests per series. So every episode also carries:
- base: share of ALL H-session windows in the same years that moved the same way (trend, not season),
- p_drift: chance of at least this many same-way years if each year were a draw at that base rate,
- p_coin: the same at 50%.
Rank and read by p_drift; an episode whose base is already near its hit rate is drift, not a seasonal.
Only moves, hit counts and dates are published, never a price level.
"""
from __future__ import annotations

from datetime import date, timedelta
from math import comb

import numpy as np

from .core import Series

H = (3, 5, 10, 20)
L = (3, 5, 10, 20)
BAR = {3: 1.00, 5: 0.80, 10: 0.80, 20: 0.80}
GAP = 2           # calendar days that may separate two passing days inside one episode
MAX_YEARS = 21    # anchor year plus 20 prior


def _tail(k, n, p):
    """P(X >= k) for X ~ Binomial(n, p)."""
    return float(sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1)))


def coin_luck():
    """Chance per single test that a fair coin clears each bar in either direction."""
    out = {}
    for n in L:
        k = int(np.ceil(BAR[n] * n - 1e-9))
        out[n] = round(min(1.0, 2 * _tail(k, n, 0.5)), 4)
    return out


def _days():
    """Every calendar day of a non-leap year as (month, day)."""
    d, out = date(2001, 1, 1), []
    while d.year == 2001:
        out.append((d.month, d.day))
        d += timedelta(days=1)
    return out


DAYS = _days()


def _safe(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return date(y, m, 28)


def screen_series(s: Series, asof: date, offsets=None):
    """Return (tests, passing rows) for one series. offsets (placebo only): a random day shift per year, which keeps
    the series' trend, volatility and clustering but breaks the calendar alignment across years."""
    years = [asof.year - j for j in range(MAX_YEARS)]          # most recent first
    nd, ny = len(DAYS), len(years)
    off = offsets if offsets is not None else [0] * ny
    targets = [_safe(y, m, d) + timedelta(days=int(o)) for y, o in zip(years, off) for (m, d) in DAYS]
    sd = s.d
    tests, passing = 0, []   # passing rows: (day index, h, n, sign, k, med, base, years_used, moves)
    for h in H:
        W = s.windows(targets, h).reshape(ny, nd)                # [year, day]
        # All H-session moves by entry year, for the drift base rate.
        if s.n > h:
            allm = s.mover(s.c[:-h], s.c[h:])
            ent_year = sd[:-h].astype("datetime64[Y]").astype(int) + 1970
        else:
            continue
        up_y = {y: int(np.sum((ent_year == y) & (allm > 0))) for y in years}
        dn_y = {y: int(np.sum((ent_year == y) & (allm < 0))) for y in years}
        tot_y = {y: int(np.sum((ent_year == y) & np.isfinite(allm))) for y in years}
        fin = np.isfinite(W)
        for di in range(nd):
            col = W[:, di]
            # Anchor = the most recent completed occurrence, this year or last year only.
            a = 0 if fin[0, di] else (1 if fin[1, di] else None)
            if a is None:
                continue
            for n in L:
                block = col[a:a + n]
                if block.size < n or not np.all(np.isfinite(block)):
                    continue
                tests += 1
                up, dn = int(np.sum(block > 0)), int(np.sum(block < 0))
                k, sign = (up, 1) if up >= dn else (dn, -1)
                if k / n < BAR[n] - 1e-9:
                    continue
                ys = years[a:a + n]
                same = sum((up_y if sign > 0 else dn_y)[y] for y in ys)
                tot = sum(tot_y[y] for y in ys)
                base = same / tot if tot else 0.5
                passing.append((di, h, n, sign, k, float(np.median(block)), base, ys, block))
    return tests, passing


def episodes(s: Series, meta, passing):
    out = []
    for sign in (1, -1):
        rows = sorted((r for r in passing if r[3] == sign), key=lambda r: r[0])
        if not rows:
            continue
        groups, cur, last = [], [], None
        for r in rows:
            if last is not None and r[0] - last > GAP:
                groups.append(cur)
                cur = []
            cur.append(r)
            last = r[0]
        groups.append(cur)
        # A window that runs over New Year is one window (late December joins early January).
        nd = len(DAYS)
        if len(groups) > 1 and groups[0][0][0] + nd - groups[-1][-1][0] <= GAP:
            groups[-1] = groups[-1] + groups.pop(0)
        for g in groups:
            scored = []
            for (di, h, n, sg, k, med, base, ys, block) in g:
                p_drift = _tail(k, n, min(max(base, 0.01), 0.99))
                scored.append((p_drift, _tail(k, n, 0.5), di, h, n, k, med, base, ys, block))
            scored.sort(key=lambda t: (t[0], -t[4], t[2]))
            p_drift, p_coin, di, h, n, k, med, base, ys, block = scored[0]
            m0, d0 = DAYS[g[0][0]]
            m1, d1 = DAYS[g[-1][0]]
            mb, db = DAYS[di]
            combos = sorted({(r[1], r[2]) for r in g})
            out.append(dict(
                id=f"{meta['id']}|{'UP' if sign > 0 else 'DN'}|{m0:02d}-{d0:02d}",
                series=meta["id"], name=meta.get("name") or meta["id"], group=meta.get("asset_class") or "",
                region=meta.get("region") or "", unit=s.label, dir="UP" if sign > 0 else "DOWN",
                start=f"{m0:02d}-{d0:02d}", end=f"{m1:02d}-{d1:02d}", days=(g[-1][0] - g[0][0]) % nd + 1,
                best=dict(entry=f"{mb:02d}-{db:02d}", h=h, years=n, hit=k, med=round(med, 3),
                          base=round(base, 3), p_drift=round(p_drift, 5), p_coin=round(p_coin, 5),
                          first_year=int(ys[-1]), last_year=int(ys[0]),
                          moves=[None if not np.isfinite(x) else round(float(x), 3) for x in block]),
                combos=[[hh, nn] for hh, nn in combos], n_pass=len(g)))
    return out


def run(items, asof: date, seed=19):
    """items: list of (meta, Series). Returns the screen document.

    A placebo pass repeats the screen with each year's calendar shifted by a random 30-330 days. Its episodes are
    pure luck plus drift. For each real episode, false_share = placebo episodes at or below its p_drift divided by
    real episodes at or below it (an estimate of the share of look-alikes that are luck at that strength)."""
    rng = np.random.default_rng(seed)
    eps, tests, per, placebo = [], 0, {}, []
    for meta, s in items:
        try:
            t, passing = screen_series(s, asof)
            _, fake = screen_series(s, asof, rng.integers(30, 331, MAX_YEARS))
        except Exception:  # noqa: BLE001 - one bad series must not stop the screen
            continue
        tests += t
        e = episodes(s, meta, passing)
        placebo.extend(x["best"]["p_drift"] for x in episodes(s, meta, fake))
        per[meta["id"]] = dict(tests=t, passes=len(passing), episodes=len(e))
        eps.extend(e)
    eps.sort(key=lambda e: (e["best"]["p_drift"], -e["best"]["years"], e["id"]))
    placebo = np.sort(np.array(placebo, dtype=float))
    for i, e in enumerate(eps, 1):
        e["rank"] = i
        fake_n = int(np.searchsorted(placebo, e["best"]["p_drift"], side="right"))
        e["false_share"] = round(min(1.0, fake_n / i), 3)
    luck = coin_luck()
    return dict(version=1, asof=asof.isoformat(), horizons=list(H), lookbacks=list(L),
                bars={str(n): BAR[n] for n in L}, gap_days=GAP, coin_luck_per_test={str(k): v for k, v in luck.items()},
                tests=tests, passes=sum(v["passes"] for v in per.values()), n_episodes=len(eps),
                n_placebo_episodes=int(placebo.size),
                n_series=len(per), episodes=eps)
