"""Verify the frozen rates identifiers against the source instrument directory."""
import argparse
import csv
from pathlib import Path

from technicals.yield_feed import BONDS

COUNTRY = {"US": "U.S.", "DE": "Germany", "JP": "Japan", "UK": "U.K.", "AU": "Australia"}


def check(raw):
    with (raw / "yields" / "id_catalog.csv").open() as src:
        lookup = {row["name"]: row for row in csv.DictReader(src)}
    results = []
    for symbol, (ident, zone, _) in BONDS.items():
        row = lookup[COUNTRY[symbol[:2]] + " " + symbol[2:]]
        assert int(row["id"]) == ident, (symbol, ident, row)
        results.append((symbol, ident, zone, "https://www.investing.com/rates-bonds/" + row["tag"]))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    for result in check(p.parse_args().raw):
        print(*result, sep="\t")
