"""Compare private exported price fields with A51 native frames. The report contains only differences."""
import argparse
import csv
import gzip
import hashlib
import json
import random
from pathlib import Path

import numpy as np

from technicals.publish import load_frames

SEED = 20261205


def verify(root, release):
    manifest = json.loads((release / "manifest.json").read_bytes())
    with (root / "coverage.csv").open() as handle:
        rows = {r["asset"]: r for r in csv.DictReader(handle)}
    assert sorted(manifest["assets"]) == sorted(rows) and len(rows) == 129
    rng = random.Random(SEED)
    candidates = {"D": {}, "W": {}}
    matched_rows = 0
    max_error = 0.0
    for symbol, row in sorted(rows.items()):
        blob = (release / (symbol + ".json.gz")).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == manifest["assets"][symbol]
        payload = json.loads(gzip.decompress(blob))
        for frame, canonical in load_frames(root, row).items():
            bars = payload["bars"][frame]
            if canonical is None:
                # This A51 replay has no retained-from-outage asset; stale retention has separate regression tests.
                assert not bars
                continue
            assert [r[0] for r in bars] == [d.date().isoformat() for d in canonical.index]
            source = canonical[["open", "high", "low", "close"]].to_numpy(dtype=float)
            served = np.asarray([r[1:] for r in bars], dtype=float)
            np.testing.assert_allclose(served, source, rtol=0, atol=1e-9, equal_nan=True)
            diff = np.abs(served - source)
            max_error = max(max_error, float(np.nanmax(diff)))
            matched_rows += len(bars)
            widest = payload["available"][frame][-1]
            first = payload["starts"][frame][widest][0]
            complete = np.flatnonzero(np.isfinite(source).all(axis=1))
            complete = complete[complete >= first]
            if len(complete):
                candidates[frame][symbol] = (complete.tolist(), canonical.index, diff, widest)
    sample = []
    used = set()
    for frame in ("D", "W"):
        chosen = rng.sample(sorted(set(candidates[frame]) - used), 5)
        used.update(chosen)
        for symbol in chosen:
            options, dates, differences, horizon = candidates[frame][symbol]
            i = rng.choice(options)
            sample.append({"asset": symbol, "frame": frame, "horizon": horizon, "date": dates[i].date().isoformat(),
                           "max_abs_ohlc_error": float(differences[i].max())})
    return {"seed": SEED, "build": manifest["build"], "all_assets": len(rows), "observations_checked": matched_rows,
            "max_abs_error": max_error, "sample": sample}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--release", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.release), indent=2))
