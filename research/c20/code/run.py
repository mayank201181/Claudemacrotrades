"""Build C20 tables from pinned public sources, including one joint test family."""
import argparse
import json
from pathlib import Path

import pandas as pd

from inputs import ASOF, CACHE, ROOT, TABLES, build
from lean_engine import KEY, evaluate, run_spec


def save(frame, path):
    frame.to_csv(path, index=False, float_format="%.9g")


def run(reload=False, only_market_input=False):
    if reload:
        t, x = build()
    else:
        t, x = (pd.read_csv(CACHE / f"{k}.csv") for k in ("events","features"))
    specs = json.loads((ROOT / "code/rules.json").read_text())
    panel, ledger = run_spec(t, x, specs, ASOF)
    if not (ledger.time_utc < ledger.time_utc_target).all():
        raise ValueError("Input not strictly earlier than target")
    assert (ledger.time_utc <= ASOF).all()
    save(panel, CACHE/"panel.csv")
    save(ledger, CACHE/"ledger.csv")
    historical = panel[panel.run.eq("all") & panel.surprise.notna()].copy()
    market = historical[~historical.model.str.endswith("_revised")]
    save(market[["release","time_utc","benchmark","surprise","sd","model","lean"]],
         CACHE/"market_events.csv")
    if only_market_input:
        return
    scores = evaluate(panel)
    for name, frame in scores.items():
        save(frame, TABLES/f"{name}.csv")
    live = panel[panel.run.eq("all") & (panel.time_utc > ASOF)].copy()
    save(live.merge(scores["grades"], on=KEY, validate="one_to_one"), TABLES/"live_models.csv")
    # The historical audit is derived only. Do not republish licensed raw calendars.
    audit = historical[historical.ready & historical.model.ne("unbiased")]
    save(audit[[*KEY,"time_utc","period","surprise","sd","raw","rule_sd","lean","correction",
                "hit","components","holiday","p","prior_calls"]], TABLES/"walk.csv")
    timings = ledger.groupby(["release","model","series","benchmark"]).agg(
        timestamps=("time_utc","count"),first_input=("time_utc","min"),last_input=("time_utc","max"))
    lead = (ledger.time_utc_target-ledger.time_utc).dt.total_seconds()/3600
    timings["min_lead_hours"] = lead.groupby([ledger[c] for c in timings.index.names]).min()
    save(timings.reset_index(),TABLES/"input_clocks.csv")
    today = ledger[(ledger.time_utc_target>ASOF) & ~ledger.model.str.endswith("_revised")]
    today = today.sort_values(["release","time_utc","series"]).drop_duplicates(["release","series"])
    save(today[["release","series","time_utc","period","actual","consensus","source"]],
         TABLES/"live_inputs.csv")
    print(f"{len(scores['placebo'])} pooled tests, {scores['placebo'].pass_10pct.sum()} pass")
    print(scores["grades"].groupby("grade").size())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reload", action="store_true", help="rebuild cached input matrices")
    parser.add_argument("--market-input-only", action="store_true")
    args = parser.parse_args()
    run(args.reload, args.market_input_only)
