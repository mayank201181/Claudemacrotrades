"""Pack the two audited result grids into an offline, self-contained reader."""
import argparse
import base64
import csv
import gzip
from itertools import groupby
import json
from pathlib import Path

from attention.forward import HORIZONS
from .conditions import TESTS
from .matrix import COLUMNS, HEAD
from .stats import COLUMNS as METRICS


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def groups(file):
    sequence = [(label, str(h)) for h in HORIZONS for label in TESTS]
    with gzip.open(file, "rt", newline="") as f:
        rows = csv.reader(f)
        if next(rows) != list(COLUMNS):
            raise ValueError("Unexpected matrix layout")
        for key, group in groupby(rows, lambda x: x[0]):
            block = list(group)
            # The browser restores labels and horizons by index. A permutation
            # of two rows must never silently put a result under another label.
            if (any(len(r) != len(COLUMNS) or r[:8] != block[0][:8] for r in block)
                    or [(r[8], r[9]) for r in block] != sequence):
                raise ValueError(f"Invalid cell layout for {key}")
            yield block


def encode(blocks):
    # Deduplicate the base, all events, and any repeated subsets in each cell.
    distinct = {}
    views = []
    for block in blocks:
        view = []
        for row in block:
            arms = []
            for i in range(len(HEAD), len(row), len(METRICS)):
                vector = tuple(row[i:i+len(METRICS)])
                arms.append(distinct.setdefault(vector, len(distinct)))
            view.append([*row[10:16], *arms])
        views.append(view)
    raw = compact([list(distinct), views]).encode()
    return base64.b64encode(gzip.compress(raw, compresslevel=5, mtime=0)).decode()


def build(work, output):
    catalog = []
    for file in sorted((work / "inclusive").glob("*.csv.gz")):
        print(file.name, flush=True)
        for primary, exact in zip(groups(file), groups(work / "exact" / file.name), strict=True):
            if primary[0][:8] != exact[0][:8]:
                raise ValueError("Mismatched populations")
            n = int(primary[0][len(HEAD) + 3 * len(METRICS)])
            catalog.append([*primary[0][:8], n, encode((primary, exact)) if n else ""])
    template = Path(__file__).with_name("explorer.html").read_text()
    output.write_text(template.replace("/*TESTS*/", compact(TESTS)).replace("/*METRICS*/", compact(METRICS))
                      .replace("/*COLUMNS*/", compact(COLUMNS)).replace("/*DATA*/", compact(catalog)), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    build(**vars(p.parse_args()))
