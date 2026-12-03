"""Extract A49 reference execution costs from the supplied A33 package."""
from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

# Cash-price benchmarks share nominal quote units with the designated futures.
# No conversion from bond future price points to cash-yield bp is assumed.
MATCHES = {
    "SPX": ("S&P 500 E-mini (CME ES)", "20-24"), "N225": ("Nikkei 225 large (OSE)", "07-09"),
    "NIFTY": ("Nifty 50 onshore (NSE INR)", "09-15"), "HSI": ("Hang Seng (HKFE HSI)", "09-15"),
    "TAIEX": ("TAIEX (TAIFEX TX)", "09-15"), "ASX200": ("ASX SPI 200 (ASX 24 AP)", "07-09"),
    "WTI": ("NYMEX WTI future", "00-07"), "BRENT": ("ICE Brent future", "00-07"),
    "TLT": ("TLT", "20-24"),
}


def build(archive, destination):
    if Path(archive).suffix == ".zip":
        with ZipFile(archive) as package:
            costs = pd.read_csv(package.open("costs.csv"))
    else:
        costs = pd.read_csv(archive)
    valid = costs.loc[(costs.condition == "normal") & costs.rt_cost_price.notna()]
    matches = dict(MATCHES)
    for instrument in valid.loc[valid.module.eq("fx"), "instrument"].unique():
        if instrument.endswith(" spot") or instrument.endswith(" NDF 1M"):
            symbol = instrument.split()[0]
            if symbol not in matches or instrument.endswith(" spot"):
                matches[symbol] = (instrument, "00-07")
    output = []
    for symbol, (instrument, block) in sorted(matches.items()):
        all_rows = valid[valid.instrument == instrument]
        if all_rows.empty:
            continue
        candidates = all_rows[all_rows.block == block]
        selection = "normal block at reference entry"
        if candidates.empty:
            candidates = all_rows[all_rows.block == "09-15"]
            selection = "liquid Asia block proxy for missing reference block"
        if candidates.empty:
            continue
        row = candidates.iloc[0]
        output.append(dict(asset=symbol, instrument=instrument, block_sgt=row.block, round_trip_quote_units=row.rt_cost_price,
                           units=row.units, confidence=row.confidence, selection=selection, source=row.source))
    pd.DataFrame(output).to_csv(destination, index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("a33_zip", type=Path)
    ap.add_argument("destination", type=Path)
    args = ap.parse_args()
    build(args.a33_zip, args.destination)
