"""Compare the two frozen A1 implementations for every key, period and displacement.

This is a public replay of the *original C08 search*. It uses no quotes, B data,
new displacements, fresh tests or validation results. The independent replay
has already reconstructed the support masks from source observations. Here we
read those identical masks from the archive, making this pass portable.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

import replay_selection as second
import replay_selection_calendars as dates
import selection as first
from calendars import START, TKEY, bundle, days, original
from protocol import HERE, REF, SPEC, digest

ORIGIN = days([START])[0]
N = second.N
FIELDS = ("n_calendar", "n_released", "n_events", "n_free", "n_years", "n_controls")


def verified_inputs():
    before = json.loads((HERE/"primary_receipt.json").read_text())
    replay = json.loads((HERE/"replay_selection_seal.json").read_text())
    pinned = json.loads((HERE/"manifest.json").read_text())
    for filename, expected in pinned["c08_sha256"].items():
        assert digest(REF/filename) == expected, filename
    for filename, expected in (before["sha256"] | replay["code_sha256"]).items():
        assert digest(HERE/filename) == expected, filename
    assert list(second.KEY) == TKEY and first.PERIODS == second.PHASES and N == first.D == 1000
    rows = original()
    keys = sorted(set(rows[TKEY].itertuples(index=False, name=None)))
    assert len(rows) == 14840 and len(keys) == 3710
    return replay, keys


def archived_masks(proof):
    """Use only dated C08 events, phase changes and the sealed binary masks."""
    codes = dates.phase_codes(REF)
    seen, _ = dates.event_data(REF)
    data = bundle()
    encoded = json.dumps(data["routes"], sort_keys=True).encode()
    assert sha256(encoded).hexdigest() == proof["routes_sha256"]

    def decode(key):
        raw = base64.b64decode(data["masks"][key], validate=True)
        return np.unpackbits(np.frombuffer(raw, np.uint8), count=dates.DAYS).astype(bool)

    masks = {}
    for label, (eligible, support) in data["routes"].items():
        *parts, strict = label.split("|")
        key = tuple(parts)
        pairs = sorted(seen[key])
        all_events = np.asarray([d for d, _ in pairs], np.int32)
        permitted = np.asarray([d for d, ok in pairs if ok or strict == "0"], np.int32)
        slots = np.flatnonzero(decode(eligible)).astype(np.int32)
        strata = codes[parts[0]][slots].astype(np.int16)
        missing = np.r_[0, np.cumsum(~decode(support))]
        complete = np.zeros(dates.DAYS, bool)
        complete[:-270] = missing[271:] == missing[30:dates.DAYS-240]
        masks[key, strict == "1"] = dates.Window(all_events, permitted, slots, strata, complete)
    assert len(masks) == 1292
    return masks


def capture(fn, *args):
    """Read the integer ledgers at function return without editing either sealed program."""
    target = fn.__code__
    copy = {}

    def record(frame, event, value):
        if event == "return" and frame.f_code is target:
            copy.update(frame.f_locals)

    previous = sys.getprofile()
    try:
        sys.setprofile(record)
        result = fn(*args)
    finally:
        sys.setprofile(previous)
    assert copy
    return result, copy


def identical(a, b, code):
    assert np.array_equal(a, b, equal_nan=True), code


def compare(key, period, window, shifted, counts, recorded, ledger):
    name, path = key[0], key[1:]
    (check, lift, filter_ok), a = capture(first.measure, path, name, period)
    result, b = capture(second.evaluate, name, path, period, window, shifted)
    row, hits, base, quality = result
    for field in FIELDS:
        assert check[field] == row[field], (key, period, field)
    n = row["n_events"]
    assert a["sign"] == row["direction"]
    for k, other in (("pub", "released"), ("event", "events"), ("t", "dates")):
        identical(a[k]-ORIGIN, b[other], k)
    identical(a["whole"], b["valid"], "complete alarm window")
    identical(a["actual"], b["actual"], "observed cases")
    take = a["take"]
    identical(take, shifted.order, "slot displacement map")
    identical(a["raw"][take], hits, "hit shares")
    identical(a["base"][take], base, "matched shares")
    identical(lift, hits-base, "matched lift")
    identical(filter_ok, quality, "false alarm filter")
    recorded.update(hits.astype("<f8").tobytes())
    recorded.update(base.astype("<f8").tobytes())
    recorded.update(np.packbits(quality).tobytes())
    if n:
        identical(a["t"][a["draw"]]-ORIGIN, b["draws"], "individual matched calendar dates")
        ledger.update(b["draws"].astype("<u2").tobytes())
    else:
        assert b["draws"].shape == (N, 0) and not len(a["draw"])
    for k, other in (("observed", "hit"), ("expectation", "null_hit"), ("total", "alarms"),
                     ("nf", "misses"), ("simulated_nf", "null_misses")):
        if n == 0 and k in ("observed", "expectation"):
            assert k not in a
            whole = np.zeros(N+1, int)
        else:
            whole = a[k][take]
        identical(whole, b[other], k)
        ledger.update(b[other].astype("<u4").tobytes())
    counts.update(period_rows=1, cases=n, assignments=n*N,
                  draws_with_events=int(n > 0)*N, draws_with_alarms=int((b["alarms"][1:] > 0).sum()),
                  shifts=N, false_filter_passes=int(quality[1:].sum()),
                  positive_lifts=int((lift[1:] > first.TOL).sum()))
    return result


def run(sample, folder):
    proof, roster = verified_inputs()
    masks = archived_masks(proof)
    clocks = pd.read_csv(REF/"lead_calendar.csv.gz")
    tapes = {s: t.sort_values("available") for s, t in clocks.groupby("series")}
    if sample:
        roster = sorted(set(roster[::120]) | {k[:5] for k in SPEC.values()})
    summary = {p: Counter() for p in second.PHASES}
    recorded, ledger = sha256(), sha256()
    total = 0
    winners = [[] for _ in range(N+1)]
    for name, group in groupby(roster, key=lambda k: k[0]):
        tape = tapes[name]
        shifts = second.displacement(name, len(tape))
        aligned = {}
        for key in group:
            path = key[1:]
            direction = second.sign(path)
            metrics = {}
            for p in second.PHASES:
                strict = p == "strict"
                if (direction, strict) not in aligned:
                    aligned[direction, strict] = second.Shifted(tape, direction, strict, shifts)
                metrics[p] = compare(key, p, masks[path, strict], aligned[direction, strict],
                                     summary[p], recorded, ledger)
            _, passes, values = second.ranked(metrics)
            for d in np.flatnonzero(passes):
                winners[d].append((values[d], metrics["all"][0]["n_events"], key))
            total += 1
            if total % 200 == 0:
                print("Agreed on", total*4, "period rows", flush=True)
    checks = [dict(period=p, **stats) for p, stats in summary.items()]
    if not sample:
        assert total == 3710 and len(tapes) == 154
        assert recorded.hexdigest() == proof["shifted_inputs_sha256"]
        assert {p: c["cases"] for p, c in summary.items()} == proof["matched_events_by_period"]
        second.save(folder/"top.csv", [second.summarize(d, w) for d, w in enumerate(winners)])
        assert digest(folder/"top.csv") == proof["private_sha256"]["top.csv"]
    out = dict(pilot=sample, period_rows=total*4, displacement_count=N,
               all_rows_with_identity=total*4*(N+1), shifts=total*4*N,
               dated_assignments=sum(v["assignments"] for v in summary.values()),
               shifted_inputs_sha256=recorded.hexdigest(), integer_ledger_sha256=ledger.hexdigest(),
               selected_rows_sha256=None if sample else digest(folder/"top.csv"),
               audit_sha256=digest(__file__), differences=0)
    second.save(folder/"rotation_check.csv", checks)
    (folder/"rotation_check.json").write_text(json.dumps(out, indent=2, sort_keys=True)+"\n")
    print(out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path, required=True)
    cli.add_argument("--sample", action="store_true")
    args = cli.parse_args()
    if not __debug__ or args.private.resolve().is_relative_to(HERE.parent.parent):
        raise SystemExit("Use assertions and a new scratch folder outside this repository")
    args.private.mkdir(exist_ok=False, parents=True)
    run(args.sample, args.private)
