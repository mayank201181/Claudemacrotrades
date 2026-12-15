"""Live manifest checks, dates and statistics only."""

import csv
import sys
from collections import Counter
from pathlib import Path

from technicals.daily import _late


def main(d):
    rows = list(csv.DictReader((d / "coverage.csv").open()))
    missing, fresh = _late(rows)
    print("n", len(rows), "missing classes", missing, "fresh", len(fresh))
    print(Counter((r["asset_class"], r["status"]) for r in rows))
    for r in rows:
        if r["status"] != "fresh":
            print(r["asset"], r["status"], r["last"], r.get("state_last"), r["source"].split(" -> ")[0])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
