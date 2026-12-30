"""Run once before analysis. Fetches and validates methodology and public inputs."""
from __future__ import annotations

import argparse

import pandas as pd

if __package__:
    from .options_fetch import Inputs, OUT, WORK
    from .options_iv import volatility
    from .options_cot import positioning
else:
    from options_fetch import Inputs, OUT, WORK
    from options_iv import volatility
    from options_cot import positioning


def build(offline=False):
    source = Inputs(offline=offline)
    audit = volatility(source) + positioning(source)
    cols = ["kind", "market", "index", "basis", "first", "last", "n",
            "zone", "cuts", "tenor", "quote_sign", "estimated_clock", "stale_omissions",
            "qa_n", "qa_match", "qa_early", "same_as_later_daily"]
    pd.DataFrame(audit)[cols].sort_values(["kind", "market", "index"]).to_csv(
        OUT / "options_coverage.csv", index=False, float_format="%.0f")
    source.save()


def check_cuts(work=WORK):
    """Compare only the dated clock fields, never market prices or outcomes."""
    fields = ["date", "zone", "cut"]
    source = pd.read_csv(work / "iv.csv", usecols=fields+["market", "index"])
    sync = source["index"].str.endswith("_CASH") | source["index"].eq("VVIX")
    for market, rows in source.loc[sync].groupby("market"):
        bars = pd.read_csv(work / "bars" / (market + ".csv"), usecols=fields)
        joint = rows.merge(bars, on="date", how="left",
                           suffixes=("_iv", "_market"), validate="many_to_one")
        if (joint.zone_iv.ne(joint.zone_market) | joint.cut_iv.gt(joint.cut_market)).any():
            raise ValueError(f"Missing or late synchronous mark for {market}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--check-cuts", action="store_true", help="Compare to completed bar calendars")
    args = parser.parse_args()
    if args.check_cuts:
        check_cuts()
    else:
        build(args.offline)
