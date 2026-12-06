"""Compare source samples in bp. Read date-keyed percent inputs from outside Git.

Supply --private with investing-SYMBOL.json and official-SYMBOL.json for every
covered tenor. A single sovereign per market/tenor is drawn, plus a repeat
determined before drawing dates. The selection never uses the values.
"""
import argparse
import json
import random
from pathlib import Path

SEED = 20261206
ASSETS = ("AU10Y","DE10Y","DE2Y","JP10Y","UK10Y","US10Y","US2Y","US30Y","US5Y")


def sample(folder):
    rng = random.Random(SEED)
    seen = set()
    out = []
    for symbol in (*ASSETS, rng.choice(ASSETS)):
        native = json.loads((folder / f"investing-{symbol}.json").read_bytes())
        official = json.loads((folder / f"official-{symbol}.json").read_bytes())
        dates = sorted((native.keys() & official.keys()) - seen)
        day = rng.choice(dates)
        seen.add(day)
        error = abs(native[day] - official[day])*100
        out.append({"symbol":symbol,"date":day,"absolute_bp":round(error, 6),"within_1bp":error <= 1})
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", type=Path, required=True)
    print(json.dumps(sample(p.parse_args().private), indent=2, allow_nan=False))
