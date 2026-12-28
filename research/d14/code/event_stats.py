"""Comparable-date readouts. Comparisons never use rows with unknown states."""
import math
import numpy as np
import pandas as pd

from states import conditions, nearest


def summarize(rows, base, field, window, split='all', asset=None, threshold=0):
    """Use the same measurement for both populations. These are descriptive counts."""
    y, b = rows[field].dropna(), base[field].dropna()
    n, m = len(y), len(b)
    k, j = int((y > threshold).sum()), int((b > threshold).sum())
    p = j / m if m else np.nan
    out = dict(asset=asset, split=split, metric=field, window=window, threshold=threshold,
               n=n, above=k, median=y.median() if n else np.nan, base_n=m, base_above=j,
               base_median=b.median() if m else np.nan,
               thin='THIN' if 0 < n <= 10 else '', dates='',
               iid_chance_same_or_more_extreme=np.nan)
    if 0 < n <= 10:
        out['dates'] = ' '.join(str(d)[:10] for d in y.index)
        if m:
            tail = range(k,n+1) if k>=n*p else range(k+1)
            out['iid_chance_same_or_more_extreme'] = sum(
                math.comb(n,i)*p**i*(1-p)**(n-i) for i in tail)
    return out
