"""Offline update for the December 2026 survey month. No network or Git."""
import argparse
from datetime import datetime, timezone
import numpy as np
import pandas as pd

from inputs import ROOT, TABLES
from live import calculate, load_state, forecast_gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=ROOT / "inputs.csv")
    parser.add_argument("--as-of", help="UTC or offset-aware cutoff, defaults to current UTC")
    parser.add_argument("--scenario", action="store_true", help="allow hypothetical scheduled prints")
    parser.add_argument("--own-sd", action="store_true", help="use the alternate forecast-SD threshold")
    parser.add_argument("--all", action="store_true", help="also show individual rules and revised histories")
    args = parser.parse_args()
    cutoff = pd.Timestamp(args.as_of if args.as_of else datetime.now(timezone.utc))
    if cutoff.tz is None:
        parser.error("Specify an offset or UTC Z in --as-of")
    try:
        data = pd.read_csv(args.csv)
        results = calculate(data,load_state(),cutoff,args.scenario)
        if args.own_sd:
            results = forecast_gate(results,pd.read_csv(TABLES/"own_live_bands.csv"))
    except (OSError,KeyError,ValueError) as exc:
        parser.error(str(exc))
    print("Hypothetical" if args.scenario else "Entered data through", cutoff.isoformat())
    if not args.scenario:
        missing = data.actual.isna() & (pd.to_datetime(data.release_utc,utc=True,format="mixed")<=cutoff)
        missed = data[missing & ~data.key.str.contains(".",regex=False)]
        if len(missed):
            print("Past scheduled time but missing |", ", ".join(missed.target+"."+missed.key))
    print("Alternate gate, half forecast SD" if args.own_sd else "Primary gate, half surprise SD")
    for t,name in [("M","Manufacturing"),("S","Services")]:
        group = results[results.target==t]
        row = group.iloc[0]
        ism = data[(data.target==t)&(data.key=="ISM")].iloc[0]
        if row.printed:
            delta = ism.actual - row.consensus
            print(f"{name} already printed {ism.actual:.2f} | surprise {delta:+.2f}. No pre-release forecast.")
            continue
        if not args.scenario and pd.Timestamp(ism.release_utc)<=cutoff:
            print(f"{name} past its scheduled release. No pre-release forecast.")
            continue
        print(f"{name} | poll {row.consensus:.2f} | ridge gate ±{row.threshold:.3f} | {row.stage} history")
        for h in group.itertuples():
            if not args.all and (h.vintage != "first" or h.model != "ridge"):
                continue
            label = f"  {h.vintage:7} {h.model:10}"
            if not np.isfinite(h.forecast):
                print(label,"unavailable")
                continue
            print(label,{-1:"BELOW",0:"NO LEAN",1:"ABOVE"}[h.side],
                  f"| raw {h.forecast:+.3f} | gate ±{h.threshold:.3f} | gated {h.adjusted:.2f}",
                  f"| P(above/equal/below) {h.p_up:.1%}/{h.p_flat:.1%}/{h.p_down:.1%}",
                  f"| OOS bin {h.oos_up:.0f}/{h.oos_flat:.0f}/{h.oos_down:.0f} of {h.oos_n:.0f}")
    print("Probabilities use historical forecast bands. Early replays hold the final historical poll fixed.")
    print("After a pending print, probabilities use the final pre-ISM calibration as a proxy.")


if __name__ == "__main__":
    main()
