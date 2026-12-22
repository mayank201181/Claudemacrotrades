"""Core D08 t18.py formulas (590753c), using indexed vectors and panel inputs."""
import numpy as np
import pandas as pd


def side(x, k):
    """Allocate k full slots. A tie at a boundary shares the remaining slots."""
    rank = x.rank(method='min', ascending=False)
    tied = rank.groupby(rank).transform('size')
    w = ((k - rank + 1) / tied).clip(0, 1) / k
    assert abs(w.sum() - 1) < 1e-10
    return w


def weights(r, k=2):
    return side(r, k) - side(-r, k)


def elapsed(r, u, days):
    """Carry only, in %, at static simple ACT/365 policy rates. No basis or fees."""
    return ((1 + r * days / 36500) / (1 + u * days / 36500) - 1) * 100


def matrix_weights(rates, k=2):
    # Match D08's series implementation and drop no slots from a tied block.
    def level(r):
        rank = r.rank(method='min', ascending=False, axis=1)
        size = r.rank(method='max', ascending=False, axis=1) - rank + 1
        return ((k - rank + 1) / size).clip(0, 1) / k
    return level(rates) - level(-rates)
