"""Compare the distributed table, expanded with technicals.cell_archive, to the eight-digit wide companion.

Usage: python tests/verify_cell_archive.py FULL_WIDE.csv EXPANDED_WIDE.csv
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

source, dest = map(Path, sys.argv[1:])
a = pd.read_csv(source, keep_default_na=False, dtype=str)
b = pd.read_csv(dest, keep_default_na=False, dtype=str)
assert list(a) == list(b) and len(a) == len(b)
head = "asset asset_class signal family timeframe direction is_n is_hit is_mean q oos_n oos_hit oos_mean label rc_p oos_net".split()
assert a[head].equals(b[head])
errors = []
numeric = 0
fw = re.compile(r"(is|oos|recent)_[co]\d+$")
tr = re.compile(r"(is|oos|recent)_(?:atr|bar)[12]$")
for c in a:
    if c in head:
        continue
    if fw.fullmatch(c):
        scales = [1, 100, 20, 10, 10, 10]
    elif tr.fullmatch(c):
        scales = [1, 100, 20, 20, 10, 10, 10, 10]
    elif "_drift_" in c:
        scales = [100]
    elif c.endswith("_p"):
        scales = [1001]
    elif c.endswith("_n"):
        scales = [1]
    elif c.endswith(("_mae", "_mfe", "_win", "_loss")):
        scales = [10]
    else:
        scales = [100]

    def matrix(df):
        v = df[c].str.split(" ", expand=True).reindex(columns=range(len(scales)))
        return v.replace("", np.nan).astype(float).to_numpy()

    x = matrix(a)
    y = matrix(b)
    target = np.rint(x * np.asarray(scales)) / np.asarray(scales)
    equal = np.isclose(target, y, atol=5.1e-9, rtol=5.1e-8, equal_nan=True)
    numeric += np.isfinite(x).sum()
    if not np.all(equal):
        errors.append([c, int((~equal).sum()), str(np.argwhere(~equal)[0])])
print(
    json.dumps(
        {
            "rows": len(a),
            "columns": len(a.columns),
            "exact_headline_fields": len(head),
            "nonmissing_quantized_observations": int(numeric),
            "errors": errors,
        }
    )
)
if errors:
    raise SystemExit(1)
