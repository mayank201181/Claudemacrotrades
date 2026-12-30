"""Account for the published foreign lift without adding, dropping or rescoring observations.

The dated record already contains both contributions. Each partition below
sums back to the same aggregate. The US outcome is known only retrospectively.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from math import fsum, isclose

from control_dates import encode
from release_evidence import STATUSES, classify
from turn_attribution import HERE, rows

WEIGHTS = {"pooled": "odd_lift_pp", "equal_block": "odd_equal_time_lift_pp"}
GROUPS = {
    "timing": ("same_hit", "same_miss", "same_turn", "near", "far"),
    "us_status": ("shared", "continuing", "cooldown", "off", "unmeasured", "no_record"),
    "us_evidence": (*STATUSES, "no_assignment"),
}


def timing(r):
    """Use the existing nearest date and release assignments, in that order."""
    shared = r["same_us_date"] == "True"
    assert shared == bool(r["us_hit"])
    if shared:
        assert r["decision"] == r["same_turns_us"] and r["us_hit"] in ("True", "False")
        return "same_hit" if r["us_hit"] == "True" else "same_miss"
    if r["same_turns_us"]:
        assert r["within_spacing"] == "True"
        return "same_turn"
    return "near" if r["within_spacing"] == "True" else "far"


def status(r, flag, pool, regime):
    """Check what the original US clock said on the same decision day."""
    if flag:
        if flag["status"] == "fresh":
            if flag["measured"] == "True":
                assert r["us_hit"] == str(flag["hit"] == "1")
                return "shared"
            assert not pool and flag["measured"] == "False"
            return "unmeasured"
        assert flag["status"] in ("continuing", "cooldown")
        return flag["status"]
    assert regime in ("above_ma", "high_rv")
    if not pool:
        return "no_record"
    assert pool["state"] == "0" and pool["releases"] == "1" and pool["status"] == "off"
    return "off"


def aggregate():
    roster = {q["id"]: q for q in rows("shortlist.csv")}
    flags = {(r["id"], r["decision"]): r for r in rows("flag_history.csv.gz")}
    controls = {(r["id"], r["date"]): r for r in rows("control_dates.csv.gz")}
    legs = defaultdict(list)
    for r in rows("release_evidence.csv"):
        if r["sample"] == "discovery":
            legs[r["id"], r["decision"]].append(r)
    proof = {k: classify(data) for k, data in legs.items()}
    changes = {(r["id"], r["decision"]): r for r in rows("revision_path.csv")}
    assert len(proof) == 486
    tape = defaultdict(list)
    seen = set()
    for r in rows("transfer_dates.csv"):
        q, d = r["id"], r["decision"]
        key = q, d
        assert key not in seen and r["cell"] == roster[q]["cell"]
        seen.add(key)
        r["timing"] = timing(r)
        r["us_status"] = status(r, flags.get(key), controls.get(key), roster[q]["state"])
        assert (r["timing"] in ("same_hit", "same_miss")) == (r["us_status"] == "shared")
        us = q, r["same_turns_us"]
        r["us_evidence"] = proof[us] if us[1] else "no_assignment"
        if r["us_evidence"] == "absent":
            assert us == key and changes[us]["on_schedule"] == "0"
            r["missing_through_end"] = changes[us]["first_stage"] == "later"
        else:
            r["missing_through_end"] = False
        tape[q].append(r)
    assert len(seen) == 933 and tape.keys() == roster.keys()
    return tape


def totals(group):
    return dict(
        dates=len(group),
        observations=sum(int(r["held_n"]) for r in group),
        **{k + "_pp": fsum(float(r[k + "_contribution_pp"]) for r in group) for k in WEIGHTS},
    )


def partition(q, data):
    overall = totals(data)
    assert overall["dates"] == int(q["odd_n_dates"]) and overall["observations"] == int(q["odd_n_episodes"])
    for k, field in WEIGHTS.items():
        assert isclose(overall[k + "_pp"], float(q[field]), rel_tol=0, abs_tol=1e-9)
    for name, keys in GROUPS.items():
        pieces = []
        for k in keys:
            part = totals([r for r in data if r[name] == k])
            pieces.append(part)
            yield dict(id=q["id"], grade=q["grade"], partition=name, group=k, **part)
        for field, value in overall.items():
            assert abs(fsum(w[field] for w in pieces) - value) < 1e-9


def complete():
    tape = aggregate()
    result = []
    counts = Counter()
    for q in rows("odds_map.csv"):
        data = tape[q["id"]]
        for part in partition(q, data):
            counts[part["group"]] += part["observations"]
            result.append(part)
    assert [counts[k] for k in GROUPS["timing"]] == [2429, 784, 567, 231, 327]
    assert [counts[k] for k in GROUPS["us_status"]] == [3213, 354, 90, 619, 36, 26]
    distant = Counter()
    for group in tape.values():
        for r in group:
            if r["timing"] == "far":
                distant[r["us_status"]] += int(r["held_n"])
    assert distant == {"off": 221, "continuing": 47, "unmeasured": 36, "no_record": 23}
    late = totals([r for r in tape["Q03"] if r["missing_through_end"]])
    assert late["observations"] == 78 and round(late["pooled_pp"], 1) == 6.2
    return result


def draw(records):
    from odds_chart import INK, MUTED, NEG, POS, RULE, US
    from selection_chart import Page

    lookup = {(r["id"], r["group"]): r for r in records}
    roster = list(rows("odds_map.csv"))
    assert len(lookup) == len(records)
    less = [
        q["id"]
        for q in roster
        if q["grade"] == "B" and 2 * lookup[q["id"], "shared"]["pooled_pp"] <= float(q["odd_lift_pp"])
    ]
    assert less == ["Q02", "Q08"]
    page = Page(
        "Where the overseas evidence came from",
        "Fourteen of sixteen B grades owe more than half their pooled lift to dates shared with US onsets. Q09 shares all 22 dates. Each column is a contribution to the full lift.",
        1094,
    )
    text, bar = page.text, page.bar
    text(25, 32, "C09    /    GEOGRAPHIC TRANSFER", 15, POS, 700)
    text(1175, 32, "MATCHED LIFT IN PERCENTAGE POINTS    •    16 DEC 2026", 15, MUTED, 700, "end")
    text(25, 76, "How much of the overseas result came on US signal dates?", 32, INK, 700)
    text(
        25,
        111,
        "For 14 of 16 grade B questions, more than half the net lift came on dates shared with the US. Q02 and Q08 are the exceptions.",
        18,
        MUTED,
    )
    text(
        25,
        143,
        "Q09 shares all 22 US dates. US hit dates added 18.0 points overseas. US miss dates cost 5.3 points, leaving 12.7.",
        18,
        INK,
        700,
    )
    bar(16, 163, 1168, 68, "#e9f1f5")
    text(25, 208, "US question", 16, INK, 700)
    text(332, 188, "SAME DAY", 14, US, 700, "middle")
    text(332, 215, "Cases / all", 16, INK, 700, "middle")
    text(533, 188, "SAME US DATE", 14, US, 700, "middle")
    text(824, 188, "DIFFERENT DATE", 14, US, 700, "middle")
    text(1092, 188, "TOTAL LIFT", 14, US, 700, "middle")
    xs = (477, 587, 713, 824, 933, 1092)
    for x, label in zip(xs, ("US hit", "US miss", "Same turn", "Nearby", "Distant", "Pooled"), strict=True):
        text(x, 215, label, 16, INK, 700, "middle")

    def cell(x, y, value, bold=False):
        if value is None:
            text(x, y, "—", 16, MUTED, 400, "middle")
            return
        shade = "#d9efeb" if value > 0 else "#f8e7df"
        if abs(value) >= 5 and not bold:
            bar(x - 48, y - 20, 96, 26, shade)
        col = POS if value > 0 else NEG if value < 0 else MUTED
        fmt = f"{value:+.1f}".replace("-", "−") if abs(value) >= 0.05 else "0.0"
        text(x, y, fmt, 17, col, 700 if bold else 400, "middle")

    for i, q in enumerate(roster):
        key = q["id"]
        y = 256 + i * 33
        if key == "Q09":
            bar(16, y - 23, 1168, 32, "#e1f3f2")
        elif i % 2:
            bar(16, y - 23, 1168, 32, "#f5f8f9")
        if i == 16:
            bar(16, y - 23, 1168, 2, US)
        text(25, y, key, 17, INK, 700)
        text(77, y, q["grade"], 16, POS if i < 16 else MUTED, 700)
        text(112, y, q["market"] + " " + q["direction"] + " · " + q["horizon_sessions"], 16, INK)
        text(332, y, q["odd_same_us_date_n"] + " / " + q["odd_n_episodes"], 16, INK, 400, "middle")
        for x, k in zip(xs[:-1], GROUPS["timing"], strict=True):
            record = lookup[key, k]
            cell(x, y, record["pooled_pp"] if record["observations"] else None)
        cell(xs[-1], y, float(q["odd_lift_pp"]), True)
    for x in (256, 411, 650, 992):
        bar(x, 166, 1, 725, RULE)
    bar(16, 897, 1168, 1, RULE)
    text(
        25,
        929,
        "Each row adds to the full held-market lift before rounding. Shading marks contributions of at least five points in either direction.",
        16,
        INK,
        700,
    )
    text(
        25,
        959,
        "Cases count country observations. US hit and US miss use the direction at the end of the US window, known only in retrospect.",
        16,
        MUTED,
    )
    text(
        25,
        987,
        "Same turn uses the same release or pair on a different date. Nearby uses a different release inside the US episode spacing.",
        16,
        MUTED,
    )
    text(
        25,
        1015,
        "Distant means outside that spacing in both directions. A dash means no such dates. The spacing is 270, 305 or 360 calendar days.",
        16,
        MUTED,
    )
    text(
        25,
        1055,
        "Q03 shares 235 observations with the US. The ten US dates missing the scheduled hours turn supplied 10.2 of 13.8 points.",
        17,
        INK,
        700,
    )
    return page.end()


def format_rows(records):
    for r in records:
        yield {k: format(v, ".15g") if isinstance(v, float) else v for k, v in r.items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    items = complete()
    for name, blob in (
        ("transfer_components.csv", encode(list(format_rows(items)))),
        ("transfer_timing.svg", draw(items).encode()),
    ):
        dest = HERE / name
        if args.check:
            assert dest.read_bytes() == blob
        else:
            dest.write_bytes(blob)
