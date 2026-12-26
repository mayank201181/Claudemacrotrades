"""Recompute all stamps and regime tags independently from dated input files."""

import csv
from bisect import bisect_right
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from math import isclose
from os import environ
from pathlib import Path
from statistics import fmean

P = Path(environ["C23_WORK"])
R = Path(__file__).resolve().parents[2]


def rows(p):
    with p.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def fred(name, other=None):
    vals = {}
    source = next(
        r for r in rows(R / "regime_sources.csv") if r["series"] == name and r["usage"] == "FRED archive"
    )
    path = P / f"regime_inputs/u_{name}.csv"
    if not path.exists():
        path = P / "source/raw/raw.githubusercontent.com" / sha256(source["url"].encode()).hexdigest()
    assert sha256(path.read_bytes()).hexdigest() == source["sha256"]
    for row in rows(path):
        if row[name] in ("", "."):
            continue
        v = float(row[name])
        vals[row["observation_date"]] = (round(v * 100, 8) if name == "T10Y2Y" else v, name)
    if other:
        last = max(vals)
        for row in rows(P / f"bars/{other}.csv"):
            if row["date"] > last:
                vals[row["date"]] = (
                    float(row["close"]),
                    "Yahoo ^VIX" if other == "VIX" else "Treasury 10Y less 2Y",
                )
    return vals


def side(vals):
    ds = list(vals)
    assert sorted(ds) == ds
    xs = [v[0] for v in vals.values()]
    out = {}
    sides = []
    for i, d in enumerate(ds):
        num = xs[i]
        av = fmean(xs[i - 49 : i + 1]) if i >= 49 else None
        s = 0 if av is None or isclose(av, num, abs_tol=1e-10, rel_tol=0) else (1 if num > av else -1)
        sides.append(s)
        settled = "above" if sides[-5:] == [1] * 5 else "below" if sides[-5:] == [-1] * 5 else "just crossed"
        label = vals[d][1]
        if label == "VIXCLS" and d < "2003-09-22":
            label += " (backcast)"
        if label == "VXOCLS":
            label += " (VXO backcast)"
        out[d] = (settled, d, label) if i >= 53 else ("", "", "")
    return out


def curves(vals):
    dates = list(vals)
    result = [{}, {}]
    for i, (d, (bp, s)) in enumerate(vals.items()):
        level = "inverted" if bp < 0 else "flat" if bp <= 50 else "steep"
        result[0][d] = (level, d, s)
        if i < 63:
            result[1][d] = ("",) * 4
        else:
            base = dates[i - 63]
            diff = bp - vals[base][0]
            result[1][d] = ("flatter" if diff < 0 else "steeper" if diff > 0 else "flat", d, s, base)
    return result


vx = side(fred("VIXCLS", "VIX"))
vo = side(fred("VXOCLS"))
ba = side(
    {
        r["date"]: (float(r["dollar_basket"]), "our dollar basket")
        for r in rows(R.parent / "c23_inputs/dollar_basket.csv")
    }
)
dy = side({r["date"]: (float(r["close"]), "Yahoo DX-Y.NYB") for r in rows(P / "bars/DXY.csv")})
lv, sl = curves(fred("T10Y2Y", "US2Y10Y"))
tags = {
    "vix": {d: v for d, v in vo.items() if d < "1990-01-01"} | vx,
    "dollar": ba,
    "dxy": dy,
    "curve_level": lv,
    "curve_slope": sl,
}
dts = {k: sorted(v) for k, v in tags.items()}


@lru_cache(None)
def reference(d, vix_now, curve_now):
    result = []
    for k in tags:
        now = vix_now if k == "vix" else curve_now if k.startswith("curve_") else False
        cut = date.fromisoformat(d)
        i = bisect_right(dts[k], (cut - timedelta(days=0 if now else 1)).isoformat()) - 1
        old = dts[k][i]
        result.extend(
            tags[k][old]
            if i >= 0 and (cut - date.fromisoformat(old)).days <= 4
            else ("",) * (4 if k == "curve_slope" else 3)
        )
    return tuple(result)


total = Counter()
missing = Counter()
cols = [j for k in tags for j in [k, k + "_date", k + "_source"]] + ["curve_base_date"]
for m in rows(R / "data_sources.csv"):
    if m["status"] == "excluded":
        continue
    market = m["market"]
    count = 0
    for b, r in zip(rows(P / f"bars/{market}.csv"), rows(P / f"regimes/{market}.csv"), strict=True):
        d = r["date"]
        assert d == b["date"]
        got = tuple(map(r.__getitem__, cols))
        expected = reference(d, market == "VIX" or b["clock"] == "FX", market == "US2Y10Y")
        assert got == expected, (market, d, got, expected)
        for k in tags:
            missing[k] += int(not r[k])
        count += 1
    assert int(m["n"]) == count
    total[market] = count
print(
    "markets",
    len(total),
    "sessions",
    sum(total.values()),
    "missing",
    dict(missing),
    "date/clock cutoffs",
    reference.cache_info(),
    flush=True,
)
actual = {}
for row in rows(R / "dollar_differences.csv"):
    d = row["date"]
    actual[d] = (row["our dollar basket"], row["DXY"], row["both_settled"] == "True")
expected = {}
for d in set(ba) & set(dy):
    a, b = ba[d][0], dy[d][0]
    if a and b and a != b:
        expected[d] = (a, b, "just crossed" not in (a, b))
assert actual == expected
print("validated common-date dollar differences", len(expected))
