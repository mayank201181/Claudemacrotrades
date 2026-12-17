"""Skip impossible default signals before calling the native C11 score.

Default flags need a <=2 or >=98 midrank or a change of at least two
prior sample SDs. Keep a margin on SD, ignore resolution exclusions and
pass every survivor through the actual builder. Include forced signals
(explicit labels, FLIP and NEW) separately even on otherwise quiet days.
"""
import numpy as np
from numba import njit


@njit(cache=True)
def _tails(x, windows, minimum):
    keep = np.zeros(len(x), dtype=np.bool_)
    for i in range(len(x)):
        start = max(0, i - windows[i])
        if i - start < minimum or not np.isfinite(x[i]):
            continue
        n = below = equal = 0
        for j in range(start, i):
            if np.isfinite(x[j]):
                n += 1
                below += x[j] < x[i]
                equal += x[j] == x[i]
        # Multiplying the midrank inequalities out keeps threshold ties.
        rank = 25 * (2 * below + equal)
        keep[i] = n >= minimum and (rank <= n or rank >= 49 * n)
    return keep


@njit(cache=True)
def _moves(prior, current, windows, lag):
    keep = np.zeros(len(prior), dtype=np.bool_)
    for i in range(len(prior)):
        start = max(0, i - windows[i]) + lag
        if i - start < 10 or not np.isfinite(current[i]):
            continue
        # A fresh two-moment calculation anchored at the first finite value
        # avoids drift from rolling subtraction and cancellation at high levels.
        origin = total = squares = 0.
        n = 0
        different = False
        for j in range(start, i):
            if np.isfinite(prior[j]):
                if not n:
                    origin = prior[j]
                diff = prior[j] - origin
                different |= diff != 0
                total += diff
                squares += diff * diff
                n += 1
        if n < 10 or not different:
            continue
        variance = (squares - total * total / n) / (n - 1)
        keep[i] = (not np.isfinite(variance) or variance <= 0 or
                   abs(current[i]) >= 1.99 * np.sqrt(variance))
    return keep


def candidates(values, lookback=None, lags=(5, 21), min_n=20, deltas=None, forced=False):
    """Boolean mask of possible signals. Keep missing slots as NaN.

    lookback counts PRIOR slots, fixed or one count per observation. Supply
    deltas=(weekly_array, monthly_array) for custom current numerators, as
    in score(). Lagged prior differences always use the original values.
    forced is a bool or a mask of explicit signals.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1:
        raise ValueError("Expected one metric in observation order")
    widths = np.broadcast_to(len(x) if lookback is None else np.asarray(lookback, dtype=np.int64), x.shape)
    minimum = max(2, min_n)
    keep = _tails(x, widths, minimum)
    for index, lag in enumerate(lags):
        if lag and lag > 0 and lag < len(x):
            changes = np.full_like(x, np.nan)
            changes[lag:] = x[lag:] - x[:-lag]
            current = changes if deltas is None else np.broadcast_to(np.asarray(deltas[index], float), x.shape)
            keep |= _moves(changes, current, widths, lag)
    keep |= np.broadcast_to(np.asarray(forced, bool), x.shape)
    return keep & np.isfinite(x) & (np.minimum(widths, np.arange(len(x))) >= minimum)
