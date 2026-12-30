"""Add up each *existing* US lift by which conditions the comparison dates met.

No filtering, refitting or additional rate estimates. The matched expectation
is linear in the sampled observations, including with sampling without
replacement. Keep every case, every pool size and the original denominator.
"""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
from math import isclose

from control_dates import HERE, POOLS, encode, rows
from release_evidence import STATUSES, classify

COLUMNS = ("neither", "turn_only", "no_turn", "continuing", "cooldown", "fresh")
LIFTS = dict(zip(POOLS, ("lift_pp", "state_lift_pp", "same_transition_lift_pp"), strict=True))


def label(r):
    state, releases = int(r["state"]), int(r["releases"])
    assert state in (0, 1) and releases in (0, 1)
    if state and releases:
        assert r["status"] in COLUMNS[3:]
        return r["status"]
    assert r["status"] == "off"
    if releases:
        return "turn_only"
    return "no_turn" if state else "neither"


def strata(group, pool):
    """Keys are taken from the original control ledger, including its missing-state codes."""
    cells = defaultdict(list)
    for r in group:
        if pool != "all" and r["state"] != "1":
            continue
        k = (r["date"][5:7], r["phase"], r["prior_state"] if pool == "same_transition" else None)
        cells[k].append(r)
    for members in cells.values():
        cases = [m for m in members if label(m) == "fresh"]
        if not cases:
            continue
        expected = (
            len(members),
            sum(int(m["hit"]) for m in members),
            len(cases),
            sum(int(m["hit"]) for m in cases),
        )
        for r in members:
            assert tuple(int(r[pool + "_" + s]) for s in ("n", "hits", "cases", "case_hits")) == expected
        yield cases, members


def split(case, members, total):
    """Each comparison contributes (case sign - its sign) / (cases * stratum size)."""
    weight = Fraction(100, total * len(members))
    counts = Counter()
    hits = Counter()
    for r in members:
        name = label(r)
        counts[name] += 1
        hits[name] += int(r["hit"])
    amounts = {s: weight * (int(case["hit"]) * counts[s] - hits[s]) for s in COLUMNS}
    return {s: weight * counts[s] for s in COLUMNS}, amounts


def matches(a, b):
    assert isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-10), (a, b)


def analyse(q, panel, evidence, pools):
    key = q["id"]
    n = int(q["n_episodes"])
    for pool in POOLS:
        terms = []
        weights, by_source, amounts = Counter(), Counter(), Counter()
        for cases, members in strata(panel, pool):
            # A fresh case can be sampled against another fresh case. These
            # terms cancel in each complete stratum, even when counts differ.
            internal = 0
            for case in cases:
                mass, pp = split(case, members, n)
                matches(sum(pp.values()), case[pool + "_contribution_pp"])
                internal += pp["fresh"]
                source = evidence[key, case["date"]]
                weights.update(mass)
                by_source[source] += sum(pp.values())
                amounts.update(pp)
                terms.append(
                    dict(
                        id=key,
                        pool=pool,
                        date=case["date"],
                        prior_state=case["prior_state"],
                        release_status=source,
                        n=len(members),
                        cases=len(cases),
                        total_pp=sum(pp.values()),
                        **{s + "_pp": pp[s] for s in COLUMNS},
                    )
                )
            assert internal == 0
        assert len(terms) == n == len({r["date"] for r in terms}) and sum(weights.values()) == 100
        assert amounts["fresh"] == 0 and sum(amounts.values()) == sum(by_source.values())
        for r in pools:
            matches(
                sum(t["total_pp"] for t in terms if t["prior_state"] == r["prior_state"]),
                r[pool + "_contribution_pp"],
            )
        target = q[LIFTS[pool]]
        if q["state"] == "all":
            assert weights["neither"] == weights["turn_only"] == 0
            target = target or q["lift_pp"]
        matches(sum(amounts.values()), target)
        summary = dict(
            id=key,
            pool=pool,
            cases=n,
            total_pp=sum(amounts.values()),
            **{k + "_pp": amounts[k] for k in COLUMNS},
            **{k + "_weight_pct": weights[k] for k in COLUMNS},
            **{"assigned_" + k + "_pp": by_source[k] for k in STATUSES},
        )
        yield terms, summary


def formatted(items):
    return [
        {k: format(float(v), ".15g") if isinstance(v, Fraction) else str(v) for k, v in row.items()}
        for row in items
    ]


def build():
    panels, legs, previous = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows("control_dates.csv.gz"):
        panels[r["id"]].append(r)
    for r in rows("release_evidence.csv"):
        if r["sample"] == "discovery":
            legs[r["id"], r["decision"]].append(r)
    for r in rows("transition_support.csv"):
        previous[r["id"]].append(r)
    evidence = {k: classify(inputs) for k, inputs in legs.items()}
    assert set(evidence) == {
        (k, d["date"]) for k, group in panels.items() for d in group if d["status"] == "fresh"
    }
    terms, summary = [], []
    for q in rows("odds_map.csv"):
        key = q["id"]
        for cases, row in analyse(q, panels[key], evidence, previous[key]):
            terms.extend(cases)
            summary.append(row)
    assert len(terms) == 3 * 486 and len(summary) == 3 * 20
    return formatted(terms), formatted(summary)


def draw(summary):
    """One fixed order and scale. Each panel adds to the same row total."""
    from html import escape
    from odds_chart import INK, LABEL, MUTED, NEG, POS, RULE, US

    data = [r for r in summary if r["pool"] == "all"]
    assert len(data) == 20 and set(r["id"] for r in data) == set(LABEL)
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1012" viewBox="0 0 1200 1012" role="img" aria-labelledby="title desc">',
        '<title id="title">Two decompositions of US lift</title>',
        '<desc id="desc">The bars group the matched dates by state and turn. The five right columns attribute the same lift to the evidence for the initial turn. Both use the original matched observations and weights.</desc>',
        '<rect width="1200" height="1012" fill="#fff"/>',
        '<g font-family="Arial, Liberation Sans, sans-serif">',
    ]

    def text(x, y, content, size=16, color=INK, w=400, a="start"):
        out.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{w}" text-anchor="{a}">{escape(str(content))}</text>'
        )

    def box(x, y, width, h, color):
        out.append(f'<rect x="{x:.3f}" y="{y}" width="{width:.3f}" height="{h}" fill="{color}"/>')

    def number(x, y, value, ink=INK, bold=False):
        txt = f"{value:.1f}".replace("-", "−") if value else "·"
        text(x, y, txt, 16, ink if value else MUTED, 700 if bold else 400, "end")

    text(25, 33, "C09    /    US FRESH EPISODES", 15, POS, 700)
    text(1175, 33, "PERCENTAGE POINTS    •    THROUGH 16 DEC 2026", 15, MUTED, 700, "end")
    text(25, 75, "Where did the lift come from?", 34, INK, 700)
    text(
        25,
        107,
        "In Q09, 21.2 of the 32.2 points came from comparison dates when SPX was outside a 10% drawdown.",
        20,
        MUTED,
    )
    text(
        25,
        140,
        "Each side adds to the same US total, before rounding. Both use the original months, phases and weights.",
        17,
        INK,
        700,
    )
    box(18, 158, 1164, 65, "#edf3f6")
    text(25, 184, "US CONDITION", 14, INK, 700)
    text(354, 184, "WHAT WAS TRUE ON THE COMPARISON DATE?", 14, INK, 700)
    text(820, 184, "WHAT SUPPORTS THE TURN AT THE ONSET?", 14, INK, 700)
    text(25, 211, "ID", 15, MUTED, 700)
    text(79, 211, "Input", 15, MUTED, 700)
    text(334, 211, "Total", 15, INK, 700, "end")
    colors = (US, POS, "#97531d")
    for x in (0, 20, 40, 50):
        text(354 + x * 4.45, 211, x, 14, MUTED, 400, "middle")
    for x, name, c in zip((657, 723, 787), ("State off", "No turn", "Repeat"), colors):
        text(x, 211, name, 14, c, 700, "end")
    for x, h in zip((870, 952, 1024, 1110, 1173), ("Archive", "Calendar", "Market", "Unverified", "Absent")):
        text(x, 211, h, 14, NEG if h == "Absent" else INK, 700, "end")
    for i, r in enumerate(data):
        k = r["id"]
        y = 240 + 32 * i
        if k == "Q09" or i % 2:
            box(18, y - 16, 1164, 32, "#fff1cf" if k == "Q09" else "#f4f7fa")
        text(25, y + 5, k, 16, INK, 700)
        text(79, y + 5, LABEL[k])
        v = float(r["total_pp"])
        number(334, y + 5, v, INK, True)
        values = (
            float(r["neither_pp"]) + float(r["turn_only_pp"]),
            float(r["no_turn_pp"]),
            float(r["continuing_pp"]) + float(r["cooldown_pp"]),
        )
        assert min(values) >= 0 and float(r["fresh_pp"]) == 0
        matches(sum(values), v)
        left = 354
        for value, color, right in zip(values, colors, (657, 723, 787)):
            if value:
                box(left, y - 7, 4.45 * value, 14, color)
            left += 4.45 * value
            number(right, y + 5, value, color, True)
        assert left < 610
        for name, right in zip(STATUSES, (870, 952, 1024, 1110, 1173)):
            number(
                right,
                y + 5,
                float(r["assigned_" + name + "_pp"]),
                NEG if name == "absent" else INK,
                name == "absent",
            )
    box(803, 158, 1.5, 706, RULE)
    box(18, 874, 1164, 1.5, RULE)
    text(
        25,
        903,
        "State off includes dates with or without a turn. No turn means the state requirement was met but a required turn was missing.",
        17,
    )
    text(
        25,
        930,
        "Repeat covers ongoing flags and early restarts. Fresh dates cancel against one another. A dot means zero.",
        17,
    )
    text(
        25,
        957,
        "The right side uses the original release audit. Unverified means incomplete evidence. Absent means the dated issue lacked the turn.",
        16,
        MUTED,
    )
    text(
        25,
        983,
        "Q03 illustrates the distinction. Missing factory-hours turns account for 21.5 points of the 35.4-point lift.",
        16,
        INK,
        700,
    )
    out += ["</g>", "</svg>"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    terms, summary = build()
    for name, data in (("lift_breakdown.csv", summary), ("lift_by_date.csv.gz", terms)):
        dest = HERE / name
        raw = encode(data)
        if args.check:
            assert (gzip.decompress(dest.read_bytes()) if name.endswith(".gz") else dest.read_bytes()) == raw
        else:
            dest.write_bytes(gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)
    chart = HERE / "lift_breakdown.svg"
    if args.check:
        assert chart.read_text() == draw(summary)
    else:
        chart.write_text(draw(summary))
    print("All 60 existing lifts sum from 486 US cases and their recorded comparisons.")
