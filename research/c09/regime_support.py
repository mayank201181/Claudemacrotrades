"""Which dates account for the existing US regime comparisons?

Attribute the original month-and-phase difference three ways. For each
published regime also identify the outside dates contributing to its own
rematched estimate. No new conditioning combinations are evaluated.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction

from control_dates import HERE, encode, rows, verify

AXES = {"trend": ("bull", "bear"), "fed": ("hiking", "cutting", "pause"), "vix": ("high_vix", "low_vix")}
PARTS = ("neither", "turn_only", "state_only", "repeat")
ZERO = Fraction(0)


def pp(x):
    return format(float(x), ".15g") if x is not None else ""


def component(r):
    """Classify each comparison outside the measured onsets."""
    assert r["status"] != "fresh"
    i = int(r["releases"]) + 2 * int(r["state"])
    assert (i == 3) == (r["status"] in {"continuing", "cooldown"})
    return PARTS[i]


def detail(cases, pool, n):
    """Within one month, phase and regime, case-against-case pairs cancel."""
    assert 0 < len(cases) <= min(n, len(pool))
    h = sum(int(r["hit"]) for r in pool)
    k = len(cases)
    j = sum(int(r["hit"]) for r in cases)
    other = [r for r in pool if r["status"] != "fresh"]
    assert len(other) == len(pool) - k
    net = ZERO
    for case in cases:
        sign = int(case["hit"])
        different = [x for x in other if x["hit"] != case["hit"]]
        per_date = Fraction(100 * (2 * sign - 1), n * len(pool))
        amounts = {s: per_date * sum(component(r) == s for r in different) for s in PARTS}
        cross = per_date * sum(r["trend"] != case["trend"] for r in different)
        value = per_date * len(different)
        assert value == sum(amounts.values())
        net += value
        yield dict(
            decision=case["date"],
            hit=sign,
            trend=case["trend"],
            fed=case["fed"],
            vix=case["vix"],
            phase=case["phase"],
            pool_n=len(pool),
            pool_hits=h,
            cases=k,
            case_hits=j,
            spare=len(other),
            variable=int(len(other) > 0 and 0 < h < len(pool)),
            both_spare_signs=int(0 < h - j < len(other)),
            other_dates="|".join(r["date"] for r in other),
            different_dates="|".join(r["date"] for r in different),
            contribution_pp=value,
            opposite_trend_pp=cross,
            **{key + "_pp": v for key, v in amounts.items()},
        )
    assert net == Fraction(100, n) * (j - Fraction(k * h, len(pool)))


def for_split(name, axis, regime, all_cases, panel, reference):
    cases = [r for r in all_cases if r[axis] == regime]
    n, total = len(cases), len(all_cases)
    pools = defaultdict(list)
    for r in panel:
        if r[axis] == regime:
            pools[r["phase"], r["date"][5:7]].append(r)
    records = []
    for pool in pools.values():
        sample = [r for r in pool if r["status"] == "fresh"]
        if sample:
            records.extend(detail(sample, pool, n))
    records.sort(key=lambda r: r["decision"])
    assert [r["decision"] for r in records] == [r["date"] for r in cases]
    hits = sum(r["hit"] for r in records)
    free = sum(r["spare"] > 0 for r in records)
    expected = sum((Fraction(r["pool_hits"], r["pool_n"]) for r in records), ZERO)
    difference = hits - expected
    initial = sum((int(r["hit"]) - Fraction(int(r["all_hits"]), int(r["all_n"])) for r in cases), ZERO)
    contribution = 100 * difference / total
    mix = 100 * (initial - difference) / total
    terms = {k: sum((r[k] for r in records), ZERO) for k in ("opposite_trend_pp", *(s + "_pp" for s in PARTS))}
    assert sum(terms[s + "_pp"] for s in PARTS) == 100 * difference / (n or 1)
    assert sum(r["contribution_pp"] for r in records) == 100 * difference / (n or 1)
    lift = 100 * difference / n if n else None
    verify(dict(n_episodes=n, hits=hits, expected=expected, free=free, lift_pp=lift), reference)
    identity = dict(id=name, axis=axis, regime=regime)
    summary = dict(
        **identity,
        all_cases=total,
        episodes=n,
        hits=hits,
        spare=free,
        variable=sum(r["variable"] for r in records),
        both_spare_signs=sum(r["both_spare_signs"] for r in records),
        lift_pp=pp(lift),
        **{k: pp(v if n else None) for k, v in terms.items()},
        within_weighted_pp=pp(contribution),
        mix_weighted_pp=pp(mix),
        original_weighted_pp=pp(contribution + mix),
    )
    details = [
        dict(**identity, **{k: pp(v) if isinstance(v, Fraction) else v for k, v in r.items()}) for r in records
    ]
    return summary, details, contribution, mix


def build():
    order = [r["id"] for r in rows("odds_map.csv")]
    splits = {(r["id"], r["sample"]): r for r in rows("odds_splits.csv")}
    panels = defaultdict(list)
    for r in rows("control_dates.csv.gz"):
        panels[r["id"]].append(r)
    summary, details, weights = [], [], []
    assert panels.keys() == set(order) and len(order) == 20
    for name in order:
        panel = panels[name]
        cases = [r for r in panel if r["status"] == "fresh"]
        for axis, regimes in AXES.items():
            assert all(r[axis] in (*regimes, "unknown") for r in panel)
            within = mix = ZERO
            for regime in regimes:
                info, items, a, b = for_split(name, axis, regime, cases, panel, splits[name, regime])
                summary.append(info)
                details.extend(items)
                within += a
                mix += b
            unknown = [r for r in cases if r[axis] == "unknown"]
            missing = sum(
                (int(r["hit"]) - Fraction(int(r["all_hits"]), int(r["all_n"])) for r in unknown), ZERO
            )
            unclassified = 100 * missing / len(cases)
            total = within + mix + unclassified
            verify(dict(lift_pp=total, n_episodes=len(cases)), splits[name, "all"])
            weights.append(
                dict(
                    id=name,
                    axis=axis,
                    n=len(cases),
                    known=len(cases) - len(unknown),
                    original_pp=pp(total),
                    within_pp=pp(within),
                    mix_pp=pp(mix),
                    unknown_pp=pp(unclassified),
                )
            )
    assert (len(summary), len(details), len(weights)) == (140, 1178, 60)
    return summary, details, weights


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--write", action="store_true", help="Write derived tables instead of verifying their bytes"
    )
    args = cli.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    for name, table in zip(("regime_support", "regime_cases", "regime_weights"), build(), strict=True):
        path = HERE / (name + ".csv")
        data = encode(table)
        if args.write:
            path.write_bytes(data)
        else:
            assert path.read_bytes() == data
        print(name, len(table))


if __name__ == "__main__":
    main()
