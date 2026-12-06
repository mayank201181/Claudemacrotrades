"""Compare two immutable dashboard exports at the same as-of, using only their public statistics.

Each input directory has hybrid/ and vol/ subdirectories from the two pinned data branches.
For the primary Hybrid statistic, use hybrid_change.csv, tenor=21, cohort=1Y, scope=default_comparable.
This is 100 * joint hits / matured windows (percentage points) in Evolving. A row identifies an
ordered anchor/partner, anchor direction, partner side, unchanged anchor move and expiry cutoff.
At least one leg is a bilateral FX pair. Both releases must show the row under the default
related-pair filter. Candidate strikes are recalibrated independently, so the statistic measures
the change a reader sees, including any changed candidate strike or matched historical window set.
An identical-strike subset and population counts identify those effects. All three Evolving tenors
and five published cohorts use the same controls. A different maturity cutoff or candidate side
remains visible in all_matched_live_controls. Held statistics cannot establish recalculation.

For Vol select tenor=21, scope=same_dates and previous_convention=all. classic_rv is the completed
window's annualized square-root mean squared daily log change in percent. Changes are annualized
volatility points, and each pair's old and new start/end dates must agree. The all_displayed view
includes shifted dates. Each pair's previous fixing is recorded to separate the H.10 subset.

fx_coverage.csv uses the complete published pair history as denominator. A NY17 cross requires
aligned 17:00 legs. The result does not claim a market observation on a date absent from all feeds.
"""

import argparse
import base64
import csv
import gzip
import json
from collections import Counter, defaultdict
from math import isclose, isfinite
from pathlib import Path

import numpy as np


def read(path):
    return json.loads(path.read_bytes())


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def bilateral(index):
    return {
        r["symbol"]: r
        for r in index["universe"]
        if r.get("asset_class") == "fx" and len(r["symbol"]) == 6 and r["symbol"].isalpha()
    }


def cut(row):
    fixing = row.get("fixing", "")
    if "Mixed observation" in fixing:
        return "mixed clocks"
    if "12:00 America/New_York" in fixing:
        return "NY noon"
    if "UTC calendar" in fixing:
        return "UTC daily"
    if "17:00 America/New_York" in fixing:
        return "NY 17:00"
    if "ECB" in fixing:
        return "ECB reference"
    return "other vendor close"


def percent(n, d):
    return 100 * n / d if d else None


def coverage(indexes, testing):
    records = []
    for tab, (old_index, new_index) in indexes.items():
        prior, current = bilateral(old_index), bilateral(new_index)
        missing = sorted(prior.keys() - current.keys())
        if missing:
            raise ValueError(f"{tab} dropped previously published FX pairs: {missing}")
        for pair, meta in sorted(current.items()):
            profile = meta.get("fx_coverage")
            if not isinstance(profile, dict):
                if testing:
                    continue
                raise ValueError(f"{tab} {pair} lacks a complete NY coverage audit")
            n, ny, noon = (profile[k] for k in ("rows", "ny17_rows", "h10_rows"))
            counts = profile["source_counts"]
            if n != ny + noon or n != sum(counts.values()) or counts.get("h10-noon", 0) != noon:
                raise ValueError(f"{tab} {pair} mixes incompatible coverage denominators")
            ny_pct = percent(ny, n)
            supplied = profile.get("ny17_pct")
            if n and (supplied is None or not isclose(ny_pct, supplied, abs_tol=0.011)):
                raise ValueError(f"{tab} {pair} NY share inconsistent with source counts")
            records.append(
                {
                    "tab": tab,
                    "pair": pair,
                    "previous_convention": cut(prior[pair]) if pair in prior else "",
                    "before_first_date": prior.get(pair, {}).get("first_date"),
                    "before_last_date": prior.get(pair, {}).get("last_date"),
                    "before_observations_if_published": prior.get(pair, {}).get("rows"),
                    "first_date": profile["first_date"],
                    "last_date": profile["last_date"],
                    "published_observations": n,
                    "ny17_observations": ny,
                    "h10_noon_observations": noon,
                    "ny17_percent": ny_pct,
                    "h10_noon_percent": percent(noon, n),
                    "over_95_percent": bool(n and ny_pct > 95),
                    "latest_source": profile["latest_source"],
                    "source_counts": json.dumps(counts, sort_keys=True, separators=(",", ":")),
                }
            )
    return records


def metric(values):
    if not values:
        return {
            "n": 0,
            "median_change": None,
            "median_abs": None,
            "p90_abs": None,
            "p99_abs": None,
            "max_abs": None,
        }
    signed = np.asarray(values, dtype=float)
    q = np.quantile(abs(signed), [0.5, 0.9, 0.99, 1.0])
    return dict(
        n=len(values),
        median_change=float(np.median(signed)),
        **dict(zip(("median_abs", "p90_abs", "p99_abs", "max_abs"), map(float, q))),
    )


def load_shard(path, index):
    shard = read(path)
    if shard["build_id"] != index["build_id"] or shard["as_of"] != index["as_of"]:
        raise ValueError(f"Mixed build at {path}")
    return shard


def contract_rows(shard):
    rows = json.loads(gzip.decompress(base64.b64decode(shard["data"])))
    cols = {name: i for i, name in enumerate(shard["columns"])}
    records = {}
    for row in rows:
        ci = row[cols["ci"]]
        key = (shard["candidates"][ci], shard["tenors"][row[cols["ti"]]], shard["cohorts"][row[cols["si"]]])
        n, hits = row[cols["n"]], row[cols["j"]]
        if key in records or not (n > 0 and 0 <= hits <= n):
            raise ValueError(f"Duplicate or invalid evolving row {key}")
        records[key] = (
            100 * hits / n,
            row[cols["side"]],
            row[cols["move"]],
            row[cols["end"]],
            shard["candidate_status"][ci].get("status") == "carried",
            n,
        )
    return records


def hybrid_stats(old, new, indexes):
    old_idx, new_idx = indexes
    old_fx = bilateral(old_idx)
    fx = set(old_fx) & set(bilateral(new_idx))
    related = set(old_idx["related"]["pairs"]) | set(new_idx["related"]["pairs"])
    values, audits = defaultdict(list), defaultdict(Counter)
    tails = []
    for file in sorted((new / "evolving").glob("*_*.json")):
        anchor, direction = file.stem.rsplit("_", 1)
        older = old / "evolving" / file.name
        if direction not in ("up", "down") or not older.exists():
            continue
        sh0, sh1 = load_shard(older, old_idx), load_shard(file, new_idx)
        if (sh0["anchor"], sh0["direction"], sh0["anchor_move"]) != (
            sh1["anchor"],
            sh1["direction"],
            sh1["anchor_move"],
        ):
            raise ValueError(f"Anchor selection changed in {file}")
        before, after = map(contract_rows, (sh0, sh1))
        for key in sorted(before.keys() | after.keys()):
            partner, tenor, cohort = key
            if anchor not in fx and partner not in fx:
                continue
            g = (tenor, cohort)
            audit = audits[g]
            if key not in after:
                audit["old_only"] += 1
                continue
            if key not in before:
                audit["new_only"] += 1
                continue
            a, b = before[key], after[key]
            audit["matched_controls"] += 1
            if a[4] or b[4]:
                audit["carried"] += 1
                continue
            delta = b[0] - a[0]
            values[g + ("all_matched_live_controls",)].append(delta)
            if a[1] != b[1]:
                audit["direction_changed"] += 1
                continue
            if a[3] != b[3]:
                audit["expiry_changed"] += 1
                continue
            if "__".join(sorted((anchor, partner))) in related:
                audit["related_either_version"] += 1
                continue
            values[g + ("default_comparable",)].append(delta)
            if anchor in fx and partner in fx:
                values[g + ("bilateral_fx_both_legs",)].append(delta)
            old_cuts = {cut(old_fx[s]) for s in (anchor, partner) if s in old_fx}
            if "NY noon" in old_cuts or "mixed clocks" in old_cuts:
                values[g + ("at_least_one_old_noon_leg",)].append(delta)
            if a[2] != b[2]:
                audit["recalibrated_candidate_strike"] += 1
            else:
                values[g + ("identical_calibrated_strike",)].append(delta)
            if a[5] != b[5]:
                audit["different_window_count"] += 1
            if g == (21, "1Y"):
                tails.append(
                    {
                        "anchor": anchor,
                        "anchor_direction": direction,
                        "candidate": partner,
                        "candidate_side": b[1],
                        "old_joint_hr_pct": a[0],
                        "new_joint_hr_pct": b[0],
                        "change_pp": delta,
                        "old_n": a[5],
                        "new_n": b[5],
                        "strike_changed": a[2] != b[2],
                    }
                )
    summary = [
        dict(tenor=tenor, cohort=cohort, scope=scope, **metric(v))
        for (tenor, cohort, scope), v in sorted(values.items())
    ]
    columns = (
        "matched_controls",
        "old_only",
        "new_only",
        "carried",
        "direction_changed",
        "expiry_changed",
        "related_either_version",
        "recalibrated_candidate_strike",
        "different_window_count",
    )
    flow = [dict(tenor=t, cohort=c, **{k: a[k] for k in columns}) for (t, c), a in sorted(audits.items())]
    return summary, flow, sorted(tails, key=lambda r: -abs(r["change_pp"]))[:15]


def rank_overlap(indexes):
    before, after = (index["evolving"] for index in indexes)
    if before["defaults"] != after["defaults"]:
        raise ValueError("Global Evolving defaults changed between releases")
    rows = []
    for board in ("strengthening", "breaking_down"):
        for depth in (10, 50):
            old, new = [
                [tuple(r[k] for k in ("a", "adir", "b", "bdir")) for r in doc[board][:depth]]
                for doc in (before, after)
            ]
            common = set(old) & set(new)
            rows.append(
                {
                    "board": board,
                    "depth": depth,
                    "n_before": len(old),
                    "n_after": len(new),
                    "same_contract_members": len(common),
                    "same_rank": sum(a == b for a, b in zip(old, new)),
                    "member_retention_pct": percent(len(common), len(old)),
                }
            )
    return rows


def vol_stats(old, new, indexes):
    oi, ni = indexes
    old_fx, new_fx = bilateral(oi), bilateral(ni)
    rows, changes = [], defaultdict(list)
    for pair in sorted(old_fx.keys() & new_fx.keys()):
        a, b = (
            load_shard(old / "assets" / (pair + ".json"), oi),
            load_shard(new / "assets" / (pair + ".json"), ni),
        )
        previous_cut = cut(old_fx[pair])
        for t in sorted(a["tenors"].keys() & b["tenors"].keys(), key=int):
            a_current, b_current = (asset["tenors"][t]["current"] or {} for asset in (a, b))
            x, y = a_current.get("classic_rv"), b_current.get("classic_rv")
            available = all(isinstance(value, (float, int)) and isfinite(value) for value in (x, y))
            changed_dates = (a_current.get("start"), a_current.get("end")) != (
                b_current.get("start"),
                b_current.get("end"),
            )
            carried = a.get("status") == "carried" or b.get("status") == "carried"
            status = (
                "unavailable"
                if not available
                else "carried"
                if carried
                else "different_dates"
                if changed_dates
                else "same_dates"
            )
            delta = y - x if available else None
            rows.append(
                {
                    "pair": pair,
                    "tenor": int(t),
                    "previous_convention": previous_cut,
                    "comparison": status,
                    "old_start": a_current.get("start"),
                    "old_end": a_current.get("end"),
                    "new_start": b_current.get("start"),
                    "new_end": b_current.get("end"),
                    "change_annualized_vol_points": delta,
                }
            )
            if available and not carried:
                changes[(int(t), "all_displayed", "all")].append(delta)
                if not changed_dates:
                    changes[(int(t), "same_dates", "all")].append(delta)
                    changes[(int(t), "same_dates", previous_cut)].append(delta)
    return rows, [
        dict(tenor=t, scope=scope, previous_convention=cut_name, **metric(values))
        for (t, scope, cut_name), values in sorted(changes.items())
    ]


def compare(old, new, output, self_test=False):
    indexes = {
        tab: (read(old / tab / (tab + ".json")), read(new / tab / (tab + ".json")))
        for tab in ("hybrid", "vol")
    }
    dates = {index["as_of"] for sides in indexes.values() for index in sides}
    if len(dates) != 1:
        raise ValueError(f"Require four releases for the same close: {sorted(dates)}")
    if not self_test and any(a["build_id"] == b["build_id"] for a, b in indexes.values()):
        raise ValueError("Same release supplied for the before and after")
    output.mkdir(parents=True, exist_ok=True)
    hybrid, population, tails = hybrid_stats(old / "hybrid", new / "hybrid", indexes["hybrid"])
    vol_rows, vol = vol_stats(old / "vol", new / "vol", indexes["vol"])
    profiles = coverage(indexes, self_test)
    for filename, rows in [
        ("hybrid_change", hybrid),
        ("hybrid_board_overlap", rank_overlap(indexes["hybrid"])),
        ("hybrid_population", population),
        ("hybrid_largest", tails),
        ("vol_change", vol),
        ("vol_pair_change", vol_rows),
        ("fx_coverage", profiles),
    ]:
        if rows:
            write_csv(output / (filename + ".csv"), rows)
    audit = {
        k: {side: index["build_id"] for side, index in zip(("before", "after"), v)}
        for k, v in indexes.items()
    }
    metadata = {"as_of": dates.pop(), "builds": audit, "self_test": self_test}
    if self_test and any(r["max_abs"] != 0 for r in hybrid + vol):
        raise AssertionError("Self-comparison must have zero changes")
    (output / "builds.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--self-test", action="store_true", help="Check an unchanged immutable export against itself"
    )
    args = parser.parse_args()
    print(compare(args.before, args.after, args.output, args.self_test))
