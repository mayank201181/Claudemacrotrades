"""Post-run reconciliation only. Never constructs or rescales study signals."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def compare_windows(folder, blind):
    tests = pd.read_csv(folder/"tests.csv").set_index("id")
    prices = pd.read_csv(folder/"market_z.csv.gz", usecols=["date", "market", "z"])
    gas = prices[prices.market == "NG_1_6"].copy()
    gas["date"] = gas.date.str[:10]
    gas = gas.set_index("date").z
    fields = ["id", "date", "entry", "exit", "net", "y", "cost", "z", "excess"]
    matched = []
    for block in pd.read_csv(folder/"cases.csv.gz", usecols=fields, chunksize=60000):
        matched.append(block.loc[block.id.isin([3104, 3105])])
    c = pd.concat(matched).sort_values("date")
    ledger = pd.DataFrame(index=pd.Index(blind["triggers"], name="date"))
    ledger["z"] = gas.reindex(ledger.index)
    assert ledger.z.le(-2).all()
    for h, index in [(5, 3104), (20, 3105)]:
        result = blind["h"+str(h)]
        m = tests.loc[index]
        g = c[c.id == index].set_index("date")
        assert m.signal == "fall_back" and m.target == "NG_1_6" and m.horizon == h
        assert len(ledger) == m.anchors
        assert list(g.index) == result["event_dates"]
        assert list(ledger.index.difference(g.index)) == result["unusable_triggers"]
        events = pd.DataFrame(result["events"]).set_index("anchor")
        assert np.array_equal(g.entry, events.entry) and np.array_equal(g.exit, events.exit)
        assert np.allclose(g.z, events.z, rtol=0, atol=1e-7)
        assert np.array_equal(g.net.gt(0), events.net_hit)
        assert np.allclose(g.cost, .036*(1+events.rolls))
        groups = int(len(g)-(g.entry < g.exit.shift()).sum())
        assert groups == result["all"]["connected_groups"]
        for prefix, period, sub in [("", "all", g), ("pre_", "through_2018", g[g.index < "2019"]),
                                    ("post_", "from_2019", g[g.index >= "2019"])]:
            values = result[period]
            assert len(sub) == values["count"] == m[prefix+"n"]
            assert values["ordinary_count"] == m[prefix+"normal_n"]
            for name, forward in [("gross_median", "median"), ("ordinary_median", "normal"),
                                  ("net_median", "net")]:
                assert np.isclose(values[name], m[prefix+forward], rtol=0, atol=1e-8), (h, period, name)
            assert values["net_hits"] == int(sub.net.gt(0).sum())
            assert values["net_ties"] == int(sub.net.eq(0).sum())
            assert np.isclose(100*values["net_hits"]/len(sub), m[prefix+"hit_pct"], rtol=0, atol=1e-6)
            edge = result["net_excess_medians"]["pooled_against_own_era" if not prefix else period]
            assert np.isclose(edge, m[prefix+"edge"], rtol=0, atol=1e-8)
        for field in ["entry", "exit", "rolls", "net_hit"]:
            ledger[f"h{h}_{field}"] = events[field]
        ledger[f"h{h}_net_zero"] = g.net.eq(0)
    states = json.loads((folder/"energy_state.json").read_text())
    winter = blind["winter"]
    for code, name in [("NG", "ng_jan_feb_usd_per_mmbtu"), ("TTF", "tg_jan_feb_eur_per_mwh")]:
        item = next(i for i in states["spreads"] if i["spread"] == code+"_JF")
        assert item["mark_date"] == winter["as_of"] and np.isclose(item["current"], winter[name])
        assert abs(item["current"]-winter["positive_volume_alias_spreads"][code]) < .00001
        if code == "NG":
            assert np.isclose(item["percentile"], winter["ng_percentile"])
            assert item["seasonal_n"] == winter["ng_seasonal_n"]
    return ledger


def differences(before, after):
    old = pd.read_csv(before/"tests.csv").set_index("id")
    new = pd.read_csv(after/"tests.csv").set_index("id")
    for field in ("family", "signal", "target", "horizon", "start", "direction", "classes", "unit", "rt"):
        assert old[field].equals(new[field])
    delta = pd.DataFrame(index=old.index)
    fields = ["anchors", "n", "pre_n", "post_n", "hit_pct", "base_pct", "median", "oriented",
              "net", "edge", "pre_edge", "post_edge", "matched_edge", "stat", "p", "q",
              "fdr", "split", "beat_match", "grade"]
    for key in fields:
        a, b = old[key], new[key]
        changed = ~((a == b) | (a.isna() & b.isna()))
        if changed.any():
            delta["before_"+key] = a.where(changed)
            delta["after_"+key] = b.where(changed)
            print(key, int(changed.sum()))
    return delta.dropna(how="all")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("blind", type=Path, help="Original stdout of independent.py")
    p.add_argument("--before", type=Path, help="Ledger from the uncorrected freeze, if available")
    args = p.parse_args()
    verified = compare_windows(args.folder, json.loads(args.blind.read_text()))
    verified.to_csv(args.folder/"independent_dates.csv", float_format="%.9g")
    print("All blind figures and completed event dates agree.")
    if args.before is not None:
        audit = differences(args.before, args.folder)
        audit.to_csv(args.folder/"numerical_audit.csv.gz", float_format="%.10g",
                     compression={"method": "gzip", "mtime": 0})
