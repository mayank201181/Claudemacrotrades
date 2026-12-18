"""Expand one C15 series from the published CSV grid, including thin arms."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import csv
import gzip
from itertools import combinations
import lzma
from pathlib import Path
import re
import sys

SUFFIXES = [*"1234567", *("+".join(k) for k in combinations("1234567", 2)), "3+"]
TESTS = ["all", *(mode + k for mode in "ie" for k in SUFFIXES)]
HORIZONS = ("2", "5", "10")
CELL = "series cell tab metric signal direction role unit band cohort part".split()
CUT = "cut kind family label start end stub".split()
ARM = ("n dates up down hit_pct mean median mfe mae date_median read date_read "
       "start second_start end first_n first_dates first_median second_n second_dates second_median").split()
REQUIRED_ARM = set(ARM) - {"start", "second_start", "end"}
BASE = "n up down mean q25 median q75 mfe mae contracts absent".split()
NULL = "draws gap beats beats2 beats5 beats10 null_consistent null_as_strong".split()
ZERO = dict.fromkeys("n dates up down first_n first_dates second_n second_dates".split(), "0")
ZERO.update(read="thin", date_read="thin")
NO_BASE = dict.fromkeys("n up down contracts absent".split(), "0")
BLOCKS = {"with": ARM, "without": ARM, "all": ARM, "base": BASE}
FIELDS = (CELL + CUT + ["test", "arm", "other", "h", "unknown_n"] +
          [f"{name}_{k}" for name, cols in BLOCKS.items() for k in cols] +
          NULL + ["shuffle_pct", "horizon_pct"])


def _index(paths, keys, columns, *, prefix=""):
    """Keep only the selected series. C++ grid records start with unquoted series,cut."""
    result = {}
    for path in paths:
        opener = {".gz": gzip.open, ".xz": lzma.open}.get(path.suffix, open)
        with opener(path, "rt", encoding="utf-8", newline="") as stream:
            header = next(csv.reader(stream), [])
            if prefix and header[:2] != ["series", "cut"]:
                raise ValueError(f"{path}: expected leading series,cut columns")
            missing = set(keys).union(columns).difference(header)
            if missing or len(header) != len(set(header)):
                raise ValueError(f"{path}: duplicate header or missing fields {sorted(missing)}")
            lines = (line for line in stream if line.startswith(prefix)) if prefix else stream
            for values in csv.reader(lines, strict=True):
                if len(values) != len(header):
                    raise ValueError(f"{path}: wrong row length at {values[:3]}")
                row = dict(zip(header, values))
                key = tuple(row[k] for k in keys)
                if key in result:
                    raise ValueError(f"{path}: duplicate key {key}")
                result[key] = row
    return result


def _get(index, *key):
    if key not in index:
        raise ValueError(f"Missing grid record {key}")
    return index[key]


def _scores(row, h):
    scores = {k: row.get(k, "") for k in NULL}
    scores.update(shuffle_pct="", horizon_pct="")
    draws = int(scores["draws"] or 0)
    if draws:
        for k in NULL[2:]:
            if not 0 <= int(scores[k]) <= draws:
                raise ValueError(f"Invalid null count {k}={scores[k]} for {draws} draws")
        scores["shuffle_pct"] = f"{100 * int(scores['beats']) / draws:.1f}"
        scores["horizon_pct"] = f"{100 * int(scores['beats' + h]) / draws:.1f}"
    return scores


def extract(root, series, *, cut=None, test=None, h=None):
    """Yield flat CSV dictionaries of strings. Omitted filters expand all populated cuts and tests."""
    root, series = Path(root), str(series)
    cells = _index([root / "cells.csv"], ["series"], CELL)
    cuts = _index([root / "cuts.csv"], ["cut"], CUT)
    if (series,) not in cells:
        raise ValueError(f"Unknown series {series}")
    cell = cells[series,]
    if cut is not None and (str(cut),) not in cuts:
        raise ValueError(f"Unknown cut {cut}")
    tagged = cell["cohort"] != "low"
    supported = TESTS if tagged else ["all"]
    if test is not None and test not in supported:
        raise ValueError(f"Unsupported test {test} for series {series}")
    if h is not None and str(h) not in HORIZONS:
        raise ValueError("Horizon must be 2, 5 or 10")
    tests = supported if test is None else [test]
    horizons = HORIZONS if h is None else [str(h)]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", cell["part"]):
        raise ValueError("Invalid grid partition")
    folder = root / "grid" / cell["part"]
    prefix = f"{series}," if cut is None else f"{series},{cut},"
    pairs = [k for t in TESTS[1:] for k in (t, t + "_no")]
    keys = _index([folder / "keys.csv.gz"], ["cut"], ["all", *pairs], prefix=prefix)
    arms, base, null = {}, {}, {}
    if keys:
        files = sorted(folder.glob("arms-*.csv.xz"))
        if files and (folder / "arms.csv.gz").exists():
            raise ValueError(f"Both compressed arm formats present in {folder}")
        arms = _index(files or [folder / "arms.csv.gz"], ["cut", "arm", "h"], REQUIRED_ARM, prefix=prefix)
        base = _index([folder / "base.csv.gz"], ["cut", "h"], BASE, prefix=prefix)
        null = _index([folder / "null.csv.gz"], ["cut", "arm"], NULL, prefix=prefix)

    # A missing cut has no observations. A missing positive arm in a populated cut is an error.
    selected = [(str(cut),)] if cut is not None else sorted(keys, key=lambda k: int(k[0]))
    for (c,) in selected:
        meta = _get(cuts, c)
        key = keys.get((c,), {})
        if key:
            valid = all(key[k].isdigit() for k in pairs) if tagged else all(key[k] == "" for k in pairs)
            if key["all"] != "1" or not valid:
                raise ValueError(f"Invalid arm keys for series {series}, cut {c}")
        for t in tests:
            a, b = key.get(t, "0"), key.get(t + "_no", "0")
            for horizon in horizons:
                yes, no, parent = [ZERO if arm == "0" else _get(arms, c, arm, horizon)
                                   for arm in (a, b, key.get("all", "0"))]
                daily = _get(base, c, horizon) if key else NO_BASE
                unknown = int(parent["n"]) - int(yes["n"]) - int(no["n"])
                if unknown < 0 or (a == b and a != "0"):
                    raise ValueError(f"Overlapping arms for series {series}, cut {c}, test {t}")
                row = {k: cell[k] for k in CELL}
                row.update({k: meta[k] for k in CUT})
                row.update(test=t, arm=a, other=b, h=horizon, unknown_n=str(unknown))
                for (name, cols), block in zip(BLOCKS.items(), (yes, no, parent, daily)):
                    row.update({f"{name}_{k}": block.get(k, "") for k in cols})
                row.update(_scores(null.get((c, a), {}) if a != "0" else {}, horizon))
                yield row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="folder containing cells.csv, cuts.csv and grid/")
    parser.add_argument("--series", type=int, required=True, help="unique series in cells.csv")
    parser.add_argument("--cut", type=int, help="cut from cuts.csv, including empty samples")
    parser.add_argument("--test", help="all = unconditional, i2 = inclusive 2, e1+2 = exact pair, e3+ = 3+ fully observed")
    parser.add_argument("--h", type=int, choices=(2, 5, 10), help="sessions")
    parser.add_argument("--output", type=Path, help="new CSV file (default stdout)")
    args = vars(parser.parse_args(argv))
    output = args.pop("output")
    try:
        rows = list(extract(**args))
        destination = output.open("x", encoding="utf-8", newline="") if output else nullcontext(sys.stdout)
        with destination as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, EOFError, lzma.LZMAError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
