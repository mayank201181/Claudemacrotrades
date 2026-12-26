"""Synchronous rotations, historical matches and one predeclared FDR family."""
from ctypes import CDLL, c_int
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from numpy.ctypeslib import ndpointer

from capture import OUT, WORK

DRAWS, SEED = 2000, 421227
PERIODS = ("early", "late", "all")
I = ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
D = ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")


@lru_cache
def native():
    src = Path(__file__).with_name("shifts.cpp")
    lib = WORK / ("shifts_" + sha256(src.read_bytes()).hexdigest()[:16] + ".so")
    if not lib.exists():
        subprocess.run(["g++", "-std=c++17", "-O3", "-shared", "-fPIC", str(src), "-o", str(lib)], check=True)
    code = CDLL(str(lib))
    code.match_days.argtypes = [c_int, c_int, I, c_int, I, D, D, D, c_int, I]
    code.rotate_test.argtypes = [D, I, c_int, c_int, c_int, I, c_int, c_int, D, I]
    code.match_days.restype = code.rotate_test.restype = None
    return code


def find_matches(split, origins, eligible, known, shock, lag=None):
    n = len(eligible)
    def floats(v):
        assert np.shape(v) == (n,)
        return np.ascontiguousarray(v, np.float64)
    ids = np.ascontiguousarray(origins, np.int32)
    assert ids.ndim == 1 and np.all((ids >= 0) & (ids < n))
    out = np.full(len(ids), -1, np.int32)
    native().match_days(n, split, ids, len(ids), np.ascontiguousarray(eligible, np.int32),
                        floats(known), floats(shock), floats(lag if lag is not None else shock),
                        int(lag is not None), out)
    return out


def offsets(n, split):
    rng = np.random.default_rng(SEED)
    # Exclude the unshifted panel. Independent offsets stop eras borrowing dates.
    return rng.integers([1, 1], [split, n-split], size=(DRAWS, 2), dtype=np.int32)


def rotation(values, cases, split, draws, paired=True):
    n = values.shape[1]
    cases = np.ascontiguousarray(cases, np.int32)
    assert cases.shape == (len(cases), 3) and draws.shape[1] == 2
    i, j, col = cases.T
    assert (np.diff(i) >= 0).all() and (i >= 0).all() and (i < n).all()
    assert (col >= 0).all() and (col < len(values)).all()
    if paired:
        assert (j >= 0).all() and (j < n).all() and ((i < split) == (j < split)).all()
    assert (draws >= 0).all() and (draws < [split, n-split]).all()
    sums = np.empty(draws.shape)
    ns = np.empty(draws.shape, np.int32)
    native().rotate_test(values, cases, len(i), n, split, draws, len(draws), int(paired), sums, ns)
    sums = np.column_stack((sums, sums.sum(axis=1)))
    ns = np.column_stack((ns, ns.sum(axis=1)))
    return np.divide(sums, ns, out=np.full_like(sums, np.nan), where=ns>0), ns


def tail(observed, null, center=0.):
    """An empty shift counts against discovery, never as zero or a smaller denominator."""
    if not np.isfinite(observed) or not np.isfinite(center):
        return 1.
    extreme = (np.abs(null-center) >= abs(observed-center)-1.e-12) | ~np.isfinite(null)
    return (1+extreme.sum()) / (1+len(null))


def bh(p):
    x = np.nan_to_num(np.asarray(p, float), nan=1.)
    order = np.argsort(x, kind="stable")
    q = np.ones_like(x)
    a = x[order] * len(x) / np.arange(1, len(x)+1)
    q[order] = np.minimum(1., np.minimum.accumulate(a[::-1])[::-1])
    return q


def grade(row):
    supported = min(row["early_n"], row["late_n"]) >= 10
    cut = row["early_q"] <= .10 and row["early_edge"] > 0
    consistent = row["early_value"] > row["early_hurdle"] and row["late_value"] > row["late_hurdle"]
    matched = row["early_edge"] > 0 and row["late_edge"] > 0
    reversed_late = row["late_edge"] < 0 < row["early_edge"] or (
        row["late_value"] < row["late_hurdle"] and row["early_value"] > row["early_hurdle"])
    passes = sum(map(int, (cut, consistent, matched)))
    g = ("C" if not supported else "D" if reversed_late else "A" if passes == 3
         else "B" if passes == 2 else "C")
    return g, int(cut), int(consistent), int(matched)


def number(x, rate=False):
    if not np.isfinite(x):
        return "unavailable"
    return f"{100*x:+.1f} pp" if rate else f"{x:+.3f} normal days"


def reasons(r):
    """Supply a numerical falsifier and surviving evidence even for null results."""
    rate = r["unit"] != "normal days"
    a, b, c = [r[k+"_edge"] for k in PERIODS]
    n, m = r["early_n"], r["late_n"]
    desc = r["claim"]
    good = f"{desc} The early gap was {number(a,rate)}."
    if min(n, m) < 10:
        fail = f"Only {n} early and {m} later matched dates. Ten needed on each side."
    elif b < 0 < a:
        fail = f"The later advantage reversed to {number(b,rate)}."
    elif r["late_value"] < r["late_hurdle"] and r["early_value"] > r["early_hurdle"]:
        fail = "The later result fell below its hurdle by " + number(r["late_hurdle"]-r["late_value"],rate) + "."
    elif r["early_q"] > .10:
        fail = f"Early adjusted p was {r['early_q']:.4f}, above 0.10. Later gap {number(b,rate)}."
    elif not r["beats_matches"]:
        fail = f"The comparison failed in at least one period. Later gap {number(b,rate)}."
    else:
        fail = "The early and later margins over the hurdle were " + number(
            r["early_value"]-r["early_hurdle"],rate)+" and "+number(r["late_value"]-r["late_hurdle"],rate)+"."
    if b > 0:
        left = f"The later gap was positive at {number(b,rate)} on {m} dates."
    elif c > 0:
        left = f"The combined gap was still {number(c,rate)}."
    elif a > 0:
        left = f"Only the earlier advantage on {n} dates supports this comparison."
    elif r["all_raw_n"]:
        left = f"{r['all_raw_n']} measured dates describe the setup. Neither period establishes an advantage."
    else:
        left = "No measurable path. The proposed comparison remains untested."
    return good, fail, left


def adjudicate(rows):
    df = pd.DataFrame(rows)
    assert df.test.is_unique
    for p in PERIODS:
        df[p+"_q"] = bh(df[p+"_p"])
    result = []
    for r in df.to_dict("records"):
        r["grade"], r["passes_cut"], r["holds"], r["beats_matches"] = grade(r)
        if r["grade"] in ("C","D"):
            r["what_looked_good"], r["what_broke"], r["what_remains"] = reasons(r)
        result.append(r)
    return pd.DataFrame(result)
