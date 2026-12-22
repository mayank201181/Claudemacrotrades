"""Is a premium-implied FX mark good enough to rank or quote? (22 Dec 2026, owner's ask)

USDJPY 1Y read 4.94% from four prints beside a 10.10% 6M and an 8.1% pooled 1Y, was ranked "0.8 percentile" in the
Vol brief and reached both Takeaways. A mark from a handful of prints, or one its own curve contradicts, is not an extreme.
"""
from __future__ import annotations

from datetime import date

from .dtcc import SOURCE as DTCC_FX_SOURCE

MIN_PRINTS = 5
# Outside this band around the median of the adjacent tenors the mark is off its own curve.
OUTLIER_LO, OUTLIER_HI = 0.6, 1.67
# Total variance (vol squared x time) cannot fall as expiry lengthens. Allow 10% for noise and timing.
ARBITRAGE_SLACK = 0.90
NEAR_DAYS = 7


def _near(asset, tenor):
    """(tenor, iv) of the adjacent tenors whose marks are within a week of this one."""
    keys = sorted(int(t) for t in asset["tenors"])
    if tenor not in keys:
        return []
    i = keys.index(tenor)
    mine = asset["tenors"][str(tenor)]["current"].get("iv_date")
    out = []
    for t in keys[max(0, i - 1):i] + keys[i + 1:i + 2]:
        cur = asset["tenors"][str(t)]["current"]
        iv, when = cur.get("iv"), cur.get("iv_date")
        if iv and iv > 0 and when and mine and abs((date.fromisoformat(when) - date.fromisoformat(mine)).days) <= NEAR_DAYS:
            out.append((t, float(iv)))
    return out


def term_outlier(asset, tenor, value):
    near = sorted(iv for _, iv in _near(asset, tenor))
    if not near:
        return False
    mid = near[len(near) // 2] if len(near) % 2 else (near[0] + near[1]) / 2
    return not (OUTLIER_LO * mid <= value <= OUTLIER_HI * mid)


def problem(asset, tenor):
    """None when the current mark may be ranked, else the reason in words. Listed-index vols always pass."""
    tenor = int(tenor)
    d = asset["tenors"][str(tenor)]
    cur = d["current"]
    value = cur.get("iv")
    provider = cur.get("iv_source") or (d.get("iv_info") or {}).get("provider")
    if value is None or provider != DTCC_FX_SOURCE:
        return None
    if cur.get("iv_n") is not None and cur["iv_n"] < MIN_PRINTS:
        return f"thin: {cur['iv_n']} prints"
    # Inverted at spot because no forward printed nearby, the carry goes into the vol: with USDJPY forwards 3.1% a year
    # below spot, 1M read 5.12 against 6.2 from put-call parity, and 1Y 4.94 against 8.1.
    info = d.get("iv_info") or {}
    if info.get("n_forward") is not None and 2 * info["n_forward"] <= (info.get("n") or 0):
        return "priced off spot, no forward"
    if term_outlier(asset, tenor, value):
        return "off its own curve"
    for t, iv in _near(asset, tenor):
        short, long = ((value, tenor), (iv, t)) if tenor < t else ((iv, t), (value, tenor))
        if long[0] ** 2 * long[1] < ARBITRAGE_SLACK * short[0] ** 2 * short[1]:
            return f"conflicts with the {t}-session mark"
    return None
