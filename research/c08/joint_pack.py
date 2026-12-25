"""Build compact CSV sources and the hash index for the three flat joint tables.

Every input is an aggregate count or a derived statistic. No prices. The inverse
and all count-to-rate arithmetic live in the standard-library export_joint.py.
"""
from __future__ import annotations

import csv
import json
import lzma
import zipfile

import numpy as np
import pandas as pd

from joint_screen import scored
from joint_freeze import GRIDS, OUT, verify_v2
from snapshots import ROOT, STUDY, sha
from export_joint import PACKED, TARGETS, SOURCES, RATES, emit, derive

# In a source CSV each record contains a field name followed by observations.
# Chunking by row number bounds peak memory. The transpose improves XZ ratios.
CHUNK = 131072
KEY = ["pair", "driver", "tenor", "dir_a", "dir_b"]
ATTR = ["strike_a", "strike_b", "unit_b", "preferred_b", "target_a"]


def decorate(name, z):
    if name=="desk":
        import panel
        z["dir_a"] = z.direction
        z["dir_b"] = [panel.activity_sign(i, e) for i, e in zip(z.instrument,z.event)]
        rate = z.proxy.str.endswith("2Y",na=False)
        z["strike_a"] = np.where(rate, 25, 5)
        z["unit_a"] = np.where(rate, "bp", "%")
        # Keep one set of CI headings across all sections.
        z = z.rename(columns={"dJ_lo":"joint_lo","dJ_hi":"joint_hi","dX_lo":"correl_lo","dX_hi":"correl_hi"})
    if name=="paths":
        rho = pd.read_csv(ROOT/"fx_regime_corr.csv", usecols=["pair","driver","instrument"])
        quotes = pd.read_csv(OUT/"regime.csv", usecols=["rho_id","tenor","dir_a","dir_b",*ATTR])
        terms = quotes.join(rho,on="rho_id").drop(columns="rho_id").drop_duplicates()
        z = z.merge(terms.rename(columns={"instrument":"driver_instrument"}),on=KEY,how="left",
                    sort=False, validate="m:1", indicator=True)
        assert z["_merge"].eq("both").all()
        z = z.drop(columns="_merge")
        z["n_full"] = z["n_windows_full"]
    return z


def compact(name):
    z = decorate(name, scored(name))
    assert z.status.eq(STUDY).all()
    if name in ("regime","tail","desk"):
        # Sufficient statistics exactly determine J, I, X and their changes.
        for row in z.dropna(subset=["n_full"]).iloc[::251].to_dict("records"):
            values = {k:str(int(v)) for k,v in row.items()
                      if k in ("n_full","n_windows","a_full","b_full","j_full","a_cond","b_cond","j_cond")}
            derive(name, values)
            for k in RATES:
                if k in row:
                    assert (not values[k] and pd.isna(row[k])) or abs(row[k]-float(values[k]))<5e-12, (name,k,row)
        z = z.drop(columns=list(RATES), errors="ignore")
    # Coefficients and placebo fields are for display. Counts and signs are exact.
    # Retain extra digits for changes of means and ranks used in the BH replay.
    for k in z.select_dtypes("float"):
        digits = (10 if k in RATES or k in ("p","p_j","q","q_j") else
                  9 if k.startswith(("precision","hit_rate","false_alarm","placebo_precision","placebo_hit")) else
                  4 if k in ("joint_lo","joint_hi","correl_lo","correl_hi") else 5)
        z[k] = z[k].map(("{:."+str(digits)+"g}").format, na_action="ignore")
    return z.fillna("")


def write_fact(name):
    z = compact(name)
    path = OUT/SOURCES[name]
    path.parent.mkdir(parents=True,exist_ok=True)
    with lzma.open(path,"wt",encoding="utf-8",newline="",preset=8 | lzma.PRESET_EXTREME) as target:
        writer = csv.writer(target,lineterminator="\n")
        for start in range(0,len(z),CHUNK):
            batch = z.iloc[start:start+CHUNK]
            for k in z.columns:
                writer.writerow([k,*batch[k].tolist()])
            writer.writerow([])
    print(name,len(z),path.stat().st_size,flush=True)
    return {"rows":len(z),"fields":list(z),"sha256":sha(path)}


def legacy():
    # Receipt for the same v1 slots under the larger family. Original p-values
    # retain full precision here, including any missing entries.
    dest = ROOT/"joint_v1_screen.csv.xz"
    with lzma.open(dest, "wt", newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["status","grid","rho_id","p","q","bh10"])
        for name in GRIDS:
            with np.load(OUT/(name+"_screen.npz")) as arr:
                for i,(p,q,bh) in enumerate(zip(arr["p"],arr["q"],arr["bh10"])):
                    w.writerow([STUDY,name,i,"" if np.isnan(p) else p,format(q,".10g"),bh])


def bundle():
    """One portable archive. The executable module is the reviewed exporter."""
    note = ("C08 DESCRIPTIVE study. Use python3 C08_tables.zip without unzipping.\n"
            "The only dependency is Python 3 with its standard lzma module.\n"
            "All eight CSVs are written alongside the ZIP and checked by SHA-256.\n"
            "Python also accepts the unzipped __main__.py. No network access.\n"
            "J is joint incidence, I the product of individual hit rates, X = J - I.\n"
            "See definitions_v2.md for support, references and limits.\n")
    with zipfile.ZipFile(ROOT/"C08_tables.zip","w") as archive:
        def put(name,data,method=zipfile.ZIP_DEFLATED):
            entry=zipfile.ZipInfo(name)
            entry.compress_type=method
            entry.external_attr=0o100644<<16
            archive.writestr(entry,data)
        put("README.txt",note.encode())
        put("__main__.py",(ROOT/"export_joint.py").read_bytes())
        for name in ("joint_tables.json","manifest_v2.json","definitions_v2.md"):
            put(name,(ROOT/name).read_bytes())
        for name in PACKED:
            put(name+".csv",(ROOT/(name+".csv")).read_bytes(),zipfile.ZIP_LZMA)
        for key in SOURCES.values():
            put(key,(OUT/key).read_bytes(),zipfile.ZIP_STORED)
    print("Portable bundle",sha(ROOT/"C08_tables.zip"))


def build():
    verify_v2()
    facts = {k:write_fact(k) for k in SOURCES}
    legacy()
    flatten(facts)


def flatten(facts):
    flat = {}
    for name, sections in TARGETS.items():
        path = ROOT/(name+".csv")
        count = emit(path,sections,facts,lambda key:(OUT/key).read_bytes())
        flat[name] = dict(rows=count,sha256=sha(path),bytes=path.stat().st_size)
        print(name,flat[name],flush=True)
    (ROOT/"joint_tables.json").write_text(json.dumps(
        dict(status=STUDY, facts=facts, tables=flat, v1_screen=sha(ROOT/"joint_v1_screen.csv.xz")),
        indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    build()
    bundle()
