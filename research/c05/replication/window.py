"""Quantify ambiguity in 'drops out once it has reversed' on the 3-bar board."""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from compare import DAYS, reference_cards, votes
from oracle import Reference, weekly

DIRECTION = {"bull":1, "bear":-1, "neutral":0}


def no_revival(studies, oracle, i):
    families = set()
    for spec in studies:
        _, states, events = oracle.studies[spec["id"]]
        sign = {k:DIRECTION[m["side"]] for k,m in spec["flags"].items()}
        for kind, fired in events.items():
            start = max(0, i-2)
            positions = np.flatnonzero(fired[start:i+1])
            if not len(positions):
                continue
            after = slice(start+positions[-1]+1, i+1)
            opposite = -sign[kind]
            if opposite and (np.any(states[after] == opposite) or
                             any(f[after].any() for k,f in events.items() if sign[k] == opposite)):
                continue
            families.add(spec["family"])
            break
    return len(families)


def run(snapshot, source):
    doc = json.loads((snapshot/"indicators.json").read_bytes())
    stats = {tf:Counter() for tf in ("D","W")}
    for md in doc["assets"]:
        asset = md["id"]
        path = source/(asset+".csv")
        if not path.exists() or not md["daily"]:
            continue
        day = pd.read_csv(path, parse_dates=["date"], index_col="date").loc[:md["daily"]]
        if len(day)<DAYS:
            continue
        day.attrs.update(asset=asset,asset_class=md["group"])
        for tf,bars in (("D",day),("W",weekly(day,md["weekly"]) if md["weekly"] else day.iloc[:0])):
            if not len(bars):
                continue
            ref = Reference(bars, tf)
            count = stats[tf]
            for i in range(max(0,len(bars)-DAYS),len(bars)):
                cards = reference_cards(ref, doc["studies"], i)
                actual = votes(cards, doc["studies"])
                count["n"] += 1
                count["default_vs_one_bar"] += int(actual["fresh"] != actual["fresh1"])
                gap = actual["fresh3"]-no_revival(doc["studies"], ref, i)
                count["latest_v_permanent"] += int(gap != 0)
                count["max_abs_families"] = max(count["max_abs_families"],abs(gap))
                if bars.index[i].date().isoformat() == md["daily" if tf=="D" else "weekly"]:
                    public = doc["confluence"][tf][asset]
                    count["same_date"] += 1
                    count["same_date_published_equals_replay"] += int(public["fresh3"] == actual["fresh3"])
                    count["same_date_default_vs_one_bar"] += int(public["fresh"] != public["fresh1"])
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("snapshot","source","out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    args.out.write_text(json.dumps(run(args.snapshot,args.source), indent=2)+"\n")
    print(args.out.read_text())
