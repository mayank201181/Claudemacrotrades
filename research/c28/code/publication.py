"""Fixed ranking rules. The holdout cannot affect membership or order."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from book import export
from inputs import ADDED, BASE, CL, FX, FOCUS, OUT, RATES, WORK

MAP_COLS = ["rank", "market", "asset_class", "clock", "family", "vol", "sample",
            "h", "k", "side", "feature", "state", "n", "first", "last", "ny17_n",
            "real", "model", "effect", "early_n", "early_first", "early_last",
            "early_real", "early_effect", "late_n", "late_first", "late_last",
            "late_real", "late_effect", "grade", "q", "matched_n", "match", "half95",
            "drop_two", "ex_best", "ex_08_20", "mean_rt_bp", "rt_stress_points", "why", "id"]


def ranking(tests, symbols):
    keep, fine = [], []
    for s in symbols:
        a = tests.loc[(tests.market == s) & (tests["sample"] == "overlap") &
                      tests.family.isin(["touch", "state"])].copy()
        a["size"] = a.early_effect.abs()
        eligible = a.loc[a.early_n >= np.maximum(252, 12*a.h)]
        choices = eligible.sort_values(["size", "early_n", "id"], ascending=[False, False, True])
        choices = choices.drop_duplicates(["h", "k", "side"]).head(3).copy()
        choices["rank"] = np.arange(1, 1+len(choices))
        keep.append(choices)
        core = a[(a.vol == BASE[s]) & (a.family == "touch") &
                 a.h.isin([10, 21]) & a.k.isin([1, 2])]
        metrics = dict(market=s, asset_class=CL[s], basis=BASE[s], checks=len(core))
        for era in ("early", "late"):
            worst = core[era+"_effect"].abs().max()
            mae = core[era+"_effect"].abs().mean()
            qualified = len(core) == 8 and core[era+"_n"].min() >= 252
            metrics.update({era+"_min_n": core[era+"_n"].min(), era+"_mae": mae,
                            era+"_max_abs": worst,
                            era+"_fits": (bool(mae <= .03 and worst <= .05) if qualified else None)})
        fine.append(metrics)
    return pd.concat(keep, ignore_index=True).reindex(columns=MAP_COLS), pd.DataFrame(fine)


def prepare(tests, symbols, out=OUT):
    top, fine = ranking(tests, symbols)
    export(top, "map.csv", where=out)
    export(fine, "model_fit.csv", where=out)
    month = tests[(tests.h == 21) & tests.family.isin(["touch", "state"])].copy()
    export(month[["market", "clock", "asset_class", "vol", "sample", "k", "side", "feature",
                  "state", "n", "early_n", "late_n", "early_effect", "late_effect", "real", "model",
                  "premium_points", "margin_kills_points", "mean_rt_bp", "rt_stress_points",
                  "abs_less_stress", "q", "grade", "id"]], "one_month.csv", where=out)
    return top, fine


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fx_lock(target):
    """Verify that the later class computations leave the FX rows unchanged."""
    path = WORK / "families/FX"
    files = ("tests.csv", "thin.csv", "map.csv", "model_fit.csv", "one_month.csv", "today.json")
    hashes = {name: sha(path/name) for name in files}
    if target is None:
        return hashes
    if hashes != target:
        raise ValueError("FX results changed after the currency stage")
    return hashes


def stack_csv(parts, name):
    # Reindex to the union of fields while preserving decimal strings.
    frames = [pd.read_csv(p/name, dtype=str, na_filter=False) for p in parts]
    cols = list(dict.fromkeys(c for f in frames for c in f.columns))
    combined = pd.concat([f.reindex(columns=cols, fill_value="") for f in frames],
                         ignore_index=True)
    out = OUT/name
    combined.to_csv(out, index=False)
    # All published FX fields and their order must survive cross-class stacking.
    restored = pd.read_csv(out, dtype=str, na_filter=False, nrows=len(frames[0]))
    if not restored[frames[0].columns].equals(frames[0]):
        raise ValueError(f"Cross-class join changed {name}")
    return combined
