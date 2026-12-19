"""Build the audit CSVs and the small, price-free live lookup from the same event stream."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from itertools import chain
import json
from pathlib import Path

import numpy as np

from analogs import regimes
from attention import forward
from attention.hybrid import normalized
from .outcomes import Outcomes, compact, day_num, select, statistics

EDITION = {"hybrid": "evolving/attention/1Y.json", "attention": "desk_attention.json"}
IDENTITY = ("tab", "metric", "signal", "direction", "role", "unit", "band")
SUMMARY = (
    "n up down share_up mean median mfe mae q25 q75 worst mean_raw median_raw mfe_raw mae_raw "
    "q25_raw q75_raw worst_raw hits base_n base_up base_down base_share_up base_median base_q25 "
    "base_q75 base_median_raw base_q25_raw base_q75_raw base_hits first_n first_up first_down "
    "first_share_up first_med first_med_raw second_n second_up second_down second_share_up "
    "second_med second_med_raw start second_start end entry_dates thin read").split()
SOURCES = ("cftc", "trend", "technicals", "technicals-h4", "countries", "analogs", "hybrid", "attention")


def editions(root):
    """Enumerate the live types independently of replay coverage."""
    native = {}

    def identity(r):
        return (r["tab"], r["id"], r["signal"], r["obs_date"], r["score"],
                r["x"].get("frame"), r["x"].get("bar_end_utc"), r["x"].get("original_signal"))

    for tab in SOURCES:
        path = root / (tab + "-data") / EDITION.get(tab, "attention.json")
        doc = json.loads(path.read_bytes())
        rows = doc["rows"]
        if tab == "hybrid":
            rows = [normalized(r) for r in rows + doc.get("related_rows", [])]
        if tab == "attention":
            # Desk copies predating C13 omitted some sign/leg fields. Rejoin
            # only exact native observations, never the latest by ticker alone.
            # C16 has no underlying-return mapping. Exclude Vol before catalog
            # and coverage checks, preserving the original ranks of other rows.
            rows = [dict(r, _desk_rank=i, x={**native.get(identity(r), {}), **r["x"]})
                    for i, r in enumerate(rows, 1) if r["tab"] != "vol"]
        else:
            for r in rows:
                native[identity(r)] = r["x"]
        yield tab, rows


def _trend_signs(root, rows):
    """Older Trend FLIPs had no signed transition. Join the exact public TL1 history."""
    fields = {"primary": "p", "short": "s", "momentum": "m"}
    needed = [r for r in rows if r["signal"] == "FLIP" and "direction" not in r["x"]
              and r["x"]["metric"] in fields]
    if not needed:
        return {}
    source = root / "trend-data"
    labels = json.loads((source / "labels.json").read_bytes())
    report = json.loads((source / "attention.json").read_bytes())
    if (labels["run_date"], labels["generated_utc"]) != (report["as_of"], report["built_at"]):
        raise ValueError("Mixed Trend editions")
    histories = {r["asset"]: r["history"] for r in labels["rows"] if r.get("history")}
    signs = {}
    for row in needed:
        prev, last = histories[row["id"]][-2:]
        field = fields[row["x"]["metric"]]
        if not prev["d"] < last["d"] == row["obs_date"] or prev[field] == last[field]:
            raise ValueError("No matching Trend transition")
        signs[forward.legacy_key(row)] = 1 if last[field] > prev[field] else -1
    return signs


def _catalog(ctx, table, rows, missing):
    from .technicals import unit as technical_unit
    table["signs"].update(_trend_signs(ctx.inputs, rows.get("trend", [])))
    units = table["basis"]
    for tab, item, instrument, role, ticker, _ in ctx.mapping:
        if tab == "hybrid":
            continue
        if tab == "countries":
            if role == "yield":
                table["yields"].add(item.split("|")[-1])
            continue
        unit = ctx.units.get(ticker)
        if not unit:
            # Unit of the mapped exposure is still known for an absent tape.
            # Such a line may display a type-level result but adds no event.
            unit = technical_unit(item) if tab == "technicals" else ("bp" if instrument == "US_DE_10Y" else "%")
        assets = units.setdefault(tab, {})
        if instrument in assets and assets[instrument] != unit:
            raise ValueError(f"Inconsistent outcome units {tab} {instrument}")
        assets[instrument] = unit
    for tab, current in rows.items():
        for r in current:
            if r["tab"] in ("hybrid", "countries"):
                continue
            x = r["x"]
            symbol = x["instrument"]
            assets = units.setdefault(r["tab"], {})
            if symbol not in assets:
                missing.add(f"{r['tab']} {symbol} price history")
                assets[symbol] = "bp" if x.get("cls") == "rates" else "%"


def _mapping(ctx):
    notes = defaultdict(set)
    for *identity, note in ctx.mapping:
        if note:
            notes[tuple(identity)].add(note)
        else:
            notes[tuple(identity)]
    return notes


def _fmt(x):
    return "" if x is None else format(x, ".7g") if isinstance(x, (float, np.floating)) else x


def _cohorts(ctx, name, attrs, missing):
    candidates = select(ctx, name, attrs, missing)
    first = next(candidates, None)
    if first is None:
        raise ValueError(f"Empty replay for {name}")
    # Load after the iterator opens the matching price tapes. No outcomes
    # are passed back to the ranking or declustering step.
    tapes = Outcomes(ctx)
    for event in chain((first,), candidates):
        measured = tapes.measure(event)
        if measured:
            yield event, *measured


def build(ctx, names, output, *, check_coverage=True):
    from .technicals import event_signs
    output = Path(output)
    output.mkdir(exist_ok=True, parents=True)
    live = dict(editions(ctx.inputs))
    meta = json.loads((ctx.inputs / "hybrid-data" / "hybrid.json").read_bytes())
    assets = {i["symbol"]: i["unit"] for i in meta["universe"]}
    table = dict(v=1, as_of=ctx.as_of, basis={"hybrid": assets}, cells={}, yields=set(), signs=event_signs())
    groups, mapping, attrs, missing = {}, {}, set(), set()
    totals = Counter()
    from .regimes import calendar, known
    states = calendar(ctx)
    lookup = regimes.by_date(states) if states else {}
    if states:
        table["regimes"] = dict(observed=states["observed"], cells={})
    event_id = 0
    with (
        (output / "events.csv").open("w", newline="", encoding="utf-8") as log,
        (output / "excursions.csv").open("w", newline="", encoding="utf-8") as paths,
        (output / "joint_events.csv").open("w", newline="", encoding="utf-8") as pairs,
        (output / "forward_table.csv").open("w", newline="", encoding="utf-8") as results,
    ):
        # A separate keyed excursion file keeps each public CSV below the
        # GitHub blob limit. No full historical prices or candles are exported.
        events = csv.writer(log, lineterminator="\n")
        events.writerow(["event", "cell", "map", "obs_date", "entry_date", "bar_utc", "score", "sd60",
                         *[f"r{h}" for h in forward.HORIZONS], "public_day", "vix_tercile", "rates_tercile"])
        excursions = csv.writer(paths, lineterminator="\n")
        excursions.writerow(["event", *[f"{k}{h}" for h in forward.HORIZONS for k in ("mfe", "mae")]])
        joint = csv.writer(pairs, lineterminator="\n")
        joint.writerow(["event", "tenor", "map_a", "side_a", "strike_a", "map_b", "side_b", "strike_b"])
        stats = csv.writer(results, lineterminator="\n")
        stats.writerow(["cell", *IDENTITY, "h", "as_of", *SUMMARY])

        def record(identity, summaries):
            cell = groups.setdefault(identity, len(groups) + 1)
            for h, summary in zip(forward.HORIZONS, summaries):
                stats.writerow([cell, *identity, h, ctx.as_of, *(_fmt(summary.get(f)) for f in SUMMARY)])
            if any(s["n"] for s in summaries):
                table["cells"][forward.key(identity)] = [compact(s) for s in summaries]

        for name in names:
            samples = defaultdict(list)
            tags = defaultdict(list)
            bases = defaultdict(set)
            kept = set()
            for e, sd, measures in _cohorts(ctx, name, attrs, missing):
                identity = e.identity
                map_key = (identity[0], e.item, e.instrument, identity[4], e.asset)
                cell = groups.setdefault(identity, len(groups) + 1)
                link = mapping.setdefault(map_key, len(mapping) + 1)
                totals[identity[0]] += 1
                kept.add(identity)
                event_id += 1
                if e.legs:
                    # Pair IDs are unordered. The anchor, direction and calibrated
                    # percent or bp move can change from one event to the next.
                    terms = [event_id, e.tenor]
                    for role, (ticker, side, strike) in zip(("leg_a", "leg_b"), e.legs, strict=True):
                        leg_key = (identity[0], e.item, e.instrument, role, ticker)
                        terms.extend((mapping.setdefault(leg_key, len(mapping) + 1), side, strike))
                    joint.writerow(terms)
                # Keep extra precision for re-aggregating signed moves. Two
                # large opposing moves can have a very small sample mean.
                row = [event_id, cell, link, e.obs, e.available, e.stamp, e.score, format(sd, ".9g")]
                path = [event_id]
                day = known(e)
                tag = lookup.get(day, (0, 0))
                for h in forward.HORIZONS:
                    m = measures.get(h)
                    if m is None:
                        row.append("")
                        path.extend(["", ""])
                        continue
                    samples[identity, h].append((day_num(e.available), *m))
                    if states:
                        tags[identity, h].append(tag)
                    bases[identity, h].add((e.legs or e.asset, e.year))
                    # The exported endpoint must distinguish both strikes hit
                    # from a sub-threshold move that rounds up to exactly 100.
                    raw = format(m[0], ".9g")
                    if e.legs and m[0] < 100 and raw == "100":
                        raw = str(float(m[0]))
                    row.append(raw)
                    path.extend((format(m[2], ".9g"), format(m[4], ".9g")))
                events.writerow([*row, day, *tag])
                excursions.writerow(path)

            print(f"{name}: {len(kept)} populated groups, {sum(totals.values())} cumulative outcomes", flush=True)
            outcomes = Outcomes(ctx)
            for identity in sorted(kept):
                years = {h: bases.pop((identity, h), set()) for h in forward.HORIZONS}
                controls = defaultdict(list)
                # Reuse the same historical risk calculation for all horizons
                # of a pair and its dated strikes. Recent years can differ by h.
                for asset, y in sorted(set.union(*years.values())):
                    for h, included in years.items():
                        if (asset, y) in included:
                            controls[h].append(outcomes.baseline(asset, y, h))
                summaries, splits = [], []
                for h in forward.HORIZONS:
                    points = samples.pop((identity, h), [])
                    if points:
                        control = np.concatenate(controls.pop(h))
                        if not len(control):
                            raise ValueError(f"Missing baseline {identity}")
                    else:
                        control = None
                    # statistics() sorts in place. Join states before that
                    # sort, to the same observed and complete horizon paths.
                    if states:
                        splits.append(regimes.summarize(tags.pop((identity, h), []), [r[2] for r in points]))
                    summaries.append(statistics(points, control, identity[3], identity[4] == "joint"))
                record(identity, summaries)
                if states:
                    table["regimes"]["cells"][forward.key(identity)] = splits

        _catalog(ctx, table, live, missing)
        table["yields"] = sorted(table["yields"])
        for rows in live.values():
            for row in rows:
                for role, unit in forward._roles(row, table):
                    try:
                        attrs.add(forward.group(forward.resolve(row, table), role, unit)[:-1])
                    except KeyError:
                        # Older desk snapshots can omit flip or confluence detail.
                        # The native tab edition is authoritative for those rows.
                        if "also_flagged_by" not in row:
                            raise
        for family in sorted(attrs):
            for bucket in forward.BANDS:
                identity = family + (bucket,)
                if identity not in groups:
                    record(identity, [statistics([], None, family[3])] * 3)

    notes = _mapping(ctx)
    with (output / "mapping.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["map", "tab", "id", "instrument", "role", "outcome", "unit", "source",
                    "first", "last", "sessions", "note"])
        for label in sorted(notes):
            link = mapping.setdefault(label, len(mapping) + 1)
            target, joint = label[-1], label[-2] == "joint"
            tape = ctx.prices.get(target)
            availability = [str(tape.index[0].date()), str(tape.index[-1].date()), len(tape)] if tape is not None else ["", "", ""]
            source = "Both legs on common sessions" if joint else ctx.sources.get(target, "Unavailable")
            tab, _, instrument, role, _ = label
            fallback = table["basis"].get(tab, {}).get(target if tab == "hybrid" else instrument)
            unit = "% strike" if joint else ctx.units.get(target, fallback or ("bp" if role == "yield" else "%"))
            w.writerow([link, *label, unit, source, *availability, " / ".join(sorted(notes[label]))])
    if set(mapping) != set(notes):
        raise ValueError("Orphaned event mapping")
    if check_coverage and set(totals) != forward.TABS:
        raise ValueError("Missing an entire attention source")
    forward.validate_table(table)
    with (output / "coverage.csv").open("w", newline="", encoding="utf-8") as f:
        coverage = csv.writer(f, lineterminator="\n")
        coverage.writerow(["source", "rank", "id", "obs_date", "score", "cell", *IDENTITY, "n2", "n5", "n10"])
        for source, rows in live.items():
            counts = Counter()
            for i, r in enumerate(rows, 1):
                matched = forward.lookup(r, table)
                if not matched:
                    # A new instrument (e.g. a fresh angle-sweep ticker) can appear between rebuilds. Report it and
                    # fail only if a source is broadly unmapped; the row simply shows no "After similar".
                    counts["unmapped"] += 1
                    print(f"{source}: unmapped live row {r['id']}", flush=True)
                    continue
                counts["mapped"] += 1
                for outcome in (matched, *matched.get("others", [])):
                    identity = forward.group(r, outcome["role"], outcome["unit"], outcome["direction"])
                    samples = [outcome[f"h{h}"]["n"] for h in forward.HORIZONS]
                    coverage.writerow([source, r.get("_desk_rank", i), r["id"], r["obs_date"], r["score"], groups[identity],
                                       *identity, *samples])
                    if outcome is matched:
                        counts["thin" if 0 < samples[1] < 20 else "empty" if not samples[1] else "full"] += 1
            if check_coverage and rows and counts["unmapped"] > max(2, len(rows) // 10):
                raise ValueError(f"{source}: {counts['unmapped']} of {len(rows)} live rows unmapped")
            print(f"{source}: {counts['mapped']}/{len(rows)} primary 5d rows mapped, "
                  f"{counts['empty']} empty, {counts['thin']} thin, {counts['full']} n>=20", flush=True)
    data = json.dumps(table, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
    if len(data.encode()) > forward.MAX_BYTES and "regimes" in table:
        # Preserve the original publication if new coverage consumes the budget.
        del table["regimes"]
        print("Regime split withheld: reader budget", flush=True)
        data = json.dumps(table, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
    if len(data.encode()) > forward.MAX_BYTES:
        raise ValueError("Forward table exceeded its reader limit")
    (output / "forward_table.json").write_text(data, encoding="utf-8")
    # Diagnostics never enter the public data branch. Review for the research note.
    (ctx.cache / "coverage.json").write_text(json.dumps(
        dict(outcomes=totals, missing=sorted(ctx.missing | missing)), indent=2))
    return table
