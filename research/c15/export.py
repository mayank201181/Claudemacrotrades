"""Export only the nominal historical regime summaries a native C11 row can identify.

Run from the research checkout with an explicit output path in the separate
live checkout. The archive retains all comparisons including unsupported ones.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import csv
import json
from pathlib import Path

from attention import forward
from research.c14.prices import AS_OF
from . import prepare, shuffle


def eligible(row):
    if row["kind"] != "regime" or row["cohort"] != "extreme":
        return False
    if row["assessment"] != "worth a look":
        return False
    side = int(row["direction"])
    read = row["consistent"]
    if (date.fromisoformat(row["entry_last"]).isoformat() != row["entry_last"] or row["entry_last"] > AS_OF
            or row["tab"] not in forward.TABS or row["role"] not in forward.ROLES or side not in (-1, 1)
            or row["unit"] not in forward.UNITS or row["band"] not in forward.BANDS[1:]
            or row["label"] not in prepare.STATES[row["family"]]
            or row["test"] not in ["all", *prepare.TESTS] or read not in forward.READS[2:]
            or int(row["draws"]) != shuffle.DRAWS or not 475 < int(row["beats"]) <= shuffle.DRAWS):
        raise ValueError("Invalid C15 nominal row")
    for h in map(str, forward.HORIZONS):
        if (row["read" + h] != read or not 20 <= int(row["dates" + h]) <= int(row["n" + h])
                or int(row["first_n" + h]) + int(row["second_n" + h]) != int(row["n" + h])):
            raise ValueError("Missing dates or inconsistent read")
        for name in ("median", "first_median", "second_median"):
            median = float(row[name + h])
            if (not forward.number(median) or not median or
                    (median * side > 0) != (read == "continuation")):
                raise ValueError("Contradictory halves")
    return True


def table(source):
    cells = defaultdict(list)
    seen = set()
    with source.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not eligible(row):
                continue
            key = forward.key(row[k] for k in ("tab", "metric", "signal", "direction", "role", "unit", "band"))
            identity = key, row["family"], row["label"], row["test"]
            if identity in seen:
                raise ValueError("Duplicate live comparison")
            seen.add(identity)
            cells[key].append(dict(series=int(row["series"]), cut=int(row["cut"]), family=row["family"],
                state=row["label"], test=row["test"], n=int(row["n5"]), dates=int(row["dates5"]),
                median=float(row["median5"]), read=row["consistent"], beats=int(row["beats"]),
                last_entry=row["entry_last"],
                comparable=row["comparable"] == "True"))
    if not cells:
        raise ValueError("No native regime summary eligible for a live table")
    for rows in cells.values():
        rows.sort(key=lambda r: (r["cut"], r["test"]))
    return dict(v=1, as_of=AS_OF, cells=dict(sorted(cells.items())))


def build(root, dest):
    data = table(root / "diagnostics.csv")
    # A single line per C13 group makes a change in a future edition reviewable.
    entries = ",\n".join("  " + json.dumps(key) + ":" + json.dumps(rows, allow_nan=False, separators=(",", ":"))
                         for key, rows in data["cells"].items())
    raw = '{"v":1,"as_of":"' + data["as_of"] + '","cells":{\n' + entries + '\n}}\n'
    if json.loads(raw) != data:
        raise ValueError("Table serialization changed contents")
    dest.write_text(raw, encoding="ascii")
    print(len(data["cells"]), "row types,", sum(map(len, data["cells"].values())), "comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="results folder in the data checkout")
    parser.add_argument("dest", type=Path, help="path to attention/regime_table.json in the draft checkout")
    build(**vars(parser.parse_args()))
