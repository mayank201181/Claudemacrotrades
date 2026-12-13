"""Read-only audit of restored private CNH snapshots. No quotes in the receipt or logs."""
import argparse
import csv
import json
from pathlib import Path

from hybrid.duka_guard import LEVELS, capture, stored


def inspect(technicals, hybrid, vol):
    """Check the actual panel and daily endpoints, independently of their usual filtered readers."""
    report = {}
    locations = {"Technicals": technicals / "bars", "Technicals overlay": technicals / "states",
                 "Hybrid NY17": hybrid / "ny17",
                 "Hybrid closes": hybrid / "series", "Vol": vol / "ohlc"}
    for name, directory in locations.items():
        report[name] = {}
        for symbol in sorted(LEVELS):
            path = directory / (symbol + ".csv")
            if not path.is_file():
                report[name][symbol] = {"available": False}
                continue
            with path.open(newline="") as stream, capture() as events:
                count, bad_close = 0, []
                for row in csv.DictReader(stream):
                    count += 1
                    values = tuple(float(row[k]) if row.get(k) else None
                                   for k in ("open", "high", "low", "close"))
                    if not stored(symbol, row["date"], values):
                        if not stored(symbol, row["date"], (None, None, None, values[3])):
                            bad_close.append(row["date"])
                report[name][symbol] = {"available": True, "checked": count,
                                        "rejected": events, "bad_close": bad_close}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("technicals", "hybrid", "vol", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Select a new private receipt outside the checkout")
    result = inspect(args.technicals, args.hybrid, args.vol)
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)


if __name__ == "__main__":
    main()
