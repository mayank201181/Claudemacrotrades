"""Compute the directional co-movement monitor from date/close series.

CLI input files need no aligned trading calendar and may include high and low.
No forward filling, interpolation or provider switching occurs in this module.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

if __package__:
    from .series import read_series
else:
    from series import read_series


MONTHS = (1, 2, 3, 6)
SESSIONS_PER_MONTH = 21
MIN_DAILY_CHANGES = 180
VOL_CALENDAR_DAYS = 365
MIN_HIST = 252
MAX_DATE_LAG = 7
MIN_COVERAGE = 0.65
NEIGHBORS = 20
FLAT_Z = 0.25
SEED = 20261202
STUDY_START = np.datetime64("2005-01-01", "D").astype(int)
ANCHORS = (("USDCNH", "up"), ("USDCNH", "down"), ("USDINR", "up"),
           ("USDKRW", "up"), ("AUDUSD", "down"), ("USDJPY", "down"),
           ("EURUSD", "up"), ("XAUUSD", "up"))
QUADS = ("uu", "ud", "du", "dd")
HITS = tuple(f"hit{band}_{q}_pct" for band in ("05", "10") for q in QUADS)
PAIR_FIELDS = ("a", "b", "months", "start", "end", "age_days", "status", "move_a",
               "move_b", "z_a", "z_b", "quadrant", "n", "first_end", "last_end",
               *(f"{q}_pct" for q in QUADS), "zero_pct", *HITS, "rarity_pct")
BEST_FIELDS = ("anchor", "anchor_direction", "rank", "partner", "partner_direction",
               "n_full", "hits_full", "joint_full_pct", "independent_full_pct",
               "gain_full_pp", "n_3y", "hits_3y", "joint_3y_pct", "independent_3y_pct",
               "gain_3y_pp", "anchor_full_pct", "partner_full_pct", "anchor_3y_pct",
               "partner_3y_pct", "full_first_end", "full_last_end", "recent_first_end",
               "recent_last_end", "pair_end", "age_days", "shared_fx_currency")
UNUSUAL_FIELDS = ("rank", "a", "b", "months", "end", "age_days", "rarity_pct",
                  "rarity_1m_pct", "rarity_3m_pct", "move_a", "unit_a", "move_b",
                  "unit_b", "z_a", "z_b", "n", "reading")
FX_CCY = set("AUD BRL CAD CHF CNH CNY DKK EUR GBP HKD HUF IDR ILS INR JPY KRW MXN NOK NZD PHP PLN RON RUB SEK SGD THB TRY TWD USD ZAR CZK MYR".split())


def iso(day):
    return str(np.datetime64(int(day), "D"))


def rounded(value):
    return round(float(value), 6) if np.isfinite(value) else None


def rate(count, denominator):
    return rounded(100.0 * count / denominator) if denominator else None


@dataclass
class Series:
    symbol: str
    name: str
    unit: str
    dates: np.ndarray
    price: np.ndarray
    sigma: np.ndarray
    invalid_cum: np.ndarray
    segments: np.ndarray | None = None


def load_series(raw_dir, row, as_of, observed=None):
    symbol = row["symbol"]
    path = raw_dir / (symbol + ".csv")
    if not path.is_file():
        return None
    price = read_series(raw_dir, symbol).loc[:as_of] if observed is None else observed
    if price.empty:
        return None
    is_yield = row["unit"].lower().strip() in {"bp", "bps", "yield"}
    good = np.ones(len(price), dtype=bool) if is_yield else (price.to_numpy() > 0)
    dates = price.index.to_numpy("datetime64[D]").astype(int)
    changes = 100 * (price.diff() if is_yield else price.pct_change(fill_method=None))
    usable_change = good & np.r_[False, good[:-1]] & np.r_[False, np.diff(dates) <= MAX_DATE_LAG]
    breaks = row.get("coverage_breaks",[])
    segments = np.searchsorted(breaks,dates,side="right") if breaks else None
    if segments is None:
        sigma = changes.where(usable_change).rolling(f"{VOL_CALENDAR_DAYS}D",
                      min_periods=MIN_DAILY_CHANGES).std(ddof=1).to_numpy()
    else:
        usable_change &= np.r_[False,segments[1:]==segments[:-1]]
        sigma = changes.where(usable_change).groupby(segments).transform(
            lambda x:x.rolling(f"{VOL_CALENDAR_DAYS}D",min_periods=MIN_DAILY_CHANGES).std(ddof=1)).to_numpy()
    return Series(symbol, row.get("name") or symbol, "bp" if is_yield else "%",
                  dates, price.to_numpy(), sigma, np.r_[0, np.cumsum(~good)],segments)


def get_window(series, starts, ends, months):
    p0, p1 = series.price[starts], series.price[ends]
    with np.errstate(divide="ignore", invalid="ignore"):
        move = (p1 - p0) * 100 if series.unit == "bp" else (p1 / p0 - 1) * 100
        z = move / (series.sigma[starts] * math.sqrt(SESSIONS_PER_MONTH * months))
    enough = ends - starts >= MIN_COVERAGE * SESSIONS_PER_MONTH * months
    positive = series.invalid_cum[ends + 1] == series.invalid_cum[starts]
    valid = enough & positive & np.isfinite(z) & (series.sigma[starts] > 0)
    if series.segments is not None:
        valid &= series.segments[starts]==series.segments[ends]
    return move, z, valid


def calendar_targets(first_day, last_day):
    calendar = pd.date_range(iso(first_day), iso(last_day))
    return {m: (calendar - pd.DateOffset(months=m)).to_numpy("datetime64[D]").astype(int)
            for m in MONTHS}


def dense_rarity(za, zb):
    """Raw Euclidean kNN distance in signed volatility units, empirically calibrated."""
    ref = np.column_stack((za[:-1], zb[:-1]))
    tree = cKDTree(ref)
    # The extra neighbor removes each point itself. This also handles tied points.
    historic = tree.query(ref, k=[NEIGHBORS + 1])[0][:, 0]
    current = tree.query([[za[-1], zb[-1]]], k=[NEIGHBORS])[0][0, 0]
    below = np.count_nonzero(historic < current)
    equal = np.count_nonzero(historic == current)
    return rounded(100.0 * (below + equal / 2.0) / len(historic))


def direction(value):
    return "U" if value > 0 else "D" if value < 0 else "F"


def fx_overlap(a, b):
    def currencies(x):
        return {x[:3], x[3:]} if len(x) == 6 and {x[:3], x[3:]} <= FX_CCY else set()
    return "/".join(sorted(currencies(a) & currencies(b)))


def joint_counts(a, b):
    return [np.count_nonzero(x & y) for x in a for y in b]


def anchor_candidate(a, b, anchor_dir, za, zb, dates, recent_start, pair):
    sign = 1 if anchor_dir == "up" else -1
    anchor = sign * za >= 1
    pos, neg = zb >= 1, zb <= -1
    choose_up = (anchor & pos).sum() >= (anchor & neg).sum()
    partner = pos if choose_up else neg
    joint = anchor & partner
    n = len(dates)
    i = int(dates.searchsorted(recent_start))
    nr = n - i
    hits = int(joint.sum())
    hits_r = int(joint[i:].sum())
    pa, pb = anchor.mean(), partner.mean()
    pe = 100 * pa * pb
    a_r, b_r = int(anchor[i:].sum()), int(partner[i:].sum())
    pe_r = 100 * a_r * b_r / (nr * nr) if nr else np.nan
    return dict(anchor=a, anchor_direction=anchor_dir, partner=b,
                partner_direction="up" if choose_up else "down", n_full=n, hits_full=hits,
                joint_full_pct=rate(hits, n), independent_full_pct=rounded(pe),
                gain_full_pp=rounded(100 * hits/n - pe), n_3y=nr, hits_3y=hits_r,
                joint_3y_pct=rate(hits_r, nr), independent_3y_pct=rounded(pe_r),
                gain_3y_pp=rounded(100 * hits_r/nr - pe_r) if nr else None,
                anchor_full_pct=rounded(100*pa), partner_full_pct=rounded(100*pb),
                anchor_3y_pct=rate(a_r, nr), partner_3y_pct=rate(b_r, nr),
                full_first_end=iso(dates[0]), full_last_end=iso(dates[-1]),
                recent_first_end=iso(dates[i]) if nr else None,
                recent_last_end=iso(dates[-1]) if nr else None,
                pair_end=pair["end"], age_days=pair["age_days"], shared_fx_currency=fx_overlap(a, b))


def reverse_pair(row):
    rev = row.copy()
    rev["a"], rev["b"] = row["b"], row["a"]
    rev["move_a"], rev["move_b"] = row["move_b"], row["move_a"]
    rev["z_a"], rev["z_b"] = row["z_b"], row["z_a"]
    if row.get("quadrant"):
        rev["quadrant"] = row["quadrant"][::-1]
    for prefix in ("", "hit05_", "hit10_"):
        up_down, down_up = prefix + "ud_pct", prefix + "du_pct"
        rev[up_down], rev[down_up] = row.get(down_up), row.get(up_down)
    return rev


def describe(symbol, move, unit, z):
    magnitude = f"{abs(move):.2f}{unit}" if unit == "%" else f"{abs(move):.1f} bp"
    if z == 0:
        return f"{symbol} was unchanged"
    if abs(z) <= FLAT_Z:
        return f"{symbol} was nearly flat ({move:+.2f}{' bp' if unit == 'bp' else '%'})"
    return f"{symbol} {'rose' if move > 0 else 'fell'} {magnitude}"


def analyze_pair(left, right, as_of_day, recent_start, targets, first_day):
    shared, li, ri = np.intersect1d(left.dates, right.dates, assume_unique=True,
                                    return_indices=True)
    pair_rows, candidate_rows, eligible = [], [], []
    for m in MONTHS:
        target = targets[m][shared - first_day]
        s = np.maximum(shared.searchsorted(target, side="right") - 1, 0)
        if len(s):
            s_date = shared[s]
            start_ok = (s_date <= target) & (target - s_date <= MAX_DATE_LAG) & (s_date >= STUDY_START)
            ma, za, va = get_window(left, li[s], li, m)
            mb, zb, vb = get_window(right, ri[s], ri, m)
            valid = va & vb & start_ok
        else:
            valid = np.zeros(0, dtype=bool)
        n = max(0, int(valid.sum()) - 1)
        row = dict.fromkeys(PAIR_FIELDS)
        row.update(a=left.symbol, b=right.symbol, months=m, n=n, status="no_valid_window")
        if valid.any():
            ma, za, mb, zb, dates = (x[valid] for x in (ma, za, mb, zb, shared))
            age = int(as_of_day - dates[-1])
            row.update(start=iso(s_date[valid][-1]), end=iso(dates[-1]), age_days=age,
                       move_a=rounded(ma[-1]), move_b=rounded(mb[-1]), z_a=rounded(za[-1]),
                       z_b=rounded(zb[-1]), quadrant=direction(ma[-1]) + direction(mb[-1]),
                       first_end=iso(dates[0]) if n else None, last_end=iso(dates[-2]) if n else None,
                       status="insufficient_history" if n < MIN_HIST else
                              "stale" if age > MAX_DATE_LAG else "current")
            if n >= MIN_HIST:
                ha, hb = za[:-1], zb[:-1]
                counts = joint_counts((ha > 0, ha < 0), (hb > 0, hb < 0))
                for q, count in zip(QUADS, counts):
                    row[q + "_pct"] = rate(count, n)
                row["zero_pct"] = rate(n - sum(counts), n)
                for band, t in (("05", 0.5), ("10", 1.0)):
                    hits = joint_counts((ha >= t, ha <= -t), (hb >= t, hb <= -t))
                    row.update({f"hit{band}_{q}_pct": rate(h, n) for q, h in zip(QUADS, hits)})
                row["rarity_pct"] = dense_rarity(za, zb)
                if m == 3:
                    for a, b, ax, bx in [(left, right, ha, hb), (right, left, hb, ha)]:
                        for symbol, direction_name in ANCHORS:
                            if a.symbol == symbol:
                                candidate_rows.append(anchor_candidate(a.symbol, b.symbol, direction_name,
                                                      ax, bx, dates[:-1], recent_start, row))
                if m in (1, 3) and row["status"] == "current":
                    eligible.append(row)
        pair_rows.extend((row, reverse_pair(row)))
    unusual = None
    if eligible:
        best = max(eligible, key=lambda x: (x["rarity_pct"], -x["months"]))
        if best["rarity_pct"] >= 95.0:
            unusual = {k: best[k] for k in ("a","b","months","end","age_days","rarity_pct",
                                             "move_a","move_b","z_a","z_b","n")}
            scores = {r["months"]: r["rarity_pct"] for r in eligible}
            unusual.update(unit_a=left.unit, unit_b=right.unit, rarity_1m_pct=scores.get(1),
                           rarity_3m_pct=scores.get(3))
            a_clause = describe(left.symbol, best["move_a"], left.unit, best["z_a"])
            b_clause = describe(right.symbol, best["move_b"], right.unit, best["z_b"])
            unusual["reading"] = (f"Over {best['months']}M, {a_clause} while {b_clause}. "
                                   f"The combination was rarer than about {best['rarity_pct']:.1f}% of historical windows.")
    return pair_rows, candidate_rows, unusual


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def build(raw_dir, sources_file, out_dir, as_of):
    out_dir.mkdir(exist_ok=True, parents=True)
    with sources_file.open(encoding="utf-8-sig", newline="") as src:
        entries = sorted(csv.DictReader(src), key=lambda r:r["symbol"])
    if len({r["symbol"] for r in entries}) != len(entries):
        raise ValueError("sources.csv must contain exactly one metadata row per symbol")
    as_of_day = int(pd.Timestamp(as_of).to_datetime64().astype("datetime64[D]").astype(int))
    recent_start = int((pd.Timestamp(as_of) - pd.DateOffset(years=3)).to_datetime64().astype("datetime64[D]").astype(int))
    series = {r["symbol"]:load_series(raw_dir, r, as_of) for r in entries}
    first_day = min((v.dates[0] for v in series.values() if v), default=as_of_day)
    targets = calendar_targets(first_day, as_of_day)
    pair_rows, candidates, unusual = [], [], []
    for left, right in combinations(series, 2):
        if series[left] is None or series[right] is None:
            for m in MONTHS:
                row = dict.fromkeys(PAIR_FIELDS)
                row.update(a=left,b=right,months=m,n=0,status="missing_series")
                pair_rows.extend((row,reverse_pair(row)))
            continue
        rows, choices, alert = analyze_pair(series[left], series[right], as_of_day, recent_start, targets, first_day)
        pair_rows.extend(rows)
        candidates.extend(choices)
        if alert:
            unusual.append(alert)
    unusual.sort(key=lambda r:(-r["rarity_pct"], r["age_days"], r["a"], r["b"]))
    unusual = unusual[:30]
    for i, r in enumerate(unusual, 1):
        r["rank"] = i
    pair_rows.sort(key=lambda r:(r["a"], r["b"], r["months"]))
    best, anchors = [], []
    for anchor, sign in ANCHORS:
        group = [r for r in candidates if r["anchor"] == anchor and r["anchor_direction"] == sign]
        group.sort(key=lambda r:(-r["hits_full"]/r["n_full"], r["partner"]))
        anchors.append({"asset":anchor,"direction":sign,"eligible_partners":len(group),"rows":min(15,len(group))})
        for i, r in enumerate(group[:15], 1):
            r["rank"] = i
            best.append(r)
    write_csv(out_dir / "pair_quadrants.csv", PAIR_FIELDS, pair_rows)
    write_csv(out_dir / "best_partners.csv", BEST_FIELDS, best)
    write_csv(out_dir / "unusual_now.csv", UNUSUAL_FIELDS, unusual)
    # Header plus row arrays keeps keys out of each row while preserving both orientations.
    def table(fields, rows):
        return {"columns":list(fields),"rows":[[r.get(c) for c in fields] for r in rows]}
    assets = [{"symbol":r["symbol"],"name":r.get("name") or r["symbol"],
               "unit":s.unit if s else r["unit"],"last":iso(s.dates[-1]) if s else None}
               for r in entries for s in (series[r["symbol"]],)]
    doc = {
        "version":1,"as_of":str(as_of),"assets":assets,
        "settings":{"seed":SEED,"history_start":iso(STUDY_START),"months":list(MONTHS),
                    "nominal_sessions_per_month":SESSIONS_PER_MONTH,"vol_calendar_days":VOL_CALENDAR_DAYS,
                    "min_native_daily_changes":MIN_DAILY_CHANGES,"max_gap_days":MAX_DATE_LAG,
                    "min_native_window_coverage":MIN_COVERAGE,"min_history":MIN_HIST,"rarity_neighbors":NEIGHBORS,
                    "near_flat_abs_z":FLAT_Z,"recent_start":iso(recent_start),
                    "best_months":3,"best_sd":1,"strikes_sd":[0.5,1],"top_partners":15,"top_unusual":30,
                    "unusual_min_pct":95,"unusual_months":[1,3]},
        "pairs":table(PAIR_FIELDS,pair_rows),"anchors":anchors,
        "tables":{"best_partners":table(BEST_FIELDS,best),"unusual_now":table(UNUSUAL_FIELDS,unusual)}}
    with (out_dir / "comove.json").open("w",encoding="utf-8") as f:
        json.dump(doc,f,separators=(",",":"),ensure_ascii=False,allow_nan=False)
        f.write("\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw",type=Path,required=True)
    p.add_argument("--sources",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--as-of",required=True)
    args = p.parse_args()
    build(args.raw, args.sources, args.out, args.as_of)


if __name__ == "__main__":
    main()
