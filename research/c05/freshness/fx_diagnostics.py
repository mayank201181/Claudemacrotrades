"""Analyze captured hourly inputs by required slot. No quote values on stdout."""

import csv
import sys
from pathlib import Path

import pandas as pd
from technicals import feeds


def slots(frame, target, prefix):
    eligible = frame.reindex(target).dropna(subset=feeds.OHLC)
    return {
        f"{prefix}_n": len(eligible),
        f"{prefix}_missing_ny": " ".join(x.strftime("%a-%H") for x in target.difference(frame.index)),
        f"{prefix}_blank_ny": " ".join(
            x.strftime("%a-%H") for x in target.intersection(frame.index).difference(eligible.index)
        ),
    }


def main(cache):
    with (cache / "coverage.csv").open() as f:
        records = list(csv.DictReader(f))
    writer = None
    for r in records:
        if r["instrument_type"] != "spot_fx" or r["status"] == "fresh":
            continue
        symbol = r["asset"]
        end = pd.Timestamp(r["expected"], tz="America/New_York") + pd.Timedelta(hours=17)
        target = pd.date_range(end=end - pd.Timedelta(hours=1), periods=24, freq="h")
        download = feeds.yahoo_frame(symbol, cache, True, carry_quiet=False)[0]
        carried = feeds.fill_quiet_hours(download)
        try:
            native = feeds.duka_frame(symbol, cache)
        except ValueError:
            native = pd.DataFrame(columns=feeds.OHLC, index=pd.DatetimeIndex([], tz="UTC"))
        row = dict(
            asset=symbol,
            expected=r["expected"],
            latest=r["state_last"],
            selected="duka" if r["source"].startswith("Dukascopy") else "yahoo",
            **slots(native, target, "duka"),
            **slots(download, target, "yahoo"),
            yahoo_n_after_carry=slots(carried, target, "yahoo")["yahoo_n"],
        )
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
