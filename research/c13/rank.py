"""Reproduce the descriptive comparisons in study.md from forward_table.csv.

    python -m research.c13.rank [path/to/results]
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from attention.forward import BANDS, HORIZONS
from .aggregate import IDENTITY


def compare(rows):
    """One row per eligible cell, before choosing one band for each row type."""
    stats = {h: rows[rows.h == h].set_index("cell", verify_integrity=True).sort_index()
             for h in HORIZONS}
    cells = stats[5][list(IDENTITY)].copy()
    cells["band"] = pd.Categorical(cells.band, BANDS, ordered=True)
    for h, s in stats.items():
        cells[f"n{h}"] = s.n
        cells[f"med{h}"] = s["median"]
        cells[f"read{h}"] = s["read"]
        cells[f"gap{h}"] = s["median"] - s.base_median
    for k in ("entry_dates", "first_med", "second_med", "first_n", "second_n"):
        cells[k] = stats[5][k]
    cells = cells[(cells.band != "<60") & (cells[["n2", "n5", "n10"]].min(axis=1) >= 20)].copy()
    cells["consistent"] = np.where((cells.read2 == cells.read5) & (cells.read5 == cells.read10),
                                   cells.read5, "mixed")
    cells["both_halves"] = True
    for h, s in stats.items():
        signs = np.sign(cells[f"med{h}"])
        for half in ("first_med", "second_med"):
            cells["both_halves"] &= signs == np.sign(s.loc[cells.index, half])
    gaps = cells[["gap2", "gap5", "gap10"]]
    # The smallest common shift across all three horizons is zero if the
    # differences change sign. The largest shift measures the worst departure.
    common = (gaps.min(axis=1) > 0) | (gaps.max(axis=1) < 0)
    cells["minimum"] = gaps.abs().min(axis=1).where(common, 0.)
    cells["maximum"] = gaps.abs().max(axis=1)
    return cells


def leaders(cells, count=10):
    """Choose bands on count alone. Prefer a lower score band for a tie."""
    types = cells.sort_values(["n5", "band", "cell"], ascending=[False, True, True])
    types = types.drop_duplicates(list(IDENTITY[:-1]))
    return types.nlargest(count, "minimum"), types.nsmallest(count, "maximum")


def main(folder):
    cells = compare(pd.read_csv(folder / "forward_table.csv", low_memory=False))
    print(pd.crosstab(cells.tab, cells.consistent, margins=True))
    print("5d reads\n", cells.read5.value_counts())
    print("Distinct types", len(cells.drop_duplicates(list(IDENTITY[:-1]))))
    columns = [*IDENTITY, "n2", "n5", "n10", "entry_dates", "med2", "med5", "med10",
               "first_n", "first_med", "second_n", "second_med",
               "read2", "read5", "read10", "both_halves"]
    steady = cells[cells.consistent.isin(("continuation", "reversal"))]
    high, low = leaders(cells)
    for label, group in (("Same directional read", steady), ("Largest common shifts", high),
                         ("Smallest departures", low)):
        print(label)
        print(group[columns].to_string(float_format=lambda v: f"{v:+.3f}"))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
