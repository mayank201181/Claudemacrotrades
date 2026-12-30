"""Recompute the frozen study, using cached public input files outside git."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from .build_flows_stats import payload, emit
from .continuation import next_flows, duration, resolves
from .conversion import obtain
from .currency import currency_tables, references
from .inference import bh, grade, Placebo, SEED, ALPHA, N_DRAW
from .ledgers import (put, context_panels, snapshot, fingerprints, history_panel,
                      quiet_days, double_check)
from .match import design, regional
from .observations import dashboard_lines, monthly_lines, extend_history, WINDOWS, cut_date
from .prices import load_panel
from .study import all_events
from .verify_inputs import HERE, WORK, STATE, inputs


def fdr(results, *additional):
    """ONE family, including sparse specifications and the separate strict-FX diagnostic."""
    entries = [(r, "p", "q") for r in results]
    entries += [(r, "strict_p", "strict_q") for r in results if r["asset_class"] == "FX"]
    entries += [(r, "p", "q") for table in additional for r in table]
    q = bh([r[k] for r, k, name in entries])
    for (r, _, key), value in zip(entries, q):
        r[key] = float(value)
    for r in results:
        grade(r)
    return dict(seed=SEED, draws=N_DRAW, alpha=ALPHA, hypotheses=len(entries),
                eligible=sum(int(np.isfinite(r[k])) for r,k,_ in entries),
                accepted=int((q<=ALPHA).sum()), main=len(results),
                strict_fx=sum(r["asset_class"]=="FX" for r in results),
                additional=[len(z) for z in additional])


def run(work=WORK, out=HERE):
    started = time.perf_counter()
    inputs(work)
    out.mkdir(exist_ok=True, parents=True)
    state = json.loads((work/STATE).read_bytes())
    asof = cut_date(state)
    fx = obtain(state, work)
    panel = load_panel(work, asof)
    fingerprints(work,out)
    tab_lines = dashboard_lines(state,fx)
    tab = payload(state,tab_lines,panel)
    size = emit(tab, out/"flows_stats.json")
    snapshot(state,tab,tab_lines,panel,out)
    print(f"Dashboard payload {size} bytes",flush=True)
    if not (work/"monthly"/"extensions.csv").is_file():
        raise FileNotFoundError("Build public daily prefixes before the full research replay")
    lines = extend_history(tab_lines,work,fx)
    lines.update(monthly_lines(work,fx,asof))
    designs = {(k,w): design(line,w,panel) for k,line in lines.items() for w in WINDOWS[line.freq]}
    for w in (1,5,20,60):
        designs["kr_tw",w] = regional(designs, w, pair=True)
        designs["asia6",w] = regional(designs, w)
    designs["asia7",5] = regional(designs,5,japan=True)
    null = Placebo()
    print(f"Signals prepared in {time.perf_counter()-started:.1f}s",flush=True)
    primary, thin = all_events(designs,panel,null)
    print("Calculating calendar, continuation and beta checks",flush=True)
    flows, runs = next_flows(designs,panel,null)
    resolution = resolves(designs,panel,null)
    ref = references(work,panel)
    slopes = currency_tables(designs,panel,ref,null)
    official = double_check(designs,panel,null,ref,thin)
    counts = fdr(primary,flows,slopes,official,resolution)
    counts.update(as_of=state["built_at"], paired=sum(r["n"]>=3 for r in primary))
    (out/"inference.json").write_text(json.dumps(counts, indent=2)+"\n")
    results = pd.DataFrame(primary)
    put(results, out/"tests.csv")
    put(pd.DataFrame(thin),out/"thin.csv")
    put(pd.DataFrame(slopes),out/"currency.csv")
    put(pd.DataFrame(official),out/"fixing_sensitivity.csv")
    put(pd.DataFrame(flows),out/"next_flows.csv")
    put(pd.DataFrame(resolution),out/"resolution.csv")
    put(pd.DataFrame(runs),out/"runs.csv")
    put(pd.DataFrame(duration(runs,lines)),out/"endings.csv")
    put(context_panels(results),out/"calendar.csv")
    print("Writing dates and comparison paths",flush=True)
    history_panel(designs,panel,state,fx,out)
    quiet_days(designs,panel,state,fx,out)
    print(counts, results.grade.value_counts().to_dict(), flush=True)
    print(f"Completed in {time.perf_counter()-started:.1f}s")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    run(a.work, a.out)
