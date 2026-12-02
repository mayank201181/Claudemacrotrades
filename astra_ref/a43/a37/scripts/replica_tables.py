"""Freeze the complete desk baseline tables from the same audit configuration and inclusive dates."""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import io
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hps.data import legacy_panel, load_prices
from hps.legacy import Leg, classify_regimes, co_mover_scan, dual_period_scan


def flatten(stats: dict, prefix: str) -> dict:
    out = {}
    for key,val in stats.items():
        if isinstance(val, tuple):
            out.update({prefix+key+"_lo":val[0],prefix+key+"_hi":val[1]})
        else:
            out[prefix+key] = val
    return out


def group(job: tuple) -> tuple[list,list,list]:
    a, years, asof = job
    px = legacy_panel(load_prices(ROOT/"data/prices.csv")).loc[:asof]
    meta = pd.read_csv(ROOT/"data_map.csv").set_index("id")
    rates = set(meta.index[meta.asset_class == "rates"])
    end = pd.Timestamp(asof)
    # Match audit inclusivity exactly at both end points.
    start = end-pd.DateOffset(years=years)
    current_date = end+pd.Timedelta(days=1)
    start_y = end-pd.DateOffset(years=1)
    name = a["asset"]
    args = (px.drop(columns=["DXY","VIX"],errors="ignore"),
            Leg(name,"above" if a["sign"]>0 else "below",a["move"],name in rates),
            a["tenor"],years,current_date,rates)
    component = lambda k: px.loc[start:, k] if k in px else pd.Series(index=px.loc[start:].index,dtype=float)
    regimes = classify_regimes(*[component(k) for k in ["DXY","VIX","US10Y","US2Y","SPX"]])
    available = regimes.dropna(thresh=3)
    regime_date = available.index[-1] if len(available) else end
    dual = dual_period_scan(*args, full_from=start)
    co = co_mover_scan(*args, regimes=regimes, regime_date=regime_date,
                       full_from=start, recent_from=start_y)
    rows, sy, m = [], [], []
    for n, tag in [(1,"table1"), (2,"table2")]:
        t = dual[tag]
        for _, r in t.iterrows():
            key = dict(anchor=name,years=years,tenor=a["tenor"],candidate=r.candidate,table=n)
            rows.append(dict(key,direction=r.direction,move=r.move,target_hr=r.target_hr,
                             divergence_pp=r.divergence_pp,**flatten(r.full,"full_"),
                             **flatten(r.recent,"recent_")))
            for year, g in r.years.items():
                sy.append(dict(key,start_year=year,windows=g["windows"],anchor_hits=g["anchor_hits"],
                               candidate_hits=g["candidate_hits"],both_hits=g["both_hits"]))
    for _, r in co.iterrows():
        common = dict(anchor=name, years=years,tenor=a["tenor"],candidate=r.candidate)
        m.append(dict(common,**{k:v for k,v in r.items() if k not in {"candidate","years","joint_ci"}},
                      joint_ci_lo=r.joint_ci[0],joint_ci_hi=r.joint_ci[1],regime_date=regime_date.date()))
        for year,g in r.years.items():
            sy.append(dict(common,table=3,start_year=year,windows=g["windows"],
                           anchor_hits=round(g["anchor_hr"]*g["windows"]),
                           candidate_hits=round(g["candidate_hr"]*g["windows"]),
                           both_hits=round(g["joint_hr"]*g["windows"]),
                           regime_windows=g["regime_windows"],
                           regime_both=round(g["regime_joint_hr"]*g["regime_windows"])))
    return rows, sy, m


def save(rows: list, dest: Path, columns: list[str]) -> None:
    frame = pd.DataFrame(rows).sort_values(columns)
    for k in ["regime_windows","regime_both"]:
        if k in frame:
            frame[k] = frame[k].astype("Int64")
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open("wb") as f, gzip.GzipFile(filename="",fileobj=f,mode="wb",compresslevel=9,mtime=0) as z:
        with io.TextIOWrapper(z,encoding="utf8",newline="") as h:
            frame.to_csv(h, index=False, float_format="%.10g",lineterminator="\n")


def compare_to_audit(output: Path) -> None:
    """Compare all output cells; only the CSV serialization tolerance is allowed."""
    audit = pd.read_csv(output/"audit_cells.csv")
    conditional = pd.read_csv(output/"replica_conditional.csv.gz")
    comovers = pd.read_csv(output/"replica_comovers.csv.gz")
    keys = ["anchor", "years", "candidate"]
    checks = []
    def compare(label: str, replica: pd.DataFrame, expected: pd.DataFrame, pairs: list[tuple[str,str]]) -> None:
        rr, aa = replica.set_index(keys), expected.set_index(keys)
        if not rr.index.is_unique or not aa.index.is_unique:
            raise ValueError("Duplicate scanner cells")
        missing = rr.index.symmetric_difference(aa.index)
        common = rr.index.intersection(aa.index)
        checks.append(dict(table=label, field="cell_universe", rows=len(common),
                           mismatches=len(missing), max_abs_difference=len(missing), tolerance=0))
        for x,y in pairs:
            left, right = rr.loc[common,x], aa.loc[common,y]
            delta=(left-right).abs()
            mismatch=(delta>1e-8) | (left.isna()!=right.isna())
            checks.append(dict(table=label, field=x, rows=len(common), mismatches=int(mismatch.sum()),
                               max_abs_difference=delta.max(), tolerance=1e-8))
    compare("table1", conditional[conditional.table==1], audit[audit.eligible_old.astype(bool)],
            [("full_cond_hr","old_hr"), ("full_windows","n_windows"), ("full_anchor_hits","anchor_hits"),
             ("full_both_hits","both_hits"), ("full_individual_hr","old_ind_hr"), ("move","old_move"),
             ("recent_windows","recent_n"), ("divergence_pp","divergence_pp")])
    compare("table2", conditional[conditional.table==2], audit[audit.t2_recent_hr.notna()],
            [("move","t2_move"), ("recent_cond_hr","t2_recent_hr"), ("full_cond_hr","t2_full_hr"),
             ("divergence_pp","t2_divergence_pp")])
    compare("co", comovers, audit,
            [("joint_hr","old_joint_hr"), ("regime_windows","old_regime_n"),
             ("regime_hr","old_regime_joint_hr"), ("regime_lift","old_regime_lift")])
    comparison = pd.DataFrame(checks)
    comparison.to_csv(output/"replica_audit_parity.csv",index=False,lineterminator="\n")
    if comparison.mismatches.sum():
        raise ValueError("Replica disagrees with empirical audit; inspect replica_audit_parity.csv")


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--out",type=Path,default=ROOT)
    p.add_argument("--compare-only",action="store_true")
    args=p.parse_args()
    if args.compare_only:
        compare_to_audit(args.out)
        return
    config=json.loads((ROOT/"audit_config.json").read_text())
    jobs=[(a,y,config["asof"]) for a in config["anchors"] if a["status"]=="scored" for y in config["lookbacks"]]
    rows, yearly, co = [], [], []
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for r,y,c in ex.map(group,jobs):
            rows.extend(r); yearly.extend(y); co.extend(c)
    key=["anchor","years","candidate"]
    save(rows,args.out/"replica_conditional.csv.gz",key+["table"])
    save(yearly,args.out/"replica_calendar_years.csv.gz",key+["table","start_year"])
    save(co,args.out/"replica_comovers.csv.gz",key)
    if (args.out/"audit_cells.csv").is_file():
        compare_to_audit(args.out)
    print(f"Conditional rows {len(rows)}, start-year rows {len(yearly)}, co-mover rows {len(co)}")


if __name__=="__main__":
    main()
