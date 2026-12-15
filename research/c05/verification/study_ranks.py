"""Check all E1 net changes, new flags, E8 study and extension ranks on an assembled replay.

Use the historical oracle, without the production indicator calculation, and a
second rank implementation. The input reader is shared. Report only counts, dates
and percentile-point errors. Keep native observations outside the checkout.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "replication"))
from compare import Reference, reference_cards, votes
from band_ties import exact, UST
from technicals.publish import load_frames


def midrank(values, tf):
    window, minimum = {"D": (1260, 252), "W": (260, 52)}[tf]
    sample = sorted(v for v in values[-window - 1:-1] if math.isfinite(v))
    n = len(sample)
    last = values[-1]
    if n < minimum or not math.isfinite(last):
        return None, n
    return 50 * (bisect_left(sample, last) + bisect_right(sample, last)) / n, n


def ext(frame):
    values = np.full(len(frame), np.nan)
    true = np.full(len(frame), np.nan)
    close = frame.close.to_numpy()
    for i, (c, h, l) in enumerate(zip(close, frame.high, frame.low)):
        if not i:
            continue
        if not math.isfinite(h + l):
            h = l = c
        true[i] = max(h, close[i-1]) - min(l, close[i-1])
        if i >= 20:
            denominator = math.fsum(true[i-19:i+1])
            if denominator:
                values[i] = math.fsum(c - p for p in close[i-19:i+1]) / denominator
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    folder = parser.parse_args().replay
    public = folder / "technicals-data"
    studies = json.loads((public / "indicators.json").read_bytes())["studies"]
    doc = json.loads((public / "ta_comparisons.json").read_bytes())
    counts, differences, largest = Counter(), [], Counter()
    by_study = Counter()
    with (folder / "local/coverage.csv").open() as source:
        coverage = list(csv.DictReader(source))
    for record in coverage:
        asset = record["asset"]
        row = doc["rows"][asset]
        for tf, f in load_frames(folder / "local", record).items():
            actual = row[tf]
            if f is None or f.empty:
                assert actual is None
                continue
            if len(f) < 35:
                counts["short_histories"] += 1
                assert not any(p is not None for p, _ in actual["ranks"].values())
                continue
            counts[tf] += 1
            end = len(f) - 1
            ref = Reference(f, tf)
            close = reference_cards(ref, studies, end)
            nets = {}
            for k in (0, 1, 5):
                v = votes(reference_cards(ref, studies, end-k), studies)
                nets[k] = v["net"] if v["available"] else None
            new = sorted(k for k, cell in close.items() if cell[2])
            assert new == sorted(actual["new"]), (asset, tf, "new")
            assert actual["net"] == nets[0] and actual["prior_date"] == f.index[-2].date().isoformat()
            for k in (1, 5):
                change = nets[0] - nets[k] if None not in (nets[0], nets[k]) else None
                assert actual["change_" + str(k)] == change, (asset, tf, k)
            counts["new_flags"] += len(new)
            expected = {s["id"] for s in studies if s["unit"] not in {"Count", "Direction", "Pattern"}
                        and close[s["id"]][0] is not None}
            assert expected == set(actual["ranks"]), (asset, tf, expected ^ set(actual["ranks"]))
            for key in sorted(expected | {"extension20"}):
                if key == "extension20":
                    values, result = ext(f), actual[key]
                else:
                    values = ref.studies[key][0]
                    values = np.where(abs(values) <= 1e6, values, np.nan)
                    result = actual["ranks"][key]
                if key == "bollinger" and asset in UST:
                    # Equal standardized displacements can differ in both
                    # floating implementations. Use exact Fraction order.
                    pos, _ = exact(f.close)
                    values = [v if v is not None else math.nan for v in pos]
                pct, n = midrank(values, tf)
                assert n == result[1], (asset, tf, key, n, result[1])
                counts["denominators"] += 1
                if pct is None:
                    assert result[0] is None
                    counts["suppressed"] += 1
                    continue
                counts["ranks"] += 1
                by_study[key] += 1
                delta = abs(pct - result[0])
                largest[key] = max(largest[key], delta)
                if delta > .00005001:
                    differences.append(dict(asset=asset, frame=tf, study=key, error_pp=delta, n=n))
    print(json.dumps(dict(as_of=doc["as_of"], checks=counts, n=by_study,
                          max_abs_pp=largest, differences=differences), indent=2))


if __name__ == "__main__":
    main()
