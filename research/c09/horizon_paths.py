"""Join the 60 existing US cells that differ only by horizon within each mapped condition.

Use the signed discovery ledger. No new filter, return, hypothesis, p-value or
comparison set is created. The all-three counts are descriptions of endpoint overlap.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from math import isclose
import struct

from run_history import encode, terminal_dates
from turn_attribution import HERE, rows, table

H = (21, 63, 126)


def calendar(days):
    return sha256(b"".join(struct.pack("<H", (d-date(1900, 1, 1)).days) for d in sorted(days))).hexdigest()


def cells(questions):
    fixed = defaultdict(dict)
    for r in rows("neighbour_cells.csv"):
        if r["id"] not in questions:
            continue
        q = questions[r["id"]]
        if r["signal"] != q["signal"] or r["confirm"] != q["confirm"]:
            continue
        if r["window"] != q["from_days"]+"-"+q["to_days"]:
            continue
        h = int(r["horizon"])
        assert r["target"] == q["market"] and h not in fixed[q["id"]]
        assert (r["anchor"] == "True") == (r["cell"] == q["cell"]) == (h == int(q["horizon"]))
        fixed[q["id"]][h] = r
    assert fixed.keys() == questions.keys() and all(set(v) == set(H) for v in fixed.values())
    return fixed


def endpoint(printed, direction):
    end, sign = printed
    assert direction in (-1, 1)
    if end is None:
        assert sign == -9
        return None, None, None
    assert sign in (-1, 0, 1)
    return end, sign, int(sign == direction)


def dates(q, paths, history, reported):
    market, h, side = q["market"], int(q["horizon"]), int(q["target_sign"])
    for day, r in sorted(history.items()):
        if not r["phase"]:
            assert r["measured"] == "False"
            continue
        record = dict(id=q["id"], market=market, target_sign=side, selected=h,
                      decision=day, turn_1=r["turn_1"], turn_2=r["turn_2"])
        observed = []
        for tenor in H:
            end, sign, hit = endpoint(paths[market, str(tenor)][day], side)
            if end:
                assert day < end
                observed.append(end)
            record[f"end_{tenor}"] = end
            record[f"sign_{tenor}"] = sign
            record[f"hit_{tenor}"] = hit
        assert observed == sorted(set(observed))
        if not observed:
            assert r["measured"] == "False"
            continue
        selected = record[f"hit_{h}"]
        assert (selected is not None) == (r["measured"] == "True") == (day in reported)
        if selected is not None:
            ref = reported[day]
            assert r["end"] == str(record[f"end_{h}"]) == ref["end"]
            assert int(r["hit"]) == selected == (ref["hit"] == "True")
            assert (r["turn_1"], r["turn_2"]) == (ref["turn_1"], ref["turn_2"])
        yield record


def summarize(q, items, family, audit):
    h = int(q["horizon"])
    full = [r for r in items if all(r[f"end_{i}"] for i in H)]
    selected = sum(r[f"hit_{h}"] for r in full)
    wins = Counter(sum(r[f"hit_{i}"] for i in H) for r in full if r[f"hit_{h}"])
    assert wins[3]+wins[2]+wins[1] == selected
    data = dict(id=q["id"], market=q["market"], target_sign=q["target_sign"], selected=h,
                any_n=len(items), complete_n=len(full), selected_hits_complete=selected,
                hit_all=wins[3], hit_selected_and_one=wins[2], hit_selected_only=wins[1],
                miss_all=sum(not any(r[f"hit_{i}"] for i in H) for r in full))
    for i in H:
        a = family[i]
        observed = [r for r in items if r[f"end_{i}"]]
        hits = sum(r[f"hit_{i}"] for r in observed)
        assert calendar(r["decision"] for r in observed) == a["calendar_sha256"]
        assert len(observed) == int(a["n"]) == int(audit[f"n_{i}"])
        assert hits == int(a["hits"])
        matched, lift = float(a["matched"]), float(a["lift_pp"])
        assert isclose(matched, float(audit[f"matched_{i}"]), abs_tol=1e-10)
        assert isclose(100*(hits/len(observed)-matched), lift, abs_tol=1e-9)
        assert isclose(lift, float(audit[f"lift_{i}_pp"]), abs_tol=1e-9)
        for k in ("cell", "n", "hits", "matched", "lift_pp"):
            data[f"{k}_{i}"] = a[k]
    for i, j in ((21, 63), (63, 126), (21, 126)):
        for name, a, b in (("hit_to_miss", 1, 0), ("miss_to_hit", 0, 1)):
            data[f"{name}_{i}_{j}"] = sum(r[f"hit_{i}"] == a and r[f"hit_{j}"] == b for r in full)
    return data


def build():
    questions, red = table("shortlist.csv"), table("redteam_b.csv")
    fixed = cells(questions)
    observations, episodes = defaultdict(dict), defaultdict(dict)
    paths = terminal_dates({(k, i): dict(q, horizon=str(i)) for k, q in questions.items() for i in H})
    for item, filename, label, value in (
        (observations, "flag_history.csv.gz", "status", "fresh"),
        (episodes, "odds_episodes.csv", "sample", "discovery"),
    ):
        for r in rows(filename):
            if r[label] == value:
                dst = item[r["id"]]
                d = date.fromisoformat(r["decision"])
                assert d not in dst
                dst[d] = r
    cases, summary = [], []
    for key, q in questions.items():
        items = list(dates(q, paths, observations[key], episodes[key]))
        summary.append(summarize(q, items, fixed[key], red[key]))
        cases.extend(items)
    assert len(cases) == 488 and len(summary) == 20
    return cases, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    cases, summary = build()
    for name, data in (("horizon_paths", cases), ("horizon_counts", summary)):
        path = HERE/(name+".csv")
        if args.check:
            assert path.read_bytes() == encode(data)
        else:
            path.write_bytes(encode(data))
    for key in ("complete_n", "selected_hits_complete", "hit_all", "hit_selected_and_one",
                "hit_selected_only", "miss_all"):
        print(key, sum(r[key] for r in summary))


if __name__ == "__main__":
    main()
