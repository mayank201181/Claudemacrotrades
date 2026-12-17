"""Independent C01 audit of a sealed split's bootstrap and simultaneous inference.

Read only the split table, saved null shifts and date weights supplied by the
coordinator. The shifts themselves are inputs, not reconstructed from trades.
The output contains aggregate diagnostics only. A failed check exits with 1.
"""

import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri


DRAWS = 1_000
TIE = 1e-12
ATOL = 1e-9
# Endpoints below are exclusive.
CALENDAR = {
    "is": ("2000-01-01", "2015-01-01"),
    "validation": ("2015-01-01", "2022-01-01"),
    "holdout": ("2022-01-01", "2026-12-15"),
}
FIELDS = ("se", "t_stat", "p_raw", "rw_p", "q", "spa_p", "dsr_z", "dsr_prob")
LABELS = ("cell", "asset_class", "family", "regime")
INPUTS = ("h", "n", "ev_net", "delta_atr", "sr", "skew", "kurtosis", "n_eff")


def check_weights(split, weights):
    """Count disagreements by resolving each date back to its last restart."""
    days = int(np.busday_count(*CALENDAR[split]))
    if weights.shape != (DRAWS, days) or weights.dtype != np.int32:
        raise ValueError(f"expected int32 weights with shape {(DRAWS, days)}")
    stream = f"20261214|SB|{split}".encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(stream).digest()[:8], "little")
    rng = np.random.Generator(np.random.PCG64(seed))
    candidates = rng.integers(0, days, size=(DRAWS, days))
    restarts = rng.random((DRAWS, days)) < 1 / 63
    restarts[:, 0] = True
    offset = np.arange(days)
    bad = 0
    for b in range(DRAWS):
        restart = np.maximum.accumulate(np.where(restarts[b], offset, 0))
        path = (candidates[b, restart] + offset - restart) % days
        expected = np.bincount(path, minlength=days) - 1
        bad += np.count_nonzero(weights[b] != expected)
    return bad


def deflated_sharpe(frame):
    """Estimate the Sharpe dispersion across eligible ratios, keeping N fixed."""
    n = len(frame)
    scores = np.full(n, np.nan)
    sr, skew, kurt, neff = (
        frame[k].to_numpy(dtype=float) for k in ("sr", "skew", "kurtosis", "n_eff")
    )
    eligible = np.isfinite(sr) & np.isfinite(neff) & (neff >= 2)
    if eligible.sum() >= 2:
        gamma = np.euler_gamma
        expected = np.std(sr[eligible], ddof=1) * (
            (1 - gamma) * ndtri(1 - 1 / n) + gamma * ndtri(1 - 1 / (n * np.e))
        )
        with np.errstate(invalid="ignore", over="ignore"):
            variance = 1 - skew * sr + (kurt - 1) * sr**2 / 4
        good = eligible & (frame["n"].to_numpy() >= 2)
        good &= np.isfinite(variance) & (variance > 0)
        scores[good] = (
            (sr[good] - expected) * np.sqrt(neff[good] - 1) / np.sqrt(variance[good])
        )
    return scores, ndtr(scores)


def bh(raw):
    """Reverse cumulative minima on the complete vector, including p=1."""
    order = np.argsort(raw)
    scaled = raw[order] * len(raw) / np.arange(1, len(raw) + 1)
    q = np.empty_like(raw)
    q[order] = np.minimum(1.0, np.minimum.accumulate(scaled[::-1])[::-1])
    return q


def tail(null, observed):
    return (1 + np.count_nonzero(null >= observed - TIE)) / (DRAWS + 1)


def estimates(frame, shifts, days):
    """Use one ascending scan for raw tails, nested max-t tests and SPA."""
    n = len(frame)
    if shifts.shape != (n, DRAWS) or shifts.dtype != np.float64:
        raise ValueError(f"expected float64 shifts with shape {(n, DRAWS)}")
    count = frame["n"].to_numpy(dtype=float)
    level = np.where(frame["regime"] == "all", frame["ev_net"], frame["delta_atr"])
    if not np.isfinite(count).all() or (count < 0).any() or (count % 1 != 0).any():
        raise ValueError("invalid trade count")
    if not np.isfinite(level[count > 0]).all():
        raise ValueError("missing test statistic on measured cells")
    se = np.empty(n)
    # Keep the full shifts array on disk. Slice reductions bound temporary memory.
    for start in range(0, n, 512):
        stop = min(start + 512, n)
        block = np.asarray(shifts[start:stop])
        if not np.isfinite(block).all():
            raise ValueError("nonfinite centered shifts")
        se[start:stop] = np.std(block, axis=1, ddof=1)
    valid = (count > 0) & (se > TIE)
    t = np.divide(level, se, out=np.zeros(n), where=valid)
    groups, labels = pd.factorize(pd.MultiIndex.from_frame(frame[["asset_class", "family"]]))
    threshold = -np.sqrt(2 * np.log(np.log(days)))
    spa_obs = np.zeros(len(labels))
    spa_null = np.zeros((len(labels), DRAWS))
    raw = np.ones(n)
    step = np.empty(n)
    order = np.argsort(t, kind="stable")
    running = np.full(DRAWS, -np.inf)
    zeros = np.zeros(DRAWS)
    first = 0
    for j, row in enumerate(order):
        null = np.asarray(shifts[row]) / se[row] if valid[row] else zeros
        if valid[row]:
            raw[row] = tail(null, t[row])
        g = groups[row]
        spa_obs[g] = max(spa_obs[g], t[row])
        recentered = null + t[row] if t[row] < threshold else null
        np.maximum(spa_null[g], recentered, out=spa_null[g])

        # At the last member of a tie, the maxima include every equal-t trial
        # and every weaker one. Share that same reference set across the tie.
        np.maximum(running, null, out=running)
        if j + 1 == n or t[order[j + 1]] != t[row]:
            step[first:j + 1] = tail(running, t[row])
            first = j + 1
    rw = np.empty(n)
    rw[order[::-1]] = np.maximum.accumulate(step[::-1])
    spa = np.array([tail(draw, obs) for draw, obs in zip(spa_null, spa_obs)])
    z, prob = deflated_sharpe(frame)
    return dict(se=se, t_stat=t, p_raw=raw, rw_p=rw, q=bh(raw),
                spa_p=spa[groups], dsr_z=z, dsr_prob=prob)


def compare(name, supplied, computed):
    finite = np.isfinite(supplied) & np.isfinite(computed)
    errors = np.abs(supplied[finite] - computed[finite])
    both_nan = np.isnan(supplied) & np.isnan(computed)
    mismatch = np.count_nonzero(~(finite | both_nan)) + np.count_nonzero(errors > ATOL)
    detail = (f"rows={len(supplied)} finite={finite.sum()} both_nan={both_nan.sum()} "
              f"mismatches={mismatch} max_abs={errors.max(initial=0):.12g}")
    return name, "FAIL" if mismatch else "PASS", detail


def audit(directory, split):
    weights = np.load(directory / f"{split}_weights.npy", mmap_mode="r", allow_pickle=False)
    mismatches = check_weights(split, weights)
    yield "weights", "FAIL" if mismatches else "PASS", (
        f"draws={DRAWS} days={weights.shape[1]} mismatches={mismatches}"
    )
    frame = pd.read_csv(directory / f"cells_{split}.csv.gz", usecols=LABELS + INPUTS + FIELDS,
                        float_precision="round_trip")
    if frame.empty or frame["cell"].duplicated().any() or frame[list(LABELS)].isna().any().any():
        raise ValueError("empty table, duplicate IDs or missing grouping labels")
    shifts = np.load(directory / f"{split}_null.npy", mmap_mode="r", allow_pickle=False)
    expected = estimates(frame, shifts, weights.shape[1])
    for name in FIELDS:
        yield compare(name, frame[name].to_numpy(dtype=float), expected[name])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--split", choices=CALENDAR, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    checks = []
    try:
        checks.extend(audit(args.summary, args.split))
    except (OSError, ValueError, TypeError, EOFError) as error:
        checks.append(("inputs", "FAIL", str(error)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as report:
        writer = csv.writer(report)
        writer.writerow(("check", "status", "detail"))
        writer.writerows(checks)
    return int(any(status != "PASS" for _, status, _ in checks))


if __name__ == "__main__":
    raise SystemExit(main())
