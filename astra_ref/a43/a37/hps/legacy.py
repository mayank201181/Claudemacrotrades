"""May 9 engine and desk-specified extensions.

Dates are session labels. All pandas inputs are ascending daily series. Prices
for yields/curves are levels in percentage points, strike sizes are basis
points. A percent strike is entered as 2 for a 2% move. Hit rates are fractions.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import NormalDist
from typing import Iterable, Literal

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray

Direction = Literal["above", "below"]
MoveType = Literal["percent", "absolute"]
DirectionMap = {"above": 1, "below": -1}
TENORS = (21, 42, 63, 84, 105, 126, 252, 504, 756)
INVERTED_CROSSES = frozenset({
    "CADJPY", "CADCHF", "CHFJPY", "NOKJPY", "SEKJPY", "NOKSEK", "SGDJPY", "SGDCNH",
})


@dataclass(frozen=True)
class Leg:
    asset: str
    direction: Direction
    move: float
    rates: bool = False


@dataclass(frozen=True)
class Calibration:
    move: float
    actual_hr: float
    move_type: MoveType


def compose_quote(first: pd.Series, second: pd.Series, method: str,
                  asset: str = "", *, named_quote: bool = False) -> pd.Series:
    """Join on exact dates and apply the snapshot's ordered operand rule."""
    data = pd.concat([first.rename("l"), second.rename("r")], axis=1, join="inner").dropna()
    left, right = data["l"], data["r"]
    if method == "multiply":
        return left * right
    if method == "spread":
        return left - right
    if method == "divide":
        return right / left if named_quote and asset in INVERTED_CROSSES else left / right
    raise ValueError(f"Unknown composition method {method!r}")


def _ends(prices: ArrayLike, tenor: int) -> tuple[NDArray, NDArray]:
    if not isinstance(tenor, (int, np.integer)) or tenor <= 0:
        raise ValueError("tenor must be a positive number of sessions")
    prices = np.asarray(prices, dtype=float)
    if prices.ndim != 1:
        raise ValueError("prices must be one-dimensional")
    return prices[:-tenor], prices[tenor:]


def _changes(entry: NDArray, expiry: NDArray, rates: bool) -> NDArray:
    # Preserve source operation order at strike boundaries. Raw rate changes are
    # in percentage points, compared with the basis-point strike divided by 100.
    if rates:
        return expiry - entry
    with np.errstate(divide="ignore", invalid="ignore"):
        return (expiry - entry) / np.abs(entry) * 100


def _hits(changes: NDArray, direction: Direction, move: float, rates: bool) -> NDArray:
    if move < 0:
        raise ValueError("move is a nonnegative magnitude; use direction for its sign")
    threshold = move / 100 if rates else move
    return changes * DirectionMap[direction] >= threshold


def hit_rate(prices: ArrayLike, tenor: int, direction: Direction,
             move: float, rates: bool = False) -> float:
    """computeHitRate: zero entry is skipped but stays in the denominator."""
    entry, expiry = _ends(prices, tenor)
    if not len(entry):
        return 0.0
    hits = _hits(_changes(entry, expiry, rates), direction, move, rates)
    return float(np.mean(hits & (entry != 0)))


def best_direction(prices: ArrayLike, tenor: int, rates: bool = False) -> Direction:
    above = hit_rate(prices, tenor, "above", 0.01, rates)
    below = hit_rate(prices, tenor, "below", 0.01, rates)
    return "above" if above >= below else "below"


def calibrate_move(prices: ArrayLike, tenor: int, direction: Direction,
                   target: float, rates: bool = False) -> Calibration:
    """calibrateMoveSize, including midpoint-after-break and display rounding."""
    if not 0 <= target <= 1:
        raise ValueError("target must be in [0,1]")
    entry, expiry = _ends(prices, tenor)
    changes = _changes(entry, expiry, rates)
    nonzero = entry != 0
    kind: MoveType = "absolute" if rates else "percent"

    def rate_at(strike: float) -> float:
        hits = _hits(changes, direction, strike, rates) & nonzero
        return float(np.mean(hits)) if len(entry) else 0.0

    lo, hi = 0.0, 200.0 if rates else 30.0
    near_zero = rate_at(0.01)
    if near_zero <= target:
        return Calibration(0.01, near_zero, kind)
    for _ in range(20):
        mid = (lo + hi) / 2
        rate = rate_at(mid)
        if rate > target:
            lo = mid
        else:
            hi = mid
        if abs(rate - target) < 0.01:
            break
    last = (lo + hi) / 2
    return Calibration(float(np.floor(last * 10 + 0.5) / 10), rate_at(last), kind)


def wilson(hits: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    """Binomial Wilson score limits for the legacy independence assumption."""
    if n < 0 or hits < 0 or hits > n or not 0 < confidence < 1:
        raise ValueError("invalid binomial count or confidence")
    if not n:
        return np.nan, np.nan
    z = NormalDist().inv_cdf((1 + confidence) / 2)
    p = hits / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def pair_windows(anchor: pd.Series, candidate: pd.Series, tenor: int,
                 anchor_leg: Leg, candidate_leg: Leg) -> pd.DataFrame:
    """Intersect date labels FIRST, then shift by T common observations."""
    frame = pd.concat([anchor.rename("a"), candidate.rename("c")],
                      axis=1, join="inner").dropna().sort_index()
    if not frame.index.is_unique:
        raise ValueError("Duplicate session label")
    a0, a1 = _ends(frame["a"], tenor)
    c0, c1 = _ends(frame["c"], tenor)
    valid = (a0 != 0) & (a1 != 0) & (c0 != 0) & (c1 != 0)
    da = _changes(a0, a1, anchor_leg.rates)
    dc = _changes(c0, c1, candidate_leg.rates)
    return pd.DataFrame({
        "expiry": frame.index[tenor:],
        "a": _hits(da, anchor_leg.direction, anchor_leg.move, anchor_leg.rates),
        "c": _hits(dc, candidate_leg.direction, candidate_leg.move, candidate_leg.rates),
        "candidate_move": dc * (100 if candidate_leg.rates else 1),
    }, index=frame.index[:-tenor]).loc[valid]


def _rates(frame: pd.DataFrame) -> dict:
    n = len(frame)
    a, c = int(frame.a.sum()), int(frame.c.sum())
    both = int((frame.a & frame.c).sum())
    ind = c / n if n else 0.0
    cond = both / a if a else 0.0
    moves = frame.loc[frame.a, "candidate_move"]
    q25, q50, q75 = np.quantile(moves, [.25, .5, .75]) if a else [np.nan] * 3
    return {"windows": n, "anchor_hits": a, "candidate_hits": c, "both_hits": both,
            "cond_hr": cond, "individual_hr": ind, "joint_hr": both / n if n else 0.,
            "lift": cond / ind if ind else 0., "ci": wilson(both, a), "green": a >= 30,
            "individual_ci": wilson(c, n), "joint_ci": wilson(both, n),
            "p25": q25, "median": q50, "p75": q75}


def calendar_years(windows: pd.DataFrame) -> dict[int, dict]:
    """Group by START year, including windows whose expiry is in the following year."""
    return {int(k): _rates(v) for k, v in windows.groupby(windows.index.year)}


def classify_regimes(dxy: pd.Series, vix: pd.Series, us10: pd.Series,
                     us2: pd.Series, spx: pd.Series) -> pd.DataFrame:
    """Compute own-calendar SMAs and skip unavailable factors on the session."""
    def above_average(series: pd.Series) -> pd.Series:
        px = series.dropna().sort_index()
        avg = px.rolling(50, min_periods=50).mean()
        return (px > avg).astype("boolean").where(avg.notna())
    slope = 100 * (us10 - us2)
    return pd.concat({
        "dxy": above_average(dxy),
        "vix": pd.Series(np.where(vix < 15, "low", np.where(vix <= 20, "mid", "high")),
                         index=vix.index).where(vix.notna()),
        "rates": pd.Series(np.where(slope < 0, "inverted", np.where(slope <= 50, "flat", "steep")),
                           index=slope.index).where(slope.notna()),
        "spx": above_average(spx),
    }, axis=1).sort_index()


def regime_matches(states: pd.DataFrame, today: pd.Series,
                   *, snapshot_fallback: bool = False) -> pd.Series:
    """Current desk requires three matches; snapshot also permits two of two."""
    available = states.notna() & today.notna()
    count = (states.eq(today, axis=1).fillna(False) & available).sum(axis=1)
    if snapshot_fallback:
        n = available.sum(axis=1)
        return (n >= 2) & (count >= n.clip(upper=3))
    return count >= 3


def _cut(prices: pd.DataFrame, as_of: str | pd.Timestamp,
         years: int, full_from: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    as_of = pd.Timestamp(as_of).normalize()
    # as_of is the analysis date; use completed closes through preceding day.
    end = as_of - pd.Timedelta(days=1)
    start = as_of - pd.DateOffset(years=years) if full_from is None else full_from
    return prices.loc[start:end], end - pd.DateOffset(years=1), end


def dual_period_scan(prices: pd.DataFrame, anchor: Leg, tenor: int, years: int,
                     as_of: str | pd.Timestamp, rate_assets: Iterable[str] = (),
                     *, target: float | None = None,
                     card_min_pp: float = 0., full_from: pd.Timestamp | None = None) -> dict[str, pd.DataFrame]:
    """Both conditional tables and the pooled absolute-divergence card.

    Pass only intended candidate columns. Pass asset classes to the caller for
    class-specific display. Set card_min_pp=15 to match the public UI cutoff.
    Both tables compare recent vs full on the SAME calibration within a row.
    """
    frame, recent_start, _ = _cut(prices, as_of, years, full_from)
    rates = set(rate_assets)
    native = frame[anchor.asset].dropna()
    output: list[list[dict]] = [[], []]
    for table_id, native_subset in enumerate([native, native.loc[recent_start:]]):
        target_rate = hit_rate(native_subset, tenor, anchor.direction, anchor.move,
                               anchor.rates) if target is None else target
        for name in frame.columns:
            if name == anchor.asset:
                continue
            paired = frame[[anchor.asset, name]].dropna()
            if len(paired) < tenor + 50:
                continue
            sample = paired[name] if table_id == 0 else paired[name].loc[recent_start:]
            if table_id == 1 and len(sample) < tenor + 20:
                continue
            is_rate = name in rates
            side = best_direction(sample, tenor, is_rate)
            cal = calibrate_move(sample, tenor, side, target_rate, is_rate)
            windows = pair_windows(paired[anchor.asset], paired[name], tenor, anchor,
                                   Leg(name, side, cal.move, is_rate))
            full = _rates(windows)
            recent = _rates(windows.loc[recent_start:])
            check = full if table_id == 0 else recent
            min_windows, min_hits = (50, 10) if table_id == 0 else (20, 5)
            if check["windows"] < min_windows or check["anchor_hits"] < min_hits:
                continue
            delta = 100 * (recent["cond_hr"] - full["cond_hr"])
            output[table_id].append({
                "candidate": name, "direction": side, "move": cal.move,
                "target_hr": target_rate, "full": full, "recent": recent,
                "years": calendar_years(windows), "divergence_pp": delta,
                "flag": "red" if abs(delta) >= 25 else "amber" if abs(delta) >= 15 else "",
                "rank_hr": check["cond_hr"],
            })
    t1, t2 = [pd.DataFrame(sorted(rows, key=lambda x: -x["rank_hr"])) for rows in output]
    if t1.empty:
        card = t1.copy()
    else:
        eligible = t1.loc[t1["divergence_pp"].abs() >= card_min_pp]
        card = eligible.sort_values("divergence_pp", key=abs, ascending=False,
                                    kind="stable").head(10)
    return {"table1": t1, "table2": t2, "card": card}


def co_mover_scan(prices: pd.DataFrame, anchor: Leg, tenor: int, years: int,
                  as_of: str | pd.Timestamp, rate_assets: Iterable[str] = (),
                  *, regimes: pd.DataFrame, regime_date: str | pd.Timestamp | None = None,
                  snapshot_fallback: bool = False, full_from: pd.Timestamp | None = None,
                  recent_from: pd.Timestamp | None = None, target: float | None = None) -> pd.DataFrame:
    """Rank by historical joint HR under today's regime / unconditional joint HR.

    Supply regime_date to reproduce the snapshot's latest-date rule exactly
    (max latest actual DXY and SPX dates, regardless of SMA availability).
    """
    frame, _, end = _cut(prices, as_of, years, full_from)
    recent_start = pd.Timestamp(as_of).normalize() - pd.DateOffset(years=1)
    if recent_from is not None:
        recent_start = recent_from
    regimes = regimes.loc[:end]
    if regime_date is None:
        identified = regimes.loc[regimes[["dxy", "spx"]].notna().any(axis=1)]
        current = identified.iloc[-1] if len(identified) else pd.Series(index=regimes.columns, dtype="object")
    else:
        date = pd.Timestamp(regime_date)
        if date > end:
            raise ValueError("Future regime observation")
        current = regimes.reindex([date]).iloc[0]
    match = regime_matches(regimes, current, snapshot_fallback=snapshot_fallback)
    rates = set(rate_assets)
    native = frame[anchor.asset].dropna()
    if target is None:
        target = hit_rate(native, tenor, anchor.direction, anchor.move, anchor.rates)
    rows = []
    for name in frame.columns:
        if name == anchor.asset:
            continue
        pair = frame[[anchor.asset, name]].dropna()
        if len(pair) < tenor + 50:
            continue
        is_rate = name in rates
        side = best_direction(pair[name], tenor, is_rate)
        cal = calibrate_move(pair[name], tenor, side, target, is_rate)
        w = pair_windows(pair[anchor.asset], pair[name], tenor, anchor,
                         Leg(name, side, cal.move, is_rate))
        if len(w) < 50:
            continue
        w["match"] = match.reindex(w.index, fill_value=False)
        joint = w["a"] & w["c"]
        subset = joint[w["match"]]
        rec = joint.loc[recent_start:]
        uncond = float(joint.mean())
        reg = float(subset.mean()) if len(subset) > 10 else uncond
        recent = float(rec.mean()) if len(rec) > 20 else uncond
        years_out = {}
        for y, g in w.groupby(w.index.year):
            both = g["a"] & g["c"]
            sub = both[g["match"]]
            years_out[int(y)] = {"windows": len(g), "joint_hr": float(both.mean()),
                                 "anchor_hr": float(g["a"].mean()), "candidate_hr": float(g["c"].mean()),
                                 "regime_windows": len(sub), "regime_joint_hr": float(sub.mean()) if len(sub) else 0.}
        rows.append({"candidate": name, "direction": side, "move": cal.move,
                     "individual_hr": cal.actual_hr, "target_hr": target, "joint_hr": uncond,
                     "regime_hr": reg, "recent_hr": recent, "regime_lift": reg / uncond if uncond else 1.,
                     "recent_lift": recent / uncond if uncond else 1., "windows": len(w),
                     "regime_windows": len(subset), "recent_windows": len(rec), "years": years_out,
                     "joint_ci": wilson(int(joint.sum()), len(w)), "green": len(w) >= 30,
                     "regime_fallback": len(subset) <= 10, "recent_fallback": len(rec) <= 20})
    return pd.DataFrame(sorted(rows, key=lambda x: -x["regime_lift"]))
