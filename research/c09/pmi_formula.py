"""Check the inherited headline around the ISM weighting change.

Only predictor inputs enter this diagnostic. Archive dates denote Git snapshots.
They do not date the first print. No rematching, returns or changes to the tests.
"""

from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
from itertools import product
from pathlib import Path

from curve_vintages import serial, sign
from ism_timing import current, snapshot
from protocol import HERE, WORK, digest
from survey_vintages import index, start
from turn_attribution import rows

# Headline followed by orders, production, employment, deliveries, inventories.
FED = ("napm", "napmnoi", "napmpi", "napmei", "napmsdi", "napmii")
BBE = ("PMI", "PMNO", "PMP", "PMEMP", "PMDEL", "PMNV")
PRIOR = (30, 25, 20, 15, 10)
EQUAL = (20,) * 5


def tenths(value):
    v = 10 * Decimal(str(value))
    assert int(v) == v and 0 <= v <= 1000
    return int(v)


def headline(path, excluded):
    idx = (path / "fedstl.idx").read_text(encoding="latin1").splitlines()[1:]
    data = (path / "fedstl.dat").read_text().splitlines()
    offset = 0
    span = None
    for desc, row in zip(idx[::2], idx[1::2], strict=True):
        n = int(row.split()[-1])
        if desc.split()[0] == "napm":
            assert span is None and "ISM" in desc and row.split()[:3] == ["M", "1948.01", "-"]
            span = range(1948 * 12, 1948 * 12 + n)
            assert row.split()[3] == start(span[-1]).strftime("%Y.%m")
            begin = offset
        offset += n
    if excluded:
        assert path.name == "2006-02-10" and offset - len(data) == 242
        return None
    assert offset == len(data) and span
    return {m: tenths(data[begin + i]) for i, m in enumerate(span)}


def bbe(path):
    import openpyxl

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        lines = book["factor data"].iter_rows(min_row=3, values_only=True)
        labels = next(lines)
        ids = [labels.index(name) for name in BBE]
        panel = {}
        for row in lines:
            y, m = map(int, row[0].split("m"))
            t = index(date(y, m, 1))
            assert t not in panel
            panel[t] = tuple(tenths(row[i]) for i in ids)
    finally:
        book.close()
    assert list(panel) == list(range(1959 * 12 + 1, 2001 * 12 + 8))
    return panel


def weighted(row, weights):
    """Units are one hundredth of a displayed tenth."""
    return sum(a * b for a, b in zip(row[1:], weights, strict=True))


def candidates(value):
    """Allow half a tenth in the components and half on the headline, including ties."""
    return range(-(-value // 100) - 1, value // 100 + 2)


def bounds(panel, months, weights):
    options = [candidates(weighted(panel[m], weights)) for m in months]
    # Draw the seven underlying readings once per path. Shared months in
    # overlapping moving averages must always use the same rounded reading.
    return "|".join(map(str, sorted({sign(x, 1) for x in product(*options)})))


def fits(row, weights):
    return int(row[0] in candidates(weighted(row, weights)))


def compare(root, work):
    history = {}
    for src in rows("pmi_documents.csv"):
        path = root / src["file"]
        assert digest(path) == src["sha256"]
        if path.suffix == ".idx":
            v = headline(path.parent, src["role"] == "exclude")
            if v:
                key = "fed_" + date.fromisoformat(path.parent.name).strftime("%Y%m")
                assert key not in history
                history[key] = v
    assert len(history) == 9
    b = bbe(root / "data_BBE2005.xlsx")
    g = snapshot(root, FED)
    late = {k: tuple(tenths(g[name][k]) for name in FED) for k in g["napm"]}
    original = current(work)["PMI_USA"]
    prior, after = history["fed_200709"], history["fed_200806"]
    early = range(1948 * 12, 2001 * 12)
    assert all(prior[i] == after[i] and tenths(original[i][1]) == late[i][0] for i in early)
    assert [sum(fits(late[i], w) for i in early) for w in (PRIOR, EQUAL)] == [629, 21]
    for row in rows("ism_timing.csv"):
        if row["signal"] != "L1" or not "2001" <= row["reference"] < "2008":
            continue
        t = index(date.fromisoformat(row["reference"]))
        span = range(t - 6, t + 1)
        assert all(tenths(original[j][1]) == late[j][0] for j in span)
        assert sign([late[j][0] for j in span], 1) == int(row["direction"])
        result = {k: row[k] for k in ("reference", "scheduled", "direction", "l1_hit", "l1_first")}
        result.update({key: sign([v[j] for j in span], 1) if t in v else "" for key, v in history.items()})
        result["same_0709_0806"] = int(prior[t] == after[t]) if t in prior else ""
        result["bbe"] = sign([b[j][0] for j in span], 1) if t in b else ""
        for name, panel in [("bbe", b), ("fed2014", late)]:
            for method, weights in [("prior", PRIOR), ("equal", EQUAL)]:
                result[f"{name}_{method}_fits"] = fits(panel[t], weights) if t in panel else ""
                result[f"{name}_{method}_signs"] = bounds(panel, span, weights) if t in panel else ""
        yield result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--historical", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    records = list(compare(args.historical, args.work))
    assert len(records) == 84
    out = HERE / "pmi_formula.csv"
    if args.check:
        assert out.read_bytes() == serial(records)
    else:
        out.write_bytes(serial(records))
    print(
        len(records),
        "monthly PMI checks, including",
        sum(r["l1_hit"] == "1" for r in records),
        "L1 assignments",
    )


if __name__ == "__main__":
    main()
