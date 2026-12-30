"""Reconcile every discovery clock to its C08 assessment or archived monthly input.

The horizon panels are checked separately. No inference or validation is run.
Only summaries and hashes are written to a fresh private directory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from calendar import monthrange
import csv
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from replicate import CUT, HERE, Reading, load, month
from replicate_b import original_histories, segments, transform, turns, verify_discovery


def fingerprint(rec):
    h = sha256(b"month,available,direction,eligible\n")
    for d, (m, side, flag) in sorted(rec.items()):
        h.update(f"{m},{d},{side},{int(flag)}\n".encode())
    return h.hexdigest()


def registers():
    catalog = {}
    for name in ("signals.csv", "common_signals.csv"):
        for row in load(HERE / name):
            r = SimpleNamespace(**row)
            key = int(r.signal), int(r.discovery_start[:4])
            assert key not in catalog
            assert r.economy == "USA" or sha256(("C09|"+r.economy).encode()).digest()[0] % 2 == 0
            assert r.economy != "USA" or key[1] >= 1970
            catalog[key] = r
    return catalog


def published(catalog):
    native = {}
    for i, year in catalog:
        native.setdefault(i, year)
    clocks = {key: {} for key in catalog}
    for file in ("discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        with gzip.open(HERE / file, "rt") as stream:
            next(stream)
            for line in stream:
                id_, *suffix, ref, release, sign, quality = line.rstrip().split(",")
                i = int(id_)
                key = i, int(suffix[0]) if suffix else native[i]
                d, ref = date.fromisoformat(release), date.fromisoformat(ref)
                assert key[1] <= ref.year <= d.year and ref <= d <= CUT and d not in clocks[key]
                clocks[key][d] = (ref, int(sign), int(quality))
    for key, series in clocks.items():
        meta = catalog[key]
        assert fingerprint(series) == meta.clock_sha256 and len(series) == int(meta.n)
        assert sum(v[2] for v in series.values()) == int(meta.verified)
        assert sum(v[1] == 1 for v in series.values()) == int(meta.up)
        assert sum(v[1] == -1 for v in series.values()) == int(meta.down)
        if series:
            assert str(min(series)) == meta.first and str(max(series)) == meta.last
    return clocks


def sources(catalog, work):
    plan = [SimpleNamespace(sources=[(s, 1)], start=date(year, 1, 1))
            for (_, year), s in catalog.items() if not s.origin.startswith("c08_")]
    histories = original_histories(plan, work)
    # The sampled replicator checks dates and signs regardless of input
    # quality. Restore the distinct flags for lagged proxy yields as well.
    for (origin, name), history in histories.items():
        if origin == "yields" and name not in ("curve2", "curve3m", "baa"):
            histories[origin, name] = [Reading(r.ref, r.released, r.value, False) for r in history]
    starts = {}
    for (_, year), s in catalog.items():
        starts[s.series] = min(year, starts.get(s.series, year))
    original = defaultdict(dict)
    for r in load(work / "research" / "c08" / "lead_calendar.csv.gz"):
        series = r["series"]
        if series not in starts or int(r["month"][:4]) < starts[series]:
            continue
        day = date.fromisoformat(r["available"])
        assert day not in original[series]
        original[series][day] = date.fromisoformat(r["month"]), int(r["direction"]), int(r["eligible"])
    return histories, original


def calculate(history, year, method):
    for section in segments(r for r in history if r.ref.year >= year and r.released.year >= year
                            and month(r.ref) < month(CUT) and r.released <= CUT):
        yield from segments(transform(section, method))


def signs(transformed, rule):
    result = {}
    for piece in transformed:
        for dependency, side in turns(piece, rule):
            ref = dependency[-1].ref
            last = max(r.released for r in dependency)
            if (last - ref).days <= 125:
                result[last] = ref.replace(day=1), side, int(all(r.dated for r in dependency))
    return result


def cut_months(catalog, clocks):
    """Reconcile as-of reference and availability ages on the actual selected clock."""
    flags = {row["id"]: row for row in load(HERE / "odds_now.csv")}
    coverage = Counter()
    for q in load(HERE / "shortlist.csv"):
        snapshot = flags[q["id"]]
        numbers = [int(q["signal"])] + ([int(q["confirm"])] if q["confirm"] != "-1" else [])
        earliest = [min(year for i, year in catalog if i == key) for key in numbers]
        start = max(earliest + [1976 if q["state"] == "slope_pos" else 1970])
        for j, key in enumerate(numbers, 1):
            clock = clocks[key, start]
            day = max(clock)
            ref, _, quality = clock[day]
            ref = ref.replace(day=monthrange(ref.year, ref.month)[1])
            ages = (CUT-ref).days, (CUT-day).days
            stale = ages[0] > 125 or ages[1] > 62
            leg = f"leg{j}_"
            assert snapshot[leg+"reference_end"] == str(ref)
            assert snapshot[leg+"latest_assessment"] == str(day)
            assert snapshot[leg+"latest_quality_flag"] == str(bool(quality))
            assert snapshot[leg+"stale"] == str(stale)
            assert float(snapshot[leg+"reference_age_days"]) == ages[0]
            assert float(snapshot[leg+"release_age_days"]) == ages[1]
            coverage.update(legs=1, stale=int(stale))
    return coverage


def reconcile(work, destination):
    verify_discovery(work)
    catalog = registers()
    clocks = published(catalog)
    print("Cut", dict(cut_months(catalog, clocks)))
    history, frozen = sources(catalog, work)
    totals, mismatches = defaultdict(Counter), []
    index = None
    for (identifier, year), spec in catalog.items():
        name = spec.series
        original = spec.transform == "level" and spec.rule == "C08" and name in frozen
        source = ("joint_1976" if spec.origin == "joint" and year == 1976 else spec.origin)
        if original:
            reference = date(year, 1, 1)
            result = {d: fields for d, fields in frozen[name].items()
                      if reference <= d <= CUT and month(fields[0]) >= month(reference) + 6}
        else:
            key = source, name, year, spec.transform
            if index != key:
                index = key
                segments_used = list(calculate(history[source, name], year, spec.transform))
            result = signs(segments_used, spec.rule)
        actual = clocks[identifier, year]
        diff = {d for d in actual.keys() | result.keys() if actual.get(d) != result.get(d)}
        tally = totals[year, "C08" if original else source]
        tally.update(clocks=1, dates=len(actual), reported_quality=int(spec.verified),
                     up=int(spec.up), down=int(spec.down), disagreements=len(diff))
        if diff:
            for d in sorted(diff):
                mismatches.append(dict(signal=identifier, start=year, name=name,
                                       method=spec.transform, rule=spec.rule, date=d.isoformat(),
                                       published=str(actual.get(d)), audit=str(result.get(d))))
    summary = [dict(start=year, source=name, **count)
               for (year, name), count in sorted(totals.items())]
    with (destination / "clocks.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, summary[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)
    (destination / "mismatches.json").write_text(json.dumps(mismatches, indent=2)+"\n")
    print("Clocks", dict(sum(totals.values(), Counter())))
    if mismatches:
        print("First disagreement", mismatches[0])
    return len(mismatches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    assert not args.private.resolve().is_relative_to(HERE.parents[1])
    args.private.mkdir(parents=True, exist_ok=False)
    if reconcile(args.work, args.private):
        raise ValueError("Input and discovery clocks differ")
