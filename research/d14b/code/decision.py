"""Fixed three-item decision rule and Benjamini–Hochberg adjustment. Standard library."""
import csv
import math
from pathlib import Path


def bh(p):
    """Return adjusted p-values in input order with the step-up monotonicity correction."""
    assert len(p) == 3 and all(math.isfinite(v) and 0 <= v <= 1 for v in p)
    order = sorted(range(len(p)), key=p.__getitem__)
    q = [1.] * len(p)
    cap = 1.
    for k in range(len(p), 0, -1):
        j = order[k-1]
        cap = min(cap, len(p)*p[j]/k)
        q[j] = cap
    return q


def grade(direction, matched, search, q, supported=True):
    if direction is None or not math.isfinite(direction) or abs(direction) < 1e-12:
        return 'C'
    if direction < 0:
        return 'D'
    if not supported:
        return 'C'
    success = search < .05 and q <= .10
    return ('C','B','A')[int(matched) + int(success)]


def read(name):
    with Path("tables", name+".csv").open() as f:
        return list(csv.DictReader(f))


def joint():
    tests = []
    for i, filename, raw, search in [(1, "1_chance", "p_raw", "p_search"),
                                     (2, "2_chance", "raw", "maxT"),
                                     (3, "3_chance", "p_raw", "p_search")]:
        rows = read(filename)
        if i == 2:
            rows = [r for r in rows if r['test'] == 'closing|FX|10|50|5']
        assert len(rows) == (1 if i == 3 else 2)
        for row in rows:
            assert int(row.get('draws') or row.get('shuffles')) >= 10000
            assert 0 < float(row[raw]) <= float(row[search]) <= 1
        tests.append(dict(item=i, max_raw=max(float(r[raw]) for r in rows),
                          search=max(float(r[search]) for r in rows)))
    for row,q in zip(tests, bh([r['search'] for r in tests])):
        row.update(q=q, fdr_10=q<=.10, chance_pass=row['search']<.05 and q<=.10)
    return tests


if __name__ == "__main__":
    tests = joint()
    with Path("tables/joint.csv").open("w") as f:
        out = csv.DictWriter(f, fieldnames=tests[0], lineterminator="\n")
        out.writeheader()
        out.writerows(tests)
    for row in tests:
        print(row)
