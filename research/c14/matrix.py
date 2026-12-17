"""Complete, rectangular C14 comparisons. One wide row per cell × condition × horizon."""
import argparse
import csv
import gzip
import io
import json
import math
from pathlib import Path

import numpy as np

from attention import forward
from research.c13.aggregate import IDENTITY
from . import conditions, sample, stats

ARMS = ("with", "without", "base", "all")
HEAD = ("cell", *IDENTITY, "test", "h", "unknown_n", "with_read", "without_read", "all_read",
        "base_matches_c13", "missing_contract_years")
COLUMNS = (*HEAD, *(arm + "_" + key for arm in ARMS for key in stats.COLUMNS))
PACK = ("n", "median_sd", "up", "down", "read", "without_n", "without_median_sd",
        "base_n", "base_median_sd")
EMPTY = stats.summarize(np.empty(0), np.empty((0, 3)))


def value(v):
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)):
        return format(v, ".8g") if math.isfinite(v) else ""
    return v


def vector(s):
    return tuple(value(s[col]) for col in stats.COLUMNS)


def pack(yes, no, base, read):
    def median(arm):
        return round(float(arm["median"]), 5) if arm["n"] else None
    return [yes["n"], median(yes), yes["up"], yes["down"], read,
            no["n"], median(no), int(base["n"]), median(base)]


def compare(dates, moves, membership, side, base):
    """Calculate each unique subset once. Exclude genuinely unknown observations from both arms."""
    cache = {b"": (EMPTY, "thin", vector(EMPTY))}

    def arm(select):
        token = np.packbits(select).tobytes() if select.any() else b""
        if token not in cache:
            s = stats.summarize(dates[select], moves[select])
            cache[token] = (s, stats.describe(s, side, base), vector(s))
        return cache[token]

    all_events, original, full = arm(np.ones(len(dates), dtype=bool))
    control = vector(base)
    for label, choices in zip(conditions.TESTS, membership.T, strict=True):
        yes, y, a = arm(choices == 1)
        no, n, b = arm(choices == 0)
        unknown = all_events["n"] - yes["n"] - no["n"]
        yield label, (unknown, y, n, original), (a, b, control, full), pack(yes, no, base, y)


def build(c13, work, exact=False, tabs=None):
    events, catalog = sample.events(c13, work)
    events = events.sort_values(["cell", "entry_date"], kind="stable")
    tags = sample.read(work, "tags.csv", "event")
    if not tags.index.is_unique or len(tags) != len(events):
        raise ValueError("Event count mismatch")
    tags = tags.loc[events.index]
    if not tags[["cell", "map", "entry_date", "band"]].equals(events[["cell", "map", "entry_date", "band"]]):
        raise ValueError("Tags refer to a different sample")
    membership = conditions.tests(tags[conditions.FLAGS].to_numpy(dtype="int8"), exact=exact)
    dates = sample.days(events.entry_date)
    returns = {h: sample.measurements(events, h) for h in forward.HORIZONS}
    positions = events.groupby("cell", sort=False).indices
    baseline = sample.read(work, "baseline.csv", ["cell", "h"]).to_dict("index")
    history = dict(version=1, h=5, as_of="2026-12-16", fields=PACK, cells={})
    output = work / ("exact" if exact else "inclusive")
    output.mkdir(exist_ok=True)
    for tab, types in catalog.groupby("tab"):
        if tabs and tab not in tabs:
            continue
        print(tab, len(types), flush=True)
        with (gzip.GzipFile(output / f"{tab}.csv.gz", "wb", compresslevel=5, mtime=0) as zipped,
              io.TextIOWrapper(zipped, encoding="utf-8", newline="") as out):
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(COLUMNS)
            for row in types.sort_index().itertuples():
                cell, *identity = row
                idx = positions.get(cell, np.empty(0, dtype=int))
                for h in forward.HORIZONS:
                    loc = idx[np.isfinite(returns[h][idx, 0])]
                    base = baseline[cell, h] if len(loc) else EMPTY
                    match = value(base.get("matches_c13"))
                    missing = base.get("missing_contract_years", 0)
                    comparisons = compare(dates[loc], returns[h][loc], membership[loc], row.direction, base)
                    for label, reads, values, packed in comparisons:
                        writer.writerow((cell, *identity, label, h, *reads, match, missing,
                                         *values[0], *values[1], *values[2], *values[3]))
                        if (not exact and h == 5 and label.isdigit() and packed[0] and
                                row.role not in ("leg_a", "leg_b", "yield", "equity")):
                            history["cells"].setdefault(forward.key(identity), {})[label] = packed
    if not exact and not tabs:
        (work / "catalyst_history.json").write_text(json.dumps(history, allow_nan=False, sort_keys=True,
                                                               separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("c13", "work"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--exact", action="store_true")
    parser.add_argument("--tabs", nargs="+")
    build(**vars(parser.parse_args()))
