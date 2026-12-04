"""Diagnose large FX wicks on frozen A49 bars. No changes to source or publication."""

import argparse
import csv
from pathlib import Path

from technicals.data import weekly_bars
from technicals.indicators import latest
from technicals.publish import load_frames


def measure(root):
    with (root / "coverage.csv").open() as src:
        coverage = list(csv.DictReader(src))
    for row in coverage:
        if not row["asset_class"].startswith("FX") or row["asset"] == "DXY":
            continue
        frames = load_frames(root, row)
        day = frames["D"]
        if day is None:
            continue
        top = day[["open", "close"]].max(axis=1)
        bottom = day[["open", "close"]].min(axis=1)
        high_wick = day.high > 1.5 * top
        low_wick = day.low < bottom / 1.5
        dates = day.index[high_wick | low_wick]
        if dates.empty:
            continue
        stressed = day.copy()
        stressed.loc[high_wick, "high"] = top[high_wick]
        stressed.loc[low_wick, "low"] = bottom[low_wick]
        for tf, actual in frames.items():
            if actual is None:
                continue
            alt = stressed if tf == "D" else weekly_bars(stressed, row["last_week"])
            baseline, counterfactual = latest(actual, tf), latest(alt, tf)
            changed, readings = [], []
            for study, cell in baseline.items():
                other = counterfactual[study]
                if (other["state"], other["flags"]) != (cell["state"], cell["flags"]):
                    changed.append(
                        f"{study}: {cell['state']} {cell['flags']} -> {other['state']} {other['flags']}"
                    )
                a, b = cell["reading"], other["reading"]
                if a is not None and b is not None and abs(a - b) > 0.05 * max(abs(a), 0.01):
                    readings.append(study)
            yield {
                "asset": row["asset"],
                "timeframe": tf,
                "large_wick_session_dates": "|".join(dates.strftime("%Y-%m-%d")),
                "sort_readings_changed_above_5pct": "|".join(readings),
                "states_or_fresh_flags_changed": "|".join(changed),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_root", type=Path)
    parser.add_argument("output_csv", type=Path)
    args = parser.parse_args()
    rows = list(measure(args.private_root))
    fields = [
        "asset",
        "timeframe",
        "large_wick_session_dates",
        "sort_readings_changed_above_5pct",
        "states_or_fresh_flags_changed",
    ]
    with args.output_csv.open("w", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} asset/timeframe diagnostic rows")


if __name__ == "__main__":
    main()
