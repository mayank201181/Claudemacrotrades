"""Reconstruct common-block inference from the signed, public discovery panels.

Requires a complete replay_full.py run, a fresh private directory, NumPy,
SciPy, pandas, and g++ with zlib. Writes nothing into the checkout.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

from replay_full import FORMAT, HERE, PROGRAM, check, digest, timestamp

N = 11_350_976
K = (date(2026, 12, 16) - date(1900, 1, 1)).days // 270 + 1
DRAWS = 2_000
EPS = 1.e-12
EPISODE = np.dtype([("day", "<u2"), ("hit", "u1"), ("selected", "u1"),
                    ("good", "<u2"), ("size", "<u2")])
OUTPUT = """
            struct Episode {
                uint16_t day;
                uint8_t hit, selected;
                uint16_t good, size;
            };
            static_assert(sizeof(Episode)==8);
            Episode tape[NSLOTS];
            for (int k=0; k<sample.row.n; ++k) {
                const auto& g = sample.strata[sample.memberships[k]];
                assert(g.size && g.selected && g.selected < 256);
                tape[k] = {sample.decision[k], uint8_t(sample.responses[k]),
                           uint8_t(g.selected), g.good, g.size};
            }
            size_t size = sample.row.n;
            assert(fwrite(tape,sizeof(Episode),size,stdout)==size);
"""
ENTRY = """
}
int main(int argc, char **argv) {
    assert(argc==3);
    init_days();
    read_layout(argv[1],argv[2]);
    read_clocks(argv[1]);
    read_outcomes(argv[1]);
    replay(argv[1],{});
}
"""


def episodes(phase, private):
    """Reuse the independent parser, emit dated integer margins instead of statistics."""
    assert digest(PROGRAM) == "2cecd1177aad32b394cf4cad134f8bab550176a023a2233ee0bd63e18eb7ac45"
    source = PROGRAM.read_text()
    # Keep the original Study and replay loop up to their inference calls.
    # No production engine, inference record, private ranking or residual is read.
    code = source[:source.index("    void splits() {")]
    code += "};\n" + source[source.index("void replay("):source.index("            sample.infer();")]
    code += OUTPUT
    code += source[source.index("            ++count;", source.index("void replay(")):
                   source.index("void test_law()")] + ENTRY
    code = code.replace("int last_block=-1;", "uint16_t decision[NSLOTS]; int last_block=-1;")
    code = code.replace("last_block=pt.day/270;", "decision[row.n]=pt.day; last_block=pt.day/270;")
    assert "sample.infer" not in code and code.count("decision[") == 3
    path = private / "calendar.cpp"
    path.write_text(code)
    exe = private / "calendar"
    subprocess.run(["g++", "-O3", "-std=c++17", "-march=native", "-Wall", "-Wextra",
                    str(path), "-lz", "-o", str(exe)], check=True)
    with (private / "episodes.bin").open("xb") as out:
        subprocess.run([exe, HERE, phase], stdout=out, check=True)


def rebuild(rows, tape, private):
    """Calculate every influence and scale anew, before reading the bootstrap maxima."""
    count = rows["n"].astype(np.int64)
    ptr = np.r_[0, count.cumsum()]
    assert ptr[-1] == len(tape) and np.all(rows["cell"] == np.arange(N))
    observed = np.full(N, np.nan)
    effect = np.memmap(private / "innovations.bin", dtype="<f8", mode="w+", shape=len(tape))
    width = 60_000
    se_error = mean_error = score_error = 0.
    for start in range(0, N, width):
        end = min(start + width, N)
        lo, hi = ptr[start], ptr[end]
        sample = tape[lo:hi]
        n = count[start:end]
        labels = np.repeat(np.arange(end - start), n)
        p = sample["good"] / sample["size"]
        residual = sample["hit"] - p
        same = labels[1:] == labels[:-1]
        blocks = sample["day"] // 270
        assert np.all(blocks[1:][same] > blocks[:-1][same]) and blocks.max() < K
        assert np.all(sample["selected"] <= sample["size"]) and (p <= 1.).all()

        def total(x):
            return np.bincount(labels, weights=x, minlength=end-start)

        assert np.array_equal(total(sample["hit"]), rows["hits"][start:end])
        mean_error = max(mean_error, float(np.max(abs(total(p) - rows["expected"][start:end]))))
        # Each appearance of a selected stratum adds one term to its exact
        # hypergeometric variance. No within-block pair occurs inside a cell.
        n_total = sample["size"].astype(np.int64)
        var = total(p * (1.-p) * (n_total - sample["selected"]) / np.maximum(n_total-1, 1))
        assert np.allclose(var, rows["exact_var"][start:end], rtol=0, atol=EPS)
        sum_r = total(residual)
        n_safe = np.maximum(n, 1)
        centered = residual - (sum_r / n_safe)[labels]
        norm = np.sqrt(np.maximum(total(centered * centered), var))
        keep = (n >= 2) & (norm / n_safe >= EPS)
        this = rows[start:end]
        assert np.array_equal(keep, np.isfinite(this["t"]))
        se_error = max(se_error, float(np.max(abs(norm[keep]/n[keep] - this["se"][keep]))))
        score = sum_r[keep] / norm[keep]
        score_error = max(score_error, float(np.max(abs(score - this["t"][keep]))))
        observed[start:end][keep] = score
        effect[lo:hi] = centered / np.where(keep, norm, 1.)[labels]
    effect.flush()
    assert max(mean_error, se_error, score_error) < EPS
    report = dict(episode_records=len(tape), t_defined=int(np.isfinite(observed).sum()),
                  max_expected_gap=mean_error, max_se_gap=se_error, max_t_gap=score_error)
    return ptr, effect, observed, report


def replicate(ptr, tape, effect, t, private):
    seed = int.from_bytes(hashlib.sha256(b"20261217|C09|B").digest()[:8], "little")
    rng = np.random.Generator(np.random.PCG64(seed))
    weights = rng.multinomial(K, np.ones(K)/K, size=DRAWS)
    assert np.all(weights.sum(axis=1) == K)
    w = np.ascontiguousarray((weights-1).T, dtype=float)
    ix = np.flatnonzero(np.isfinite(t))
    ix = ix[np.argsort(t[ix], kind="stable")]
    maxima = np.full(DRAWS, -np.inf)
    spa = np.zeros(DRAWS)
    cutoff = -np.sqrt(2 * np.log(np.log(K)))
    counts = np.empty(len(ix), dtype=np.uint16)
    width = 1536
    for start in range(0, len(ix), width):
        take = ix[start:start+width]
        n = ptr[take+1] - ptr[take]
        offsets = np.r_[0, n.cumsum()]
        ids = np.repeat(ptr[take] - offsets[:-1], n) + np.arange(offsets[-1])
        mat = csr_matrix((effect[ids], tape["day"][ids]//270, offsets), shape=(len(take), K))
        assert mat.has_canonical_format
        boot = mat @ w
        levels = t[take, None]
        spa = np.maximum(spa, np.max(boot + np.where(levels < cutoff, levels, 0.), axis=0))
        boot[0] = np.maximum(maxima, boot[0])
        np.maximum.accumulate(boot, axis=0, out=boot)
        counts[start:start+len(take)] = (boot >= levels-EPS).sum(axis=1)
        maxima = boot[-1].copy()
        if start % (width * 600) == 0:
            print(timestamp(), "joint bootstrap", start, "/", len(ix), flush=True)
    # Ascending t traverses the remaining family. Retain the end of each tie
    # and enforce monotonicity from most to least significant.
    ends = np.flatnonzero(np.r_[np.diff(t[ix]) != 0, True])
    exceed = np.maximum.accumulate(counts[ends][::-1])[::-1]
    rw = np.full(N, DRAWS, dtype="<u2")
    rw[ix] = np.repeat(exceed, np.diff(np.r_[-1, ends]))
    rw.tofile(private / "stepdown.u16")
    np.stack([maxima, spa], axis=1).astype("<f8").tofile(private / "maxima.f64")
    reference = pd.read_csv(HERE / "bootstrap_max_b.csv", float_precision="round_trip")
    drift = np.max(np.abs(maxima - reference.stepdown_max.to_numpy()))
    spa_drift = np.max(np.abs(spa - reference.spa_max.to_numpy()))
    assert max(drift, spa_drift) < EPS
    p_spa = (1 + int((spa >= max(0., t[ix[-1]]) - EPS).sum())) / (DRAWS+1)
    return dict(draws=DRAWS, blocks=K, bootstrap_statistics=len(ix)*DRAWS,
                nonempty_influences=int((ptr[ix+1]-ptr[ix]).sum()),
                max_rw_gap=float(drift), max_spa_gap=float(spa_drift),
                minimum_rw_p=(1+int(rw.min()))/(1+DRAWS), spa_p=p_spa)


def run(work, private):
    phase = work / "research" / "c08" / "phase_changes.csv.gz"
    assert check(phase)["cells"] == N and not private.resolve().is_relative_to(HERE.parents[1])
    observations = work / "observed" / "rows.bin"
    receipt = json.loads((observations.parent / "receipt.json").read_text())
    assert not receipt["sample"] and digest(observations) == receipt["rows_sha256"]
    rows = np.memmap(observations, mode="r", dtype=FORMAT)
    assert len(rows) == N
    private.mkdir(parents=True, exist_ok=False)
    info = dict(start=timestamp(), observed=digest(observations), script=digest(Path(__file__)))
    episodes(phase, private)
    tape = np.memmap(private / "episodes.bin", mode="r", dtype=EPISODE)
    ptr, effect, t, stats = rebuild(rows, tape, private)
    info.update(stats)
    print(timestamp(), "margins", stats, flush=True)
    info.update(replicate(ptr, tape, effect, t, private))
    info.update(end=timestamp(), sha256={k: digest(private / k) for k in (
        "episodes.bin", "innovations.bin", "stepdown.u16", "maxima.f64")})
    (private / "receipt.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    run(args.work, args.private)
