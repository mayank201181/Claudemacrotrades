"""Publish frozen summaries without access to the simulation engine or unselected rankings."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from design import HERE, KEY, SPLITS, csv, digest, load_json, read, validate
from reading import current

LABELS = ["PASS", "ISOLATED", "WATCH", "REGIME-ONLY", "NO EDGE"]
STEPS = ["candidate","observed","positive_ev","positive_delta","at_least_30","both_p95",
         "rw","bh","dsr","class_breadth"]


def open_tables(root, directory):
    registered = load_json(directory / "manifest.json")
    validate(registered,directory,True)
    run, = registered["holdout_runs"]
    assert run["status"]=="computed" and "verification_finished_utc" in run
    folder = root / "summary"
    assert digest(folder / "cells_holdout.csv.gz")==run["cells_sha256"]
    assert digest(folder / "labels.csv")==run["labels_sha256"]
    assert digest(root / "inputs.json")==registered["inputs_index_sha256"]
    tables = {s:read(folder / f"cells_{s}.csv.gz") for s in SPLITS}
    labels = read(folder / "labels.csv")
    for name,d in tables.items():
        assert len(d)==registered["total_cells"] and d.cell.equals(labels.cell)
        if name!="holdout":
            assert digest(folder / f"cells_{name}.csv.gz")==registered["development_rebuild"][f"cells_{name}.csv.gz"]
    return tables, labels


def groups(d, by):
    if not by:
        yield ["ALL"],d
    else:
        for key, rows in d.groupby(by,sort=True):
            yield key if isinstance(key,tuple) else [key],rows


def medians(tables, labels):
    """Every number is a descriptive reduction of the same registered trial vectors."""
    rows = []
    for s,d in tables.items():
        conditional = d.regime.ne("all")
        for scope,mask,axes in [
            ("grid",d.n.ge(0),[[]]), ("baseline",~conditional,[[],["family"],["h"],["family","h"]]),
            ("conditional",conditional,[[],["asset_class"],["family"],["family","h"],["h"],
                                       ["family","variant","h"],["asset_class","family"],
                                       ["regime"],["regime","h"],["asset_class","family","h"]]),
            ("candidates",labels.candidate,[[],["family"],["h"],["asset_class"]])]:
            for axis in axes:
                for key,part in groups(d[mask],axis):
                    subset = part[part.n>0]
                    vals = subset[["atr_mean","unit_mean","ev_gross","ev_net","delta_atr","delta_ev",
                                   "pct_a","pct_b"]].median()
                    # Avoid pooling bp and percentage-point changes.
                    if subset.asset_class.nunique()!=1:
                        vals.unit_mean = np.nan
                    line = dict(split=s, scope=scope, asset_class="ALL", family="ALL", variant="ALL",
                                h="ALL", regime="ALL", trials=len(part), observed=len(subset),
                                n30=int((part.n>=30).sum()), positive_ev=int(part.ev_net.gt(0).sum()),
                                rw10=int(part.rw_p.lt(.1).sum()),bh10=int(part.q.lt(.1).sum()))
                    line.update(dict(zip(axis,key)))
                    line.update({"median_"+k:v for k,v in vals.items()})
                    line["median_matched_control_atr"] = (subset.atr_mean-subset.delta_atr).median()
                    line["median_matched_control_ev"] = (subset.ev_net-subset.delta_ev).median()
                    rows.append(line)
    return pd.DataFrame(rows)


def counts(tables, labels):
    rows = []
    focus = labels[labels.regime!="all"]
    for group in [[],["asset_class"],["family"],["h"],["regime"],["asset_class","family"],
                  ["family","variant"],["family","h"]]:
        for key,subset in groups(focus,group):
            row = dict(asset_class="ALL",family="ALL",variant="ALL",h="ALL",regime="ALL",
                       trials=len(subset),unobserved=int(subset.measured_splits.eq(0).sum()),
                       incomplete=int(subset.measured_splits.isin([1,2]).sum()),
                       all_three=int(subset.measured_splits.eq(3).sum()), candidates=int(subset.candidate.sum()),
                       candidates_with_holdout=int((subset.candidate & tables["holdout"].loc[subset.index,"n"].gt(0)).sum()))
            row.update(dict(zip(group,key)))
            row.update({label:int(subset.label.eq(label).sum()) for label in LABELS})
            row["NO EDGE fully observed"]=int((subset.label.eq("NO EDGE")&subset.measured_splits.eq(3)).sum())
            assert sum(row[k] for k in LABELS)==len(subset)
            rows.append(row)
    return pd.DataFrame(rows)


def gates(d,l):
    tests = [l.candidate,d.n>0,d.ev_net>0,d.delta_atr>0,d.n>=30,(d.pct_a>95)&(d.pct_b>95),
             d.rw_p<.10,d.q<.10,d.dsr_z>0,~d.asset.str.startswith("@") | (d.members>=2)]
    left = l.candidate.copy()
    rows=[]
    for name,gate in zip(STEPS,tests):
        passed=left & gate
        rows.append(dict(step=name, remaining=int(passed.sum()), excluded=int((left & ~passed).sum()),
                         meets_alone_among_candidates=int((l.candidate & gate).sum())))
        left = passed
    assert int(left.sum())==int(l.label.isin(["PASS","ISOLATED"]).sum())
    return pd.DataFrame(rows)


def release(root, directory, desk=None):
    tables, labels = open_tables(root,directory)
    folder = root / "summary"
    x=tables["holdout"]
    # Keep grades and availability for all keys but expose no excluded holdout search table.
    csv(labels,directory / "labels.csv.gz")
    selected = x[labels.candidate].copy()
    selected["label"] = labels.loc[selected.index,"label"]
    for field,delta in [("atr_mean","delta_atr"),("unit_mean","delta_unit"),("ev_net","delta_ev")]:
        selected["control_"+field] = selected[field]-selected[delta]
    csv(selected,directory / "cells_holdout.csv.gz")
    csv(counts(tables,labels),directory / "label_counts.csv")
    csv(gates(x,labels),directory / "gate_counts.csv")
    csv(medians(tables,labels),directory / "medians.csv")
    csv(pd.concat([read(folder / f"spa_{s}.csv").assign(split=s) for s in SPLITS],
                  ignore_index=True),directory / "spa.csv")
    current(root / "inputs",directory,tables,labels,desk)
    return tables,labels


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--directory",type=Path,default=HERE)
    p.add_argument("--desk",type=Path)
    release(**vars(p.parse_args()))
