"""Three predeclared search probabilities only. Report provisional bounds for JGB."""
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("jgb", "jobs", "gold")
FIELDS = ("topic", "headline", "n", "base_rate", "caveat", "assets", "as_of", "why_rejected", "grade")


def bh(ps):
    assert len(ps) == 3 and all(math.isfinite(p) and 0 < p <= 1 for p in ps)
    ordered = sorted(range(3), key=ps.__getitem__)
    q = [None] * 3
    upper = 1.
    for rank in (3, 2, 1):
        idx = ordered[rank-1]
        upper = min(upper, 3 * ps[idx] / rank)
        q[idx] = upper
    return q


def grade(item, q):
    assert item["fresh"] in ("agree", "mixed", "reverse")
    assert isinstance(item["matched"], bool)
    if item["fresh"] == "reverse":
        return "D"
    if item["fresh"] == "mixed":
        return "C"
    failures = sum((not item["matched"], item["p_search"] >= .05, q > .10))
    return "ABC"[min(2, failures)]


def main():
    first = "--first" in sys.argv
    names = KEYS[:1] if first else KEYS
    items = [json.loads((ROOT / (k + ".json")).read_text()) for k in names]
    for i, item in enumerate(items, start=1):
        assert item["topic"] == i and item["draws"] >= 10_000
        assert 0 < item["p_raw"] <= 1 and 0 < item["p_search"] <= 1
    if first:
        j = items[0]
        for q in (j["p_search"], min(1., 3*j["p_search"])):
            print("q bound", q, "grade", grade(j, q))
        return
    qs = bh([item["p_search"] for item in items])
    rows = []
    digest = []
    for item, q in zip(items, qs):
        g = grade(item, q)
        rows.append({k: item[k] for k in ("topic", "draws", "p_raw", "p_search", "fresh", "matched")}
                    | dict(q_bh=q, fdr_pass=q <= .10, grade=g))
        digest.append({k: g if k == "grade" else item[k] for k in FIELDS})
    with (ROOT / "joint_chance.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (ROOT / "codex_research.json").write_text(json.dumps(digest, indent=2, ensure_ascii=False)+"\n")
    print(*rows, sep="\n")


if __name__ == "__main__":
    main()
