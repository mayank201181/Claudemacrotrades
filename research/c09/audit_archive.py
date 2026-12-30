"""Compare every entry of both public B archives against the public-data replays.

Run replay_full, replay_null and replay_blocks in the documented directories
before invoking this script. No opaque production arrays or held data are needed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri

from replay_full import FORMAT, HERE, digest
from replay_null import RECORD
from replay_blocks import EPISODE, N

CHUNK = 80_000


def read_replay(work, subfolder, files):
    path = work / subfolder
    proof = json.loads((path/"receipt.json").read_text())
    for file in files:
        expected = proof["rows_sha256"] if file == "rows.bin" else proof["sha256"][file]
        assert digest(path/file) == expected, file
    return proof


def highest_scores(work):
    replay = pd.read_csv(work/"null"/"leaders.csv", float_precision="round_trip")
    archived = pd.read_csv(HERE/"null_top3_b.csv", float_precision="round_trip")
    assert len(archived) == len(replay) == 1001
    for name in replay:
        if name.startswith("rank") or name == "sum3":
            assert np.allclose(archived[name], replay[name], atol=1e-12, rtol=0)
        else:
            assert np.array_equal(archived[name], replay[name])
    return np.sort(replay["rank_1"].to_numpy()[1:])


def step_up(p):
    # Each tie automatically receives its rightmost rejection threshold.
    order = np.argsort(p)
    sorted_q = p[order] / (np.arange(1, len(p)+1)/len(p))
    q = np.empty(len(p))
    q[order] = np.minimum(1., np.minimum.accumulate(sorted_q[::-1])[::-1])
    return q


def compare(work):
    observed = read_replay(work, "observed", ["rows.bin"])
    null = read_replay(work, "null", ["per_cell.bin", "leaders.csv", "detail.f64", "ties.csv"])
    blocks = read_replay(work, "blocks", ["stepdown.u16", "maxima.f64", "episodes.bin"])
    assert not null["sample"] and not observed["sample"]
    assert blocks["observed"] == observed["rows_sha256"]
    real = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    draws = np.memmap(work/"null"/"per_cell.bin", dtype=RECORD, mode="r")
    rw = np.memmap(work/"blocks"/"stepdown.u16", dtype="<u2", mode="r")
    records = np.memmap(work/"blocks"/"episodes.bin", dtype=EPISODE, mode="r")
    offsets = np.r_[0, np.cumsum(real["n"], dtype=np.int64)]
    assert len(records) == offsets[-1]
    assert len(real) == len(draws) == len(rw) == N
    peak = highest_scores(work)
    q = step_up(real["p"])
    hurdle = np.nanstd(real["sr"], ddof=1) * (
        (1-np.euler_gamma)*ndtri(1-1/N) + np.euler_gamma*ndtri(1-1/(np.e*N)))
    checked = Counter()
    missing = Counter()
    differences = Counter()
    maximum = {}
    rounding = 0
    deflated = 0
    with (HERE / "archive.csv").open() as f:
        files = list(csv.DictReader(f))
    assert files[0]["file"] == "sweep.csv.gz" and len(files) == 9
    a = 0
    for file in files:
        path = HERE/file["file"]
        assert digest(path) == file["sha256"] and int(file["first_cell"]) == a
        print("Verifying", file["file"], flush=True)
        for d in pd.read_csv(path, chunksize=CHUNK, float_precision="round_trip"):
            b = a + len(d)
            x, y = real[a:b], draws[a:b]
            n = x["n"].astype(int)

            def same(name, reference):
                checked[name] += len(d)
                err = np.abs(d[name].to_numpy(dtype=float) - reference)
                differences[name] += int((err != 0.).sum())
                maximum[name] = max(maximum.get(name, 0.), float(np.max(err)))

            def printed(name, reference):
                """Seven significant digits plus 1e-12 for arithmetic order."""
                checked[name] += len(d)
                value = d[name].to_numpy(dtype=float)
                keep = np.isfinite(reference)
                missing[name] += int((~keep).sum())
                assert np.array_equal(np.isnan(value), ~keep)
                if not keep.any():
                    return
                r = reference[keep]
                quantum = np.zeros_like(r)
                nz = r != 0.
                quantum[nz] = 10.**(np.floor(np.log10(abs(r[nz]))) - 6)
                err = abs(value[keep] - r)
                differences[name] += int((err > .5*quantum + 1e-12).sum())
                maximum[name] = max(maximum.get(name, 0.), float(err.max()))

            if file is files[0]:
                for field, key in (("cell", "cell"), ("n_events", "active"),
                                   ("n_episodes", "n"), ("hits", "hits")):
                    same(field, x[key])
                same("rw_ge", rw[a:b])
                score = (x["hits"] - x["expected"]) / (n+10)
                ranks = x["rankable"].astype(bool)
                assert np.allclose(y["score"][ranks], score[ranks], atol=1e-12, rtol=0)
                same("selection_ge", np.where(ranks, 1000-peak.searchsorted(score-1e-12), 1000))
                printed("bh_q", q[a:b])
                ppm = np.where(n, 1.e6*x["expected"] / np.maximum(n, 1), -1.)
                printed_ppm = d.matched_ppm.to_numpy()
                for j in np.flatnonzero(np.rint(ppm) != printed_ppm):
                    # Distinguish a true half-integer tie from a near miss
                    # using the integer margins of every matched stratum.
                    margins = records[offsets[a+j]:offsets[a+j+1]]
                    exact = sum(Fraction(int(r["good"]), int(r["size"])) for r in margins)
                    value = 1_000_000 * exact / len(margins)
                    assert value.denominator == 2 and abs(value - int(printed_ppm[j])) == Fraction(1, 2)
                    rounding += 1
                error = abs(printed_ppm - ppm)
                checked["matched_ppm"] += len(d)
                differences["matched_ppm"] += int((error > .500000001).sum())
                maximum["matched_ppm"] = max(maximum.get("matched_ppm", 0.), float(error.max()))
            else:
                for field, key in (("multiyear", "multi"), ("era_ok", "era_ok"), ("era_pos", "era_pos")):
                    same(field, x[key])
                for field, key in (("shift_valid", "rot_n"), ("shift_ge", "rot_ex"),
                                   ("state_valid", "perm_n"), ("state_ge", "perm_ex")):
                    same(field, y[key])
                printed("placebo_p", x["p"])
                printed("t", x["t"])
                ratio = x["sr"]
                variance = 1 - ratio*x["skew"] + (x["kurt"]-1)*ratio**2/4
                prob = ndtr((ratio-hurdle)*np.sqrt((n-1)/np.where(variance>0, variance, np.nan)))
                printed("deflated_prob", prob)
                deflated += int((prob >= .95).sum())
            a = b
        assert a == int(file["last_cell"])+1
        if file is files[0]:
            assert a == N
            a = 0
    assert a == N and len(checked) == 18 and set(checked.values()) == {N}
    info = dict(cells=N, comparisons=sum(checked.values()), fields=len(checked),
                observed_digest=observed["rows_sha256"], rotation_digest=null["sha256"]["per_cell.bin"],
                bootstrap_digest=blocks["sha256"]["stepdown.u16"], tie_rounding_ppm=rounding,
                max_abs_gap=maximum, outside_precision=dict(differences), missing=dict(missing),
                deflation_hurdle=float(hurdle), above_95=deflated, min_q=float(q.min()),
                min_rw=blocks["minimum_rw_p"], spa_p=blocks["spa_p"],
                bootstrap_replay=blocks, audit_script_sha256=digest(Path(__file__)))
    print(json.dumps(info, indent=2))
    assert sum(differences.values()) == 0, differences
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    summary = compare(args.work)
    if args.out:
        with args.out.open("x") as f:
            f.write(json.dumps(summary, indent=2, sort_keys=True)+"\n")
