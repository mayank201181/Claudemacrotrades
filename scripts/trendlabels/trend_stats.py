"""Trend statistics per asset (owner's ask, 15 Dec 2026, from his work Trend + Momentum screen).

Unit-free history readings computed from the same per-bar states as the TL1 labels (primary = MA20 vs MA100,
short = MA5 vs MA35 with the ATR band). Nothing here is a price level, so it is safe on the public trend-data branch.

Two cases:
- COUNTER (short trend against the primary trend): how deep the close sits against MA20 now (% or bp for rates),
  its percentile among every bar in the history, and what happened in past counter-trend episodes that reached at
  least this depth: did the short trend realign with the primary first, or did the primary trend flip first; and of
  those that realigned, how many held the realignment for 30 sessions.
- ALIGNED (short and primary agree): the gap between MA5 and MA35 in the trend's direction, its percentile among
  past aligned bars in the same direction ("stretch").

Attention is a transparent score for sorting the screen, not a signal:
  6 short trend flipped on the last bar, 5 momentum turned against the short trend, 4 primary flipped,
  3 depth/stretch at or beyond the 95th percentile (2 at the 90th), 2 counter-trend with a realign rate >= 60%
  on at least 10 episodes, plus the absolute MA5-MA35 spread in ATR (capped at 3).
Strength is the absolute MA5-MA35 spread in ATR, signed by the short trend.
"""
from __future__ import annotations

HOLD = 30
MIN_EPISODES = 10


def _pct_rank(values, x):
    if not values:
        return None
    below = sum(v < x for v in values)
    ties = sum(v == x for v in values)
    return round(100 * (below + 0.5 * ties) / len(values))


def _quantile(values, q):
    if not values:
        return None
    s = sorted(values)
    k = min(len(s) - 1, max(0, round(q * (len(s) - 1))))
    return s[k]


def _dev(h, rates):
    if h["ma20"] is None or (not rates and h["ma20"] == 0):
        return None
    return (h["level"] - h["ma20"]) * rates if rates else (h["level"] / h["ma20"] - 1) * 100


def _gap(h, rates):
    if h["ma35"] is None or (not rates and h["ma35"] == 0):
        return None
    return (h["ma5"] - h["ma35"]) * rates if rates else (h["ma5"] / h["ma35"] - 1) * 100


def episodes(hist, rates):
    """Counter-trend episodes: runs of bars where short != primary (both set). For each, the deepest
    depth against the primary reached on each bar so far, and the outcome."""
    out, i, n = [], 0, len(hist)
    while i < n:
        h = hist[i]
        p = h["primary"]
        if not p or h["short"] == p:
            i += 1
            continue
        start, depths = i, []
        while i < n and hist[i]["primary"] == p and hist[i]["short"] != p:
            d = _dev(hist[i], rates)
            depths.append(None if d is None else -d * p)  # positive = against the primary trend
            i += 1
        if i >= n:
            outcome, end = "pending", None
        elif not hist[i]["primary"]:
            # An exact tie ends the episode without either directional outcome.
            outcome, end = "flat", i
        elif hist[i]["primary"] != p:
            outcome, end = "flipped", i
        else:
            outcome, end = "realigned", i
        held = None
        if outcome == "realigned":
            run = 0
            for j in range(end, n):
                if hist[j]["short"] == p and hist[j]["primary"] == p:
                    run += 1
                    if run >= HOLD:
                        break
                else:
                    break
            held = True if run >= HOLD else (None if end + run >= n else False)
        out.append(dict(start=start, end=end, primary=p, depths=depths, outcome=outcome, held=held))
    return out


def stats(hist, cls, changes=()):
    if not hist:
        return None
    # Scale of a level difference: yields in % points -> x100 bp; yield spreads are already in bp (ratio_rows
    # builds them from legs in bp) -> x1; anything else 0 = % change of the level.
    rates = {"rates": 100, "bp": 1}.get(cls, 0)
    unit = "bp" if rates else "%"
    last = hist[-1]
    p, s = last["primary"], last["short"]
    if not p or not s:
        return None  # No directional comparison for a flat or warming-up primary.
    since = hist[0]["date"].isoformat()
    devs = [d for d in (_dev(h, rates) for h in hist) if d is not None]
    res = dict(unit=unit, since=since, n_bars=len(hist))
    pct_flag = None
    if p and s != p:
        cur = _dev(last, rates)
        if cur is None:
            return None
        depth = -cur * p
        eps = [e for e in episodes(hist, rates)[:-1] if any(d is not None and d >= depth for d in e["depths"])]
        done = [e for e in eps if e["outcome"] in ("realigned", "flipped")]
        realigned = [e for e in done if e["outcome"] == "realigned"]
        against = [-d * p for d in devs]  # history of depth in this primary direction's sense
        rank = _pct_rank(devs, cur)
        far = [x for x in against if x > 0]
        pmax = max(range(len(hist)), key=lambda k: (-(_dev(hist[k], rates) or 0) * p))
        res.update(kind="counter", close_vs_ma20=round(cur, 2), pct=rank,
                   p95=round(_quantile(far, .95) or 0, 2), p98=round(_quantile(far, .98) or 0, 2),
                   max=round(-(_dev(hist[pmax], rates) or 0) * p, 2), max_date=hist[pmax]["date"].isoformat(),
                   episodes=len(done), realigned=len(realigned), flipped=len(done) - len(realigned),
                   held=sum(e["held"] is True for e in realigned),
                   held_n=sum(e["held"] is not None for e in realigned),
                   held_pending=sum(e["held"] is None for e in realigned))
        tail = max(rank, 100 - rank) if rank is not None else 0
        pct_flag = tail
    else:
        cur = _gap(last, rates)
        if cur is None:
            return None
        sgn = s or 1
        same = [g * sgn for g in (_gap(h, rates) for h in hist if h["short"] == sgn and h["primary"] == p)
                if g is not None and g * sgn > 0]
        val = cur * sgn
        rank = _pct_rank(same, val)
        # Max over the same population as `same` (Codex P1 on #543): aligned bars, same direction, positive gap.
        pool = [j for j, h in enumerate(hist) if h["short"] == sgn and h["primary"] == p
                and (_gap(h, rates) or 0) * sgn > 0]
        k = max(pool, key=lambda j: _gap(hist[j], rates) * sgn) if pool else None
        res.update(kind="aligned", direction="up" if sgn > 0 else "down", gap=round(val, 2), pct=rank,
                   p90=round(_quantile(same, .90) or 0, 2), p95=round(_quantile(same, .95) or 0, 2),
                   max=None if k is None else round(_gap(hist[k], rates) * sgn, 2),
                   max_date=None if k is None else hist[k]["date"].isoformat(), n=len(same))
        pct_flag = rank or 0
    flipped = any(c.startswith("short trend flipped") for c in changes)
    turned = any(c.startswith("momentum turned") for c in changes)
    prim = any(c.startswith("primary trend") for c in changes)
    spread = abs(last["spread_atr"] or 0)
    att = 6 * flipped + 5 * turned + 4 * prim + (3 if (pct_flag or 0) >= 95 else 2 if (pct_flag or 0) >= 90 else 0)
    if res["kind"] == "counter" and res["episodes"] >= MIN_EPISODES and res["realigned"] / res["episodes"] >= .6:
        att += 2
    att += min(spread, 3)
    res["attention"] = round(att, 1)
    res["strength"] = round(spread * (s or 1), 2)
    return res
