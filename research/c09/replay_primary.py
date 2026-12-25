"""Public A2 replay and exact accounting for the dates behind the registered tail.

Use the signed C08 calendars and the original support masks. No staged quotes,
new simulations, different test thresholds or validation panels are needed.
"""

from __future__ import annotations

import argparse
from base64 import b64decode
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
import math
from pathlib import Path

import numpy as np

from protocol import HERE, REF, digest
from spacing import limits
from turn_attribution import rows

DAY = timedelta(days=1)
parse = date.fromisoformat


def histogram(dates, labels, quota, spaced):
    """Count sets by number of hits, with the same quotas as the full law.

    A hit means a date with a qualifying latest release. Each release can only
    label one consecutive run of dates. To take a date, jump back to before
    that run, or (for the stricter count) before the full 270-day gap.
    """
    assert len(dates) == len(labels)
    lo, hi, far = limits(dates, quota, 270)
    first = {}
    distinct = [first.setdefault(v, i) if v is not None else i for i, v in enumerate(labels)]
    assert all(a <= b for a, b in zip(distinct, distinct[1:]))
    assert np.all(far <= distinct)
    jumps = far if spaced else distinct
    return count_sets(dates, [v is not None for v in labels], quota, lo, hi, jumps)


def count_sets(dates, hits, quota, lo, hi, jumps):
    """Enumerate hit counts. Taking date i permits predecessors in dates[:jumps[i]]."""
    assert all(0 <= j <= i for i, j in enumerate(jumps))
    assert all(a <= b for a, b in zip(jumps, jumps[1:]))
    # Coefficient h occupies a digit at position h. All intermediate counts
    # are bounded by the number of subsets up to every stratum's quota.
    sizes = Counter(g for _, g in dates)
    bound = math.prod(sum(math.comb(sizes[g], j) for j in range(k + 1)) for g, k in enumerate(quota))
    bits = bound.bit_length()
    live = {0: np.ones((1,) * len(quota), dtype=object)}
    uses = Counter(jumps)
    unit = np.eye(len(quota), dtype=np.int64)
    for i, ((_, g), hit, prev) in enumerate(zip(dates, hits, jumps, strict=True), 1):
        values = np.zeros(tuple(hi[i] - lo[i] + 1), dtype=object)
        for src, increment, taken in [(i - 1, 0, False), (prev, unit[g], True)]:
            lower = lo[src] + increment
            a, b = np.maximum(lo[i], lower), np.minimum(hi[i], hi[src] + increment)
            if np.all(a <= b):
                target = tuple(map(slice, a - lo[i], b - lo[i] + 1))
                origin = tuple(map(slice, a - lower, b - lower + 1))
                x = live[src][origin]
                values[target] += np.left_shift(x, bits) if taken and hit else x
        live[i] = values
        uses[prev] -= 1
        for key in {prev, i - 1}:
            if not uses[key]:
                del live[key]
    assert len(live) == 1 and values.size == 1
    value = values.item()
    assert type(value) is int and not value >> ((sum(quota) + 1) * bits)
    return [(value >> (bits * j)) & ((1 << bits) - 1) for j in range(sum(quota) + 1)]


def controls(phases, tape, sign, dates, events, anchors):
    """Accumulate each stratum chronologically and validate every assigned release."""
    states = sorted(phases)
    issues = sorted(tape)
    groups = defaultdict(dict)
    quota = Counter()
    for t in sorted(dates | events.keys()):
        p = bisect_left(states, t)
        if p == 0 or not phases[states[p - 1]]:
            continue
        first = bisect_left(issues, t - 270 * DAY)
        j = bisect_right(issues, t - 30 * DAY)
        if j - first < 7:
            continue
        key = phases[states[p - 1]], t.month
        latest = next((x for x in reversed(issues[first:j]) if tape[x][1] == sign), None)
        groups[key][t] = latest
        if t in anchors:
            assert (str(latest) if latest else "") == anchors[t]["release"]
            assert str(events[t]) == anchors[t]["known"] and key[0] == anchors[t]["phase"]
            quota[key] += 1
    assert sum(quota.values()) == len(anchors)
    return {k: (groups[k], quota[k]) for k in sorted(quota)}


def decomposition(lead, groups, law, spacing):
    quotas = [n for _, n in groups.values()]
    all_dates = sorted(
        (t.toordinal(), g, v) for g, (dates, _) in enumerate(groups.values()) for t, v in dates.items()
    )
    dates = [(t, g) for t, g, v in all_dates]
    labels = [v for t, g, v in all_dates]
    assert len(groups) == int(spacing["strata"]) and len(dates) == int(spacing["dates"])
    distinct = histogram(dates, labels, quotas, False)
    separated = histogram(dates, labels, quotas, True)
    assert sum(separated) == int(spacing["sets_spaced"]) and sum(law) == int(spacing["total_sets"])
    for h, (total, unique, apart) in enumerate(zip(law, distinct, separated, strict=True)):
        assert total >= unique >= apart >= 0
        yield dict(
            lead=lead,
            hits=h,
            total=total,
            repeats_release=total - unique,
            distinct_close=unique - apart,
            spaced=apart,
        )


def generator(*keys):
    seed = "|".join(("20261217", "C09", *keys)).encode()
    return np.random.Generator(np.random.PCG64(int.from_bytes(sha256(seed).digest()[:8], "little")))


def subsets(random, n, k):
    """Explicit shrinking pools, one per draw, instead of C08's index remapping."""
    pool = np.tile(np.arange(n), (1000, 1))
    if n == k:
        return pool
    draws = np.empty((1000, k), dtype=np.int64)
    for i in range(k):
        addr = random.integers(0, n - i, size=1000)
        draws[:, i] = pool[np.arange(1000), addr]
        pool[np.arange(1000), addr] = pool[:, n - i - 1]
    return draws


def random_dates(lead, groups, turning):
    keys = ("dates", "A", lead, "all", "USA")
    gen, check = generator(*keys), generator(*keys)
    hits = np.zeros(1000, dtype=np.int64)
    for group, n in groups.values():
        flags = np.array([d is not None for d in group.values()])
        draws = subsets(gen, len(group), n)
        assert np.array_equal(draws, turning.sample_index(check, len(group), n))
        hits += flags[draws].sum(axis=1)
    return hits


def calendar(ref):
    ref.verify_design(REF)
    with gzip.open(HERE / "c08_support.json.gz", "rt") as f:
        data = json.load(f)
    assert parse(data["origin"]) == ref.BASE and parse(data["cut"]) == ref.CUT
    assert data["fields"][0] == "candidates"
    phases = {
        parse(r["date"]): r["phase"] for r in ref.load(REF / "phase_changes.csv.gz") if r["economy"] == "USA"
    }
    for lead, (name, sign, family, asset, target) in ref.ASSET.items():
        tape = {
            parse(x["available"]): (parse(x["month"]), int(x["direction"]), int(x["eligible"]))
            for x in ref.load(REF / "lead_calendar.csv.gz")
            if x["series"] == name
        }
        key = ("USA", family, asset, target)
        path = REF / "events" / (family.removesuffix("10") + ".csv")
        events = {
            parse(x["date"]): parse(x["known"])
            for x in ref.load(path)
            if tuple(x[j] for j in ("economy", "family", "instrument", "event")) == key
        }
        route = data["routes"]["|".join((*key, "0"))][0]
        mask = data["masks"][route]
        assert sha256(mask.encode()).hexdigest() == route
        bits = np.unpackbits(np.frombuffer(b64decode(mask, validate=True), dtype=np.uint8))
        dates = {ref.BASE + int(i) * DAY for i in np.flatnonzero(bits)}
        assert max(dates) <= ref.CUT
        yield lead, (phases, tape, sign, dates, events)


def compare(actual, expected):
    assert set(actual) == set(expected), set(actual) ^ set(expected)
    for k, x in actual.items():
        if type(x) in (str, int):
            assert str(x) == expected[k], (k, x, expected[k])
        else:
            assert math.isclose(float(x), float(expected[k]), rel_tol=1e-12, abs_tol=1e-13), (
                k,
                x,
                expected[k],
            )


def replay():
    import replicate as ref
    import primary
    import inference
    import pandas as pd

    assert Path(ref.__file__).resolve() == HERE / "replicate.py"
    for name, expected in json.loads((HERE / "primary_receipt.json").read_bytes())["sha256"].items():
        assert digest(HERE / name) == expected, name
    spacing = {r["id"]: r for r in rows("spacing.csv")}
    saved = {r["lead"]: r for r in rows("primary.csv")}
    independent = {r["lead"]: r for r in rows("replication.csv")}
    selection = json.loads((HERE / "selection.json").read_bytes())
    n = 1 + (ref.CUT - ref.BASE).days // 270
    w = primary.weights("A2")
    assert np.array_equal(w + 1, generator("A2").multinomial(n, np.full(n, 1 / n), size=2000))
    output, recon, moments = {}, {}, []
    boot, frames, table = [], [], []
    for lead, inputs in calendar(ref):
        rec, test, episodes = primary.evaluate(primary.standard(lead))
        frames.append(episodes)
        anchors = {parse(e["event"]): e for e in rows("episodes.csv") if e["lead"] == lead}
        recon[lead] = ref.score(*inputs)
        summary, scores, var = recon[lead]
        assert sorted(scores) == list(anchors)
        groups = controls(*inputs, anchors)
        counts, mean, variance = ref.conditional_counts(
            (len(g), sum(x is not None for x in g.values()), k) for g, k in groups.values()
        )
        assert variance == var and sum(scores.values()) == summary["n_hits"] - mean
        assert np.allclose(
            test.distribution, np.array(counts, dtype=float) / float(sum(counts)), rtol=1e-12, atol=1e-15
        )
        assert np.array_equal(random_dates(lead, groups, inference.turning), test.random_hits)
        table.extend(decomposition(lead, groups, counts, spacing[lead]))
        # Compare every centred block draw to a direct sum of rational residuals.
        se, t, z, lo, hi = primary.uncertainty(test, primary.blocks(episodes.event), w)
        residual = sum(scores.values()) / len(scores)
        blocks = [Fraction() for _ in range(n)]
        for d, score in scores.items():
            blocks[(d - ref.BASE).days // 270] += score - residual
        scale = math.sqrt(max(sum(x * x for x in blocks), var))
        direct = ((w + 1) @ np.asarray(blocks, dtype=float)) / scale
        assert np.allclose(direct, z, rtol=0, atol=1e-12)
        rec.update(
            se_pp=100 * se,
            t=t,
            lo90_pp=100 * lo,
            hi90_pp=100 * hi,
            centred_boot_sd=z.std(ddof=1),
            raw_boot_p=(1 + int((z >= t - 1e-12).sum())) / 2001,
        )
        output[lead] = rec
        moments.append(primary.moments(test.actual - test.expected))
        boot.append(z)
    assert (
        pd.concat(frames).to_csv(index=False, float_format="%.15g").encode()
        == (HERE / "episodes.csv").read_bytes()
    )
    ref.stepdown(recon)
    sr, skew, kurt = np.asarray(moments).T
    k = selection["c08_original_trials"]
    hurdle, prob = primary.deflate(sr, skew, kurt, np.array([r["n_episodes"] for r in output.values()]), k)
    rw, spa = primary.stepdown(np.array([r["t"] for r in output.values()]), np.stack(boot))
    bh = primary.bh([r["placebo_p"] for r in output.values()])
    for i, (lead, rec) in enumerate(output.items()):
        rec.update(
            bh_q=bh[i],
            rw_p=rw[i],
            spa_p=spa,
            score_ratio=sr[i],
            deflation_trials=k,
            deflation_hurdle=hurdle,
            deflated_score_prob=prob[i],
            selection_joint_p=selection["joint_p"],
            c08_trials=k,
        )
        for key in ("score", "rank_p", "max_p"):
            rec["selection_" + key] = selection[lead][key]
        compare(rec, saved[lead])
        compare(dict(lead=lead, **recon[lead][0]), independent[lead])
    return table


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, help="Save a new copy of the exact counts outside the checkout")
    args = cli.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    table = replay()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=table[0], lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    data = buf.getvalue().encode()
    if args.out:
        with args.out.open("xb") as f:
            f.write(data)
    else:
        assert data == (HERE / "primary_counts.csv").read_bytes()
    print(
        "All primary and independent fields, 63 episode rows, 63,000 matched dates and 6,000 block scores agree."
    )


if __name__ == "__main__":
    main()
