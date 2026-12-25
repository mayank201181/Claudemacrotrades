"""DESCRIPTIVE · one v1+v2 family, including all supported and unsupported slots."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from joint_freeze import OUT, LIVE, GRIDS, verify_v2
from screen import bh
from snapshots import ROOT, CACHE, DRAWS, STUDY

BOTH = ("regime", "tail")
WHAT = {"regime":"X", "tail":"X", "paths":"change_X", "desk":"precision", "recovery":"J"}


def source(name):
    return pd.read_csv((CACHE if name in GRIDS else OUT)/(name+".csv"),
                       low_memory=False, float_precision="round_trip")


def pooled():
    verify_v2()
    slots = {}
    for name in (*GRIDS, *LIVE):
        cols = ["p", "p_j"] if name in BOTH else ["p"]
        df = pd.read_csv((CACHE if name in GRIDS else OUT)/(name+".csv"), usecols=cols,
                         float_precision="round_trip")
        for k in cols:
            p = df[k].to_numpy(float)
            if name in BOTH or name in ("paths","desk"):
                # Restore the exact numerator even in the desk's 15-digit text export.
                exact = np.rint(p*(DRAWS+1))/(DRAWS+1)
                np.testing.assert_allclose(exact, p, rtol=0, atol=2e-15)
                p = exact
            slots[name,k] = p
    p = np.concatenate(list(slots.values()))
    q = bh(p)
    np.testing.assert_allclose(q, false_discovery_control(np.nan_to_num(p, nan=1.)), rtol=0, atol=5e-16)
    sums, arrays, start = [], {}, 0
    for (name,k), values in slots.items():
        end = start + len(values)
        adj = q[start:end]
        assert np.all(adj[np.isnan(values)] == 1)
        suffix = "_j" if k=="p_j" else ""
        arrays.setdefault(name,{}).update({k:values, "q"+suffix:adj, "bh10"+suffix:(adj <= .10).astype(int)})
        sums.append(dict(status=STUDY, grid=name, statistic="J" if suffix else WHAT.get(name,"v1"),
                         cells=len(values), tested=np.isfinite(values).sum(),
                         p_below_05=(values<.05).sum(), bh10=(adj<=.10).sum(), min_q=adj.min()))
        start = end
    assert end == len(p)
    return pd.DataFrame(sums), arrays


def publish():
    summary, arrays = pooled()
    summary.to_csv(ROOT/"joint_screen.csv", index=False, float_format="%.10g")
    print(summary.to_string(index=False))
    print(summary[["cells","tested","p_below_05","bh10"]].sum())
    for name, data in arrays.items():
        # Preserve the v1 family and the new study-wide family separately.
        # These small vectors allow the archive and report to be built independently.
        np.savez(OUT/(name+"_screen.npz"), **data)


def scored(name):
    df = source(name)
    with np.load(OUT/(name+"_screen.npz")) as cols:
        for k in cols.files:
            df[k if name in LIVE else "joint_"+k] = cols[k]
    return df


if __name__ == "__main__":
    publish()
