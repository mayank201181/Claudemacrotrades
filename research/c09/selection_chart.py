"""Describe the two completed selection tests. Only public discovery summaries are used."""

from __future__ import annotations

import argparse
from collections import Counter
from html import escape
import json
from math import isclose
from statistics import median

from odds_chart import INK, MUTED, NEG, POS, RULE, US
from turn_attribution import HERE, rows

RANKS = (1, 2, 3)
DIRECTIONS = ("equity", "currency", "yield", "metal")
TIE = 1e-12


def trials():
    """Compare each observed score only with its own ranking and statistic."""
    a = json.loads((HERE / "selection.json").read_text())
    b = json.loads((HERE / "corrections_b.json").read_text())["selection"]
    original = list(rows("null_top3.csv"))
    observed, *wide = rows("null_top3_b.csv")
    assert observed["draw"] == "0" and observed["kind"] == "observed"
    assert all(r["kind"] == "shifted" for r in wide)
    assert [int(observed[f"cell_{i}"]) for i in RANKS] == b["observed_cells"]
    out = []
    for records, stem, scores, probs in [
        (
            original,
            "score_",
            [a[f"L{i}"]["score"] for i in RANKS],
            [a[f"L{i}"]["rank_p"] for i in RANKS] + [a["joint_p"]],
        ),
        (wide, "rank_", b["observed_ranks"], b["rank_p"] + [b["joint_p"]]),
    ]:
        assert [int(r["draw"]) for r in records] == list(range(1, 1001))
        assert all(
            isclose(float(r["sum3"]), sum(float(r[stem + str(i)]) for i in RANKS), abs_tol=TIE, rel_tol=0)
            for r in records
        )
        parts = []
        for name, value, p in zip(
            [stem + str(i) for i in RANKS] + ["sum3"], [*scores, sum(scores)], probs, strict=True
        ):
            distribution = sorted(float(r[name]) for r in records)
            count = sum(v >= value - TIE for v in distribution)
            assert (1 + count) / 1001 == p
            parts.append((value, distribution, count, p))
        out.append(parts)
    return out


def group(r):
    return (r["family"], int(r["sign"])) if r["mode"] == "forward" else ("event", 0)


def mix():
    by_target = list(rows("selection_mix.csv"))
    targets = list(rows("targets.csv"))
    assert len(targets) == len(by_target) == 786
    summary = {}
    keys = "cells rankable within_n within_matched shifted_rankable shifted_first shifted_second shifted_third shifted_slots observed_slots".split()
    for target, r in zip(targets, by_target, strict=True):
        assert all(r[k] == v for k, v in target.items())
        n = {k: int(r[k]) for k in keys}
        assert 0 <= n["within_matched"] <= n["within_n"] <= n["rankable"] <= n["cells"]
        assert 0 <= n["shifted_rankable"] <= 1000 * n["cells"]
        assert 0 <= n["shifted_first"] <= int(r["shifted_draws"]) <= n["shifted_slots"]
        assert n["shifted_slots"] == n["shifted_first"] + n["shifted_second"] + n["shifted_third"]
        assert bool(r["mean_matched"]) == bool(n["rankable"])
        n["base_sum"] = n["rankable"] * float(r["mean_matched"] or 0)
        summary.setdefault(group(r), Counter()).update(n)
    assert len(summary) == 9
    for family in DIRECTIONS:
        down, up = (summary[family, s] for s in (-1, 1))
        for key in ("cells", "rankable", "shifted_rankable"):
            assert down[key] == up[key]
    return summary


class Page:
    """Self-contained SVG with visible numbers and text alternatives."""

    def __init__(self, title, description, h):
        self.out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" viewBox="0 0 1200 {h}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
            f'<rect width="1200" height="{h}" fill="white"/>',
            '<g font-family="Arial, Liberation Sans, sans-serif">',
        ]

    def text(self, x, y, value, size=17, c=INK, w=400, align="start"):
        self.out.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{align}">{escape(str(value))}</text>'
        )

    def bar(self, x, y, width, height, c):
        self.out.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" fill="{c}"/>'
        )

    def end(self):
        return "\n".join(self.out + ["</g>", "</svg>", ""])


def histogram(values, low, high, bins):
    assert low <= min(values) <= max(values) <= high
    counts = [0] * bins
    for v in values:
        counts[min(bins - 1, int((v - low) * bins / (high - low)))] += 1
    return counts


def draw_ranks():
    a, b = trials()
    page = Page(
        "What a search can find by chance",
        "The three original scores summed to 0.433. That total was reached or exceeded in 871 of 1,000 shifted searches. In the much larger grid the same comparison gave 311 of 1,000.",
        896,
    )
    text, bar = page.text, page.bar
    text(25, 32, "C09    /    SELECTION", 15, POS, 700)
    text(1175, 32, "1,000 SHIFTS PER SEARCH    •    THROUGH 16 DEC 2026", 15, MUTED, 700, "end")
    text(25, 75, "How often did a shifted search find three scores this high?", 32, INK, 700)
    text(
        25,
        112,
        "The original trio fell below the median. The wider grid cleared its median but fell short of its top 5%.",
        21,
        MUTED,
    )
    for x, block, low, high, title, subtitle in [
        (25, a, 0.32, 0.68, "A   /   Original C08 ranking", "3,710 candidates, four samples"),
        (615, b, 0.88, 1.12, "B   /   Full discovery grid", "11,350,976 variants, before the shortlist"),
    ]:
        value, values, count, p = block[3]
        text(x, 163, title, 22, INK, 700)
        text(x, 191, subtitle, 17, MUTED)
        text(x, 233, f"{count} of 1,000", 30, POS, 700)
        text(x + 211, 232, "met or exceeded the observed sum", 17, INK)
        bins = 48
        counts = histogram(values, low, high, bins)
        extreme = histogram([v for v in values if v >= value - TIE], low, high, bins)
        assert sum(extreme) == count
        center = median(values)
        left, width = x + 10, 520

        def position(v):
            return left + width * (v - low) / (high - low)

        for i, m in enumerate(counts):
            h = 156 * m / max(counts)
            if m:
                bar(left + i * width / bins, 471 - h, width / bins - 1.25, h, "#c7d8de")
                if extreme[i]:
                    bar(
                        left + i * width / bins,
                        471 - h,
                        width / bins - 1.25,
                        156 * extreme[i] / max(counts),
                        "#498786",
                    )
        bar(left, 471, width, 1, MUTED)
        for j in range(5):
            v = low + j * (high - low) / 4
            px = position(v)
            bar(px, 471, 1, 6, MUTED)
            text(px, 497, f"{v:.2f}", 15, MUTED, 400, "middle")
        bar(position(center) - 1, 302, 2, 169, US)
        bar(position(value) - 1.5, 273, 3, 198, NEG)
        text(position(value), 266, f"Observed  {value:.3f}", 16, NEG, 700, "middle")
        text(position(center), 296, f"Median  {center:.3f}", 16, US, 700, "end" if block is b else "middle")
        bar(x - 2, 526, 557, 36, "#eaf2f5")
        text(x + 9, 550, "Position", 16, INK, 700)
        for dx, label in zip((230, 337, 452, 538), ("Observed", "Median", "At least", "p"), strict=True):
            text(x + dx, 550, label, 16, INK, 700, "end")
        labels = (
            ["L1  ·  PMI", "L2  ·  Curve", "L3  ·  IP", "Sum of three"]
            if block is a
            else ["Rank 1", "Rank 2", "Rank 3", "Sum of three"]
        )
        for k, (obs, dist, ge, prob) in enumerate(block):
            y = 590 + 36 * k
            if k == 3:
                bar(x - 2, y - 25, 557, 36, "#e2eff0")
            text(x + 9, y, labels[k], 17, INK, 700 if k == 3 else 400)
            for dx, val in zip(
                (230, 337, 452, 538),
                (f"{obs:.4f}", f"{median(dist):.4f}", str(ge), f"{prob:.3f}"),
                strict=True,
            ):
                text(x + dx, y, val, 17, POS if k == 3 else INK, 700 if k == 3 else 400, "end")
    bar(599, 140, 1, 572, RULE)
    text(
        25,
        750,
        "“At least” counts shifted scores that match or exceed the observed result. Each p value is (count + 1) / 1,001.",
        17,
        INK,
        700,
    )
    text(
        25,
        784,
        "Bars count reruns by the sum of the three leading scores. Teal marks sums at or above the observed total. Each panel has its own scale.",
        16,
        MUTED,
    )
    text(
        25,
        814,
        "A kept one result per series and economy. In B, two leaders used identical PMI histories. The third reused 15 of their 18 dates.",
        16,
        MUTED,
    )
    text(
        25,
        844,
        "Both exercises shift release histories and repeat the search. Calendar dates, market outcomes and the original scoring rules stay fixed.",
        16,
        MUTED,
    )
    text(
        25,
        873,
        "The individual ranks in B are descriptive. The correction for each variant uses the single highest score in each shift.",
        16,
        MUTED,
    )
    return page.end()


def draw_mix():
    data = mix()
    equity = data["equity", -1], data["equity", 1]
    assert tuple(r["shifted_rankable"] for r in equity) == (626561061, 626561061)
    assert tuple(r["shifted_slots"] for r in equity) == (1353, 0)
    assert tuple(r["within_matched"] for r in equity) == (397393, 17)
    page = Page(
        "Why the search favours equity downside",
        "The two equity directions have equal eligibility. Downside occupies every one of the 1,353 top-three equity slots under shifted histories. The lower base rate leaves much more room for lift.",
        890,
    )
    text, bar = page.text, page.bar
    text(25, 32, "C09    /    PART B    /    DIRECTION OF THE SEARCH", 15, POS, 700)
    text(1175, 32, "1,000 SHIFTS    •    THROUGH 16 DEC 2026", 15, MUTED, 700, "end")
    text(25, 76, "The search itself favoured equity downside", 34, INK, 700)
    text(
        25,
        113,
        "Both equity directions had 626,561,061 eligible comparisons in the shifts. All 1,353 top-three equity slots pointed down.",
        19,
        MUTED,
    )
    text(
        25,
        149,
        "When an outcome starts with a low base rate, even a small sample has room for a large lift.",
        18,
        INK,
        700,
    )
    bar(17, 174, 1166, 65, "#eaf2f5")
    text(27, 217, "Outcome", 17, INK, 700)
    text(407, 198, "OBSERVED GRID", 14, US, 700, "middle")
    text(910, 198, "SHIFTED SEARCHES", 14, US, 700, "middle")
    for x, s in (
        (289, "Mean base"),
        (434, "Rankable"),
        (589, "Cut reachable"),
        (712, "First"),
        (1159, "Top three"),
    ):
        text(x, 226, s, 16, INK, 700, "end")
    totals = Counter()
    groups = [(f, s) for f in DIRECTIONS for s in (-1, 1)] + [("event", 0)]
    names = {"equity": "Equities", "currency": "FX", "yield": "Yields", "metal": "Metals"}
    for j, (family, sign) in enumerate(groups):
        r = data[family, sign]
        totals.update(r)
        name = "Dated events" if sign == 0 else names[family] + (" down" if sign < 0 else " up")
        y = 276 + 43 * j
        if j < 2:
            bar(17, y - 29, 1166, 42, "#fff2e8")
        elif (j // 2) % 2 == 0:
            bar(17, y - 29, 1166, 42, "#f2f6f7")
        weight = 700 if j < 2 else 400
        text(27, y, name, 18, INK, weight)
        text(289, y, f"{r['base_sum'] / r['rankable']:.1%}", 18, INK, weight, "end")
        for x, key in (
            (434, "rankable"),
            (589, "within_matched"),
            (712, "shifted_first"),
            (1159, "shifted_slots"),
        ):
            text(x, y, f"{r[key]:,}", 18, INK, weight, "end")
        bar(747, y - 15, 328, 15, RULE)
        if r["shifted_slots"]:
            bar(747, y - 15, 328 * r["shifted_slots"] / 1353, 15, NEG if j == 0 else POS)
    bar(612, 180, 1, 455, RULE)
    bar(17, 647, 1166, 42, "#e1eff1")
    text(27, 674, "All tests", 18, INK, 700)
    for x, key in (
        (434, "rankable"),
        (589, "within_matched"),
        (712, "shifted_first"),
        (1159, "shifted_slots"),
    ):
        text(x, 674, f"{totals[key]:,}", 18, INK, 700, "end")
    text(
        25,
        728,
        "With a 47% matched base, even 20 hits in 20 episodes would fall short of the search cutoff.",
        19,
        INK,
        700,
    )
    text(
        25,
        762,
        "Mean base gives every rankable variant equal weight. Cut reachable counts variants that could beat the 5% selection cutoff",
        16,
        MUTED,
    )
    text(
        25,
        786,
        "with the original matches and sample size held fixed. Rotating a history can change both. Each shifted search keeps three slots.",
        16,
        MUTED,
    )
    text(
        25,
        823,
        "FX uses each quoted index or currency direction. Dated events include peaks, troughs and stabilisations. Input states stay fixed.",
        16,
        MUTED,
    )
    text(
        25,
        858,
        "The nine downside and five upside equity questions on the map came from a separate ranking. Their split carries little directional evidence.",
        16,
        INK,
        700,
    )
    return page.end()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, draw in (("selection_ranks.svg", draw_ranks), ("selection_mix.svg", draw_mix)):
        path = HERE / name
        if args.check:
            assert path.read_text() == draw()
        else:
            path.write_text(draw())
