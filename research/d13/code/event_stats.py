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


def splits(rows, base, windows, asset, extras=None):
    output = []
    groups = [('all',pd.Series(True,index=rows.index)), *conditions(rows)]
    if extras:
        groups.extend(extras.items())
    for key,mask in groups:
        sub = rows.loc[mask]
        for field,rule in windows.items():
            output.append(summarize(sub,base,field,rule,key,asset))
    return pd.DataFrame(output)


def save(df, path, index=False):
    df.to_csv(path, index=index, float_format='%.8g', date_format='%Y-%m-%d',lineterminator='\n')


def thin_context(k, n, reference_hits, reference_count, dates, prefix=''):
    """Attach an illustrative one-sided binomial frequency to one small cell."""
    k,n=int(k),int(n)
    if n<1 or n>10:
        return {}
    labels=list(map(str,dates))
    assert len(labels)==n
    result={prefix+'thin':'THIN', prefix+'dates':' '.join(labels)}
    if reference_count:
        p=reference_hits/reference_count
        tail=range(k,n+1) if k>=n*p else range(k+1)
        result[prefix+'iid_chance']=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in tail)
    return result
