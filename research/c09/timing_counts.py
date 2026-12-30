"""Account for every matched US draw of the 20 prospective questions.

Partition the already published hypergeometric tail by calendar overlap.
The probability measure is unchanged. The only inputs are public US tables.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date
from math import comb, isclose, prod

from control_dates import HERE, encode, rows
from replay_primary import count_sets
from spacing import limits


def calendar_counts(panel, quota, gap, reverse=False):
    """Count by hits for the fixed spacing and, separately, completed windows.

    A tuple holds the decision, terminal date, stratum, hit and onset flag.
    The terminal date belongs to the same market and horizon throughout.
    Completed includes a terminal date equal to the next decision date.
    """
    assert len(panel) > 0 and all(start < end <= start + gap for start, end, *_ in panel)
    assert all(a[0] < b[0] and a[1] < b[1] for a, b in zip(panel, panel[1:]))
    seq = list(reversed(panel)) if reverse else panel
    dates = [(-start if reverse else start, g) for start, _, g, _, _ in seq]
    hits = [r[3] for r in seq]
    stops = [-start if reverse else end for start, end, *_ in seq]
    completed = [bisect_right(stops, -end if reverse else start) for start, end, *_ in seq]
    lo, hi, jumps = limits(dates, quota, gap)
    assert all(a <= b for a, b in zip(jumps, completed, strict=True))
    return (count_sets(dates, hits, quota, lo, hi, completed), count_sets(dates, hits, quota, lo, hi, jumps))


def reproduction(panel, quota):
    """Exact counts by number of hits and number of original hits used.

    A draw of k dates in each group is uniform without replacement. Choose
    j observed winning dates and h-j other hits. Choose the rest from all
    misses. Original losing dates remain eligible, as in the original law.
    """
    counts = Counter({(0, 0): 1})
    for group, k in enumerate(quota):
        part = [r for r in panel if r[2] == group]
        hits = sum(r[3] for r in part)
        originals = sum(r[3] * r[4] for r in part)
        assert sum(r[4] for r in part) == k
        law = {}
        for h in range(k + 1):
            for j in range(min(originals, h) + 1):
                multiplicity = (
                    comb(originals, j) * comb(hits - originals, h - j) * comb(len(part) - hits, k - h)
                )
                if multiplicity:
                    law[h, j] = multiplicity
        assert sum(law.values()) == comb(len(part), k)
        merged = Counter()
        for (a, b), x in counts.items():
            for (h, j), y in law.items():
                merged[a + h, b + j] += x * y
        counts = merged
    return counts


def tabulate(name, panel, quota, gap, reverse_check=True):
    counts = reproduction(panel, quota)
    settled, spaced = calendar_counts(panel, quota, gap)
    if reverse_check:
        assert (settled, spaced) == calendar_counts(panel, quota, gap, True)
    out = []
    for h, (s, t) in enumerate(zip(settled, spaced, strict=True)):
        all_sets = sum(counts[h, j] for j in range(h + 1))
        uses = sum(j * counts[h, j] for j in range(h + 1))
        assert 0 <= t <= s <= all_sets and 0 <= uses <= h * all_sets
        out.append(
            dict(
                id=name,
                hits=h,
                total=all_sets,
                pending=all_sets - s,
                completed_close=s - t,
                spaced=t,
                no_original_hit=counts[h, 0],
                original_hit_uses=uses,
            )
        )
    return out


def overview(name, question, hist):
    threshold = int(question["hits"])

    def sums(key, first):
        return sum(r[key] for r in hist[first:])

    total = sums("total", 0)
    tail = sums("total", threshold)
    assert 0 < tail <= total
    assert isclose(tail / total, float(question["placebo_p"]), rel_tol=1e-11, abs_tol=1e-15)
    info = dict(
        id=name,
        market=question["market"],
        sessions=question["horizon"],
        episodes=question["n_episodes"],
        observed_hits=threshold,
    )
    for prefix, first, n in (("all", 0, total), ("tail", threshold, tail)):
        info[prefix + "_sets"] = n
        for key in ("pending", "completed_close", "spaced", "no_original_hit"):
            info[prefix + "_" + key + "_pct"] = 100 * sums(key, first) / n
        info[prefix + "_original_hits_mean"] = sums("original_hit_uses", first) / n
    return info


def inputs():
    questions = {r["id"]: r for r in rows("shortlist.csv")}
    spacing = {r["id"]: r for r in rows("spacing.csv")}
    panels = defaultdict(list)
    for r in rows("control_dates.csv.gz"):
        if int(r["all_cases"]):
            panels[r["id"]].append(r)
    assert panels.keys() == questions.keys() and len(questions) == 20
    for name, question in questions.items():
        prior = spacing[name]
        keys = {}
        panel = []
        for r in panels[name]:
            start, end = (date.fromisoformat(r[k]) for k in ("date", "end"))
            key = keys.setdefault((r["phase"], start.month), len(keys))
            panel.append((start.toordinal(), end.toordinal(), key, int(r["hit"]), int(r["status"] == "fresh")))
        quota = [sum(r[4] for r in panel if r[2] == g) for g in range(len(keys))]
        sizes = Counter(r[2] for r in panel)
        assert len(keys) == int(prior["strata"]) and len(panel) == int(prior["dates"])
        assert prod(comb(sizes[g], k) for g, k in enumerate(quota)) == int(prior["total_sets"])
        for r, (_, _, g, _, _) in zip(panels[name], panel, strict=True):
            assert int(r["all_cases"]) == quota[g] and int(r["all_n"]) == sizes[g]
        gap = int(prior["spacing_days"])
        events = [r for r in panel if r[4]]
        assert all(a[0] + gap < b[0] for a, b in zip(events, events[1:]))
        assert len(events) == int(prior["episodes"]) == int(question["n_episodes"])
        assert sum(r[3] for r in events) == int(question["hits"])
        yield name, question, prior, panel, quota, gap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Write the two derived tables instead of comparing them"
    )
    options = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    counts, summary = [], []
    for name, q, prior, panel, quota, gap in inputs():
        hist = tabulate(name, panel, quota, gap)
        record = overview(name, q, hist)
        assert record["all_sets"] == int(prior["total_sets"])
        assert sum(r["spaced"] for r in hist) == int(prior["sets_spaced"])
        assert hist[int(q["hits"])]["spaced"] >= 1
        summary.append(record)
        counts.extend(hist)
        print(name, "verified both time orders and the original exact tail", flush=True)
    for name, table in [("timing_counts", counts), ("timing_summary", summary)]:
        path = HERE / (name + ".csv")
        body = encode(table)
        if options.write:
            path.write_bytes(body)
        else:
            assert path.read_bytes() == body


if __name__ == "__main__":
    main()
