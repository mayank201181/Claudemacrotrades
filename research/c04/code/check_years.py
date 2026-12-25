"""Independent, single-worker audit of the SPX end-year projection.

Inputs are the private dated SPX closes and the public year-window lookup.
No search code from the chart builder is imported. Forward dates constrain
availability only. Neither forward moves nor historical outcomes are read.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from numba import njit


MIN_WIDTH, MAX_WIDTH = 5, 756
SCALE, FOLLOW, MAX_GAP = 60, 60, 14
METHODS = ("vol", "shape", "dtw")
COLUMNS = ("window", "method", "year", "start", "end", "eligible_year",
           "eligible_total", "rank_all", "distance")
ATOL = 1e-9


def inputs(work):
    data = pd.read_csv(work / "core" / "bars" / "SPX.csv", usecols=["date", "close"],
                       float_precision="round_trip")
    d = data.date.to_numpy(dtype="datetime64[D]")
    p = data.close.to_numpy(np.float64)
    if len(d) < SCALE + 1 or np.isnat(d).any() or not (d[1:] > d[:-1]).all():
        raise ValueError("SPX tape is too short, duplicated or out of sequence")
    if not (np.isfinite(p) & (p > 0)).all():
        raise ValueError("Invalid SPX close")

    # Sample volatility at the endpoint, computed from that episode's own
    # trailing daily returns. Reject invalid windows separately by calendar.
    pct = 100 * np.diff(p) / p[:-1]
    sigma = np.full(len(p), np.nan)
    sigma[SCALE:] = np.std(np.lib.stride_tricks.sliding_window_view(pct, SCALE),
                           axis=1, ddof=1)
    valid = np.isfinite(sigma) & (sigma > 0)
    if not valid[-1]:
        raise ValueError("No current volatility scale")

    # Bounds by uninterrupted date intervals. Each historical segment must
    # contain its own scale, the lookback and the entire following 60 closes.
    t = len(p) - 1
    breaks = np.flatnonzero(np.diff(d).astype(int) > MAX_GAP) + 1
    left, right = np.r_[0, breaks], np.r_[breaks, len(d)]
    limit = np.zeros(len(p), dtype=np.int32)
    for start, stop in zip(left, right):
        dates = np.arange(start + SCALE, stop - FOLLOW)
        capacity = np.minimum(dates-start, t-dates-FOLLOW-1)
        capacity = np.minimum(capacity, t-left[-1])
        capacity = np.where(valid[dates] & (capacity >= SCALE), capacity, 0)
        limit[dates] = np.minimum(capacity, MAX_WIDTH)
    return d, p, sigma, limit


@njit
def elastic(x, y, last, costs):
    """Compute every diagonal prefix cost in each admissible band.

    Simultaneous reversal of both sequences preserves the constrained optimum.
    A band change requires restarting the recursion at the shared endpoint.
    """
    prev = np.empty(last+3)
    curr = np.empty(last+3)
    for radius in range(1, 6):
        first = MIN_WIDTH if radius == 1 else 10*radius
        if first > last:
            break
        stop = last if radius == 5 else min(last, 10*radius+9)
        prev[:] = np.inf
        prev[0] = 0.
        for i in range(stop+1):
            lo, hi = max(i-radius, 0), min(i+radius, stop)
            curr[lo] = np.inf
            curr[hi+2] = np.inf
            for q in range(lo, hi+1):
                delta = x[i] - y[q]
                curr[q+1] = delta*delta + min(prev[q], prev[q+1], curr[q])
            if i >= first:
                costs[i-MIN_WIDTH] = math.sqrt(curr[i+1]/(i+1))
            prev, curr = curr, prev


@njit
def costs(p, sigma, limit, method):
    # One floating-point matrix at a time. No parallel workers or disk cache.
    width = MAX_WIDTH-MIN_WIDTH+1
    results = np.full((len(p), width), np.inf)
    y = np.empty(MAX_WIDTH+1)
    x = np.empty(MAX_WIDTH+1)
    t = len(p)-1
    for k in range(min(MAX_WIDTH, t)+1):
        y[k] = 100.0*(p[t-k]-p[t])/abs(p[t])/sigma[t]
    for j in range(len(p)):
        last = limit[j]
        if last < MIN_WIDTH:
            continue
        for k in range(last+1):
            x[k] = 100.0*(p[j-k]-p[j])/abs(p[j])/sigma[j]
        if method == 2:
            elastic(x, y, last, results[j])
        elif method == 0:
            squared = 0.
            for k in range(last+1):
                delta = x[k]-y[k]
                squared += delta*delta
                if k >= MIN_WIDTH:
                    results[j, k-MIN_WIDTH] = math.sqrt(squared/(k+1))
        else:
            # Online centered moments avoid subtracting two large sums.
            mx, my, xx, yy, xy = 0., 0., 0., 0., 0.
            for k in range(last+1):
                dx, dy = x[k]-mx, y[k]-my
                mx += dx/(k+1)
                my += dy/(k+1)
                xx += dx*(x[k]-mx)
                yy += dy*(y[k]-my)
                xy += dx*(y[k]-my)
                if k >= MIN_WIDTH and xx > 0. and yy > 0.:
                    rho = max(-1., min(1., xy/math.sqrt(xx*yy)))
                    results[j, k-MIN_WIDTH] = 1.-rho
    return results


def winners(dates, distances):
    """Stable sort over every eligible date, then take the first per end year."""
    years, keys = np.unique(dates.astype("datetime64[Y]"), return_inverse=True)
    numbers = pd.DatetimeIndex(years).year.to_numpy()
    kept = []
    for k, row in enumerate(distances.T):
        eligible = np.flatnonzero(np.isfinite(row))
        if not len(eligible):
            continue
        # Input is chronological. A stable sort preserves earlier equal dates.
        order = eligible[np.argsort(row[eligible], kind="stable")]
        bins = keys[order]
        counts = np.bincount(bins, minlength=len(years))
        first = np.full(len(years), len(order), dtype=np.int64)
        np.minimum.at(first, bins, np.arange(len(order)))
        active = np.flatnonzero(counts)
        pos = first[active]
        j = order[pos]
        kept.append(np.column_stack((np.full(len(j), k+MIN_WIDTH), numbers[active], j,
                                     counts[active], np.full(len(j), len(order)), pos+1, row[j])))
    if not kept:
        raise ValueError("No eligible end year for any width")
    merged = np.vstack(kept)
    w, years, end, n, total, rank = merged[:, :6].astype(np.int64).T
    labels = dates.astype(str)
    return pd.DataFrame(dict(window=w, year=years, start=labels[end-w], end=labels[end],
                             eligible_year=n, eligible_total=total, rank_all=rank,
                             distance=merged[:, 6]))


def compare(expected, published):
    actual = published.sort_values(["window", "year"], ignore_index=True)
    if len(actual) != len(expected):
        raise ValueError(f"Expected {len(expected):,} eligible years over all widths, received {len(actual):,}")
    for key in ("window", "year", "eligible_year", "eligible_total", "end", "start", "rank_all"):
        mismatch = actual[key].to_numpy() != expected[key].to_numpy()
        if mismatch.any():
            i = int(np.flatnonzero(mismatch)[0])
            r = expected.iloc[i]
            raise ValueError(f"{int(mismatch.sum())} mismatches in {key}. First at width {r.window}, "
                             f"year {r.year}, expected {r[key]}, received {actual[key].iat[i]}")
    err = np.abs(actual.distance.to_numpy(dtype=float) - expected.distance.to_numpy())
    if not np.isfinite(err).all() or err.max() > ATOL:
        i = int(np.argmax(err))
        row = expected.iloc[i]
        raise ValueError(f"Distance error {err[i]:.3g} at width {row.window}, year {row.year}")
    return (f"{len(actual):,} end-year winners across {actual.window.nunique():,} widths. "
            f"Counts, dates and unspaced ranks exact. Maximum absolute distance error "
            f"{err.max():.3g} against {ATOL:g} tolerance.")


def run(work: Path, phase1: Path) -> list[dict]:
    """Recompute published winners. Return checks only, leaving files untouched."""
    checks = []

    def record(check, error=None, detail=""):
        if error is not None:
            detail = f"{type(error).__name__} in {check}. {str(error)[:220]}"
        checks.append(dict(check=check, status="FAIL" if error is not None else "PASS", detail=detail))

    try:
        dates, prices, sigma, limit = inputs(Path(work))
        current = Path(phase1) / "year_windows.parquet"
        table = pq.ParquetFile(current).read(columns=list(COLUMNS), use_threads=False)
        frame = table.to_pandas(use_threads=False)
        if set(frame.columns) != set(COLUMNS) or frame.isna().any().any():
            raise ValueError("Missing year lookup fields or values")
        if set(frame.method) != set(METHODS) or frame.duplicated(["window", "method", "year"]).any():
            raise ValueError("Unexpected methods or repeated window, method and year")
        trials = int(np.maximum(limit.astype(np.int64)-MIN_WIDTH+1, 0).sum())
        record("SPX annual lookup coverage", detail=(
            f"{len(dates):,} SPX closes through {dates[-1]}. {trials:,} eligible date and width pairs "
            f"before shape exclusions. {len(frame):,} unique window, method and end-year records."))
    except Exception as exc:
        record("SPX annual lookup coverage", error=exc)
        return checks

    for index, method in enumerate(METHODS):
        name = "SPX annual lookup " + method
        try:
            expected = winners(dates, costs(prices, sigma, limit, index))
            detail = compare(expected, frame.loc[frame.method == method])
            record(name, detail=detail)
        except Exception as exc:
            record(name, error=exc)
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase1", type=Path)
    args = parser.parse_args()
    records = run(args.work, args.phase1)
    output = csv.DictWriter(sys.stdout, fieldnames=["check", "status", "detail"])
    output.writeheader()
    output.writerows(records)
    raise SystemExit(0 if all(r["status"] == "PASS" for r in records) else 1)
