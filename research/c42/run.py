"""Execute C42 from the preserved local public capture."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import gc
import multiprocessing as mp

import pandas as pd

import cards
import diagnostics
import events
from capture import OUT, WORK
from design import Design
from inference import offsets
from labels import Labels
from name_day import GROUPS
from panel import Panel
from score import Scores, save


def omission(drop):
    p, targets, draws = COMMON
    label = Labels(p, drop=drop)
    study = Design(p, label, targets, drop=drop)
    r = Scores(study, draws, full=False).evaluate()
    r["omit"] = drop
    r["named"] = int(label.named.sum())
    print("Reclassified without", drop, flush=True)
    return r.drop(columns=["what_looked_good", "what_broke", "what_remains"], errors="ignore")


def main(workers, only):
    global COMMON
    p = Panel()
    print("Built evening panel", flush=True)
    if only=="drops":
        calendar = pd.read_csv(OUT/"events.csv", keep_default_na=False)
    else:
        calendar = events.build(p.close, p.days)
    targets = events.targets(calendar,p.days)
    draws = offsets(p.n,p.split)
    if only!="drops":
        save(pd.DataFrame(draws,columns=["early","late"]),"shifts.csv")
        label = Labels(p)
        label.export(p,targets)
        cards.export(p,label)
        diagnostics.run(p,label,targets)
        print("Built names, cards, runs and splits",flush=True)
        study = Design(p,label,targets)
        print("Testing",len(study.tests),"predeclared comparisons",flush=True)
        results = Scores(study,draws).evaluate()
        print("Scored",len(results),"rows",flush=True)
        del study, label
        gc.collect()
    if only!="base":
        COMMON = (p,targets,draws)
        if workers>1:
            with ProcessPoolExecutor(max_workers=min(3,workers),mp_context=mp.get_context("fork")) as pool:
                reduced = list(pool.map(omission,GROUPS))
        else:
            reduced = list(map(omission,GROUPS))
        tests = list(pd.read_csv(OUT/"tests.csv").test)
        assert all(list(f.test)==tests for f in reduced)
        save(pd.concat(reduced,ignore_index=True),"class_drops.csv.gz")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--only",choices=["base","drops"])
    args = parser.parse_args()
    main(args.workers,args.only)
