"""Independent scalar check of the 1Y and 2Y published-data replay, using only Python's standard library.

python check.py VOL_DATA REPLAY_ROOT PREVIEW/maps.json differences.csv
The replay root contains ohlc/*.csv. Deltas are preview minus independent calculation.
Pass - instead of maps.json to count eligible points before running the preview.
"""
import argparse
import base64
import csv
from collections import Counter, defaultdict
from datetime import date, timedelta
import gzip
from itertools import pairwise
import json
from math import fsum, log, pi, sqrt
from pathlib import Path
from statistics import correlation

TENORS = {"1W": 5, "2W": 10, "1M": 21, "2M": 42, "3M": 63, "6M": 126, "1Y": 252, "2Y": 504}
STRUCTURES = {"1M1M": (21, 42), "2M1M": (42, 63), "3M3M": (63, 126), "6M6M": (126, 252)}
CASES = {
    "gamma": ("1W", "2W", "1M", "2M", "3M"),
    "vega": ("6M", "1Y", "2Y"),
    "fva": tuple(STRUCTURES),
    "correlation": ("3M", "6M", "1Y"),
    "spread": ("3M", "6M", "1Y"),
}


def observations(root):
    index = json.loads((root / "vol.json").read_bytes())
    book = {}
    for asset in index["universe"]:
        if asset["asset_class"] != "fx":
            continue
        sym = asset["symbol"]
        doc = json.loads((root / "assets" / (sym + ".json")).read_bytes())
        assert doc["build_id"] == index["build_id"] and sym == doc["symbol"]
        by_tenor = book[sym] = defaultdict(dict)

        def add(t, day, iv):
            if iv is not None:
                assert day.isoformat() <= index["as_of"] and iv > 0
                assert by_tenor[t].setdefault(day, iv) == iv

        chart = json.loads(gzip.decompress(base64.b64decode(doc["chart"]["data"])))
        for tenor, *_, value, stamp in chart:
            if value is not None:
                add(tenor, date(1970, 1, 1) + timedelta(days=stamp), value)
        for t, detail in doc["tenors"].items():
            for record, key in ((detail["current"], "iv"), (detail["current"], "entry_iv"),
                                (detail["provisional"], "entry_iv")):
                if record and record.get(key) is not None:
                    add(int(t), date.fromisoformat(record[key + "_date"]), record[key])
    return book


def bars(root):
    prices = {}
    for path in (root / "ohlc").glob("*.csv"):
        with path.open(newline="") as stream:
            prices[path.stem] = {date.fromisoformat(row["date"]):
                                 tuple(float(row[k]) if row[k] else None for k in ("close", "high", "low"))
                                 for row in csv.DictReader(stream)}
    return prices


def common_window(prices, legs, day, n):
    dates = sorted(d for d in set.intersection(*(set(prices.get(k, {})) for k in legs)) if d <= day)
    dates = dates[-n-1:]
    if len(dates) != n+1 or dates[-1] != day or any((b-a).days > 20 for a, b in pairwise(dates)):
        return None
    return [[prices[k][d] for d in dates] for k in legs]


def returns(rows):
    return [log(b[0]/a[0]) for a, b in pairwise(rows)]


def travel_ratio(rows, iv):
    anchor = rows[0][0]
    if any(h is None or l is None or not l <= c <= h for c, h, l in rows[1:]):
        return None
    high = max([anchor] + [r[1] for r in rows[1:]])
    low = min([anchor] + [r[2] for r in rows[1:]])
    if high > low:
        straddle = iv * sqrt(2*(len(rows)-1)/(252*pi))
        return straddle * anchor / (100*(high-low))


def axes(name, term, pair, legs, marks, prices, day):
    v = marks[0]
    if name == "vega":
        return v, v/marks[1], None
    if name == "fva":
        start, end = STRUCTURES[term]
        variance = (marks[1]**2 * end - start * v**2) / (end - start)
        if variance >= 0:
            return sqrt(variance), sqrt(variance)/marks[2], None
        return None
    n = TENORS[term]
    window = common_window(prices, legs or [pair], day, n)
    if window is None:
        return None
    if name == "correlation":
        a, b = marks[1:]
        rho = (a*a + b*b - v*v) / (2*a*b)
        if abs(rho) > 1:
            return None
        changes = [[(-r if sym.startswith("USD") else r) for r in returns(rows)]
                   for rows, sym in zip(window, legs)]
        if all(len(set(leg)) > 1 for leg in changes):
            return rho, rho - correlation(*changes), None
        return None
    rows = window[0]
    if name == "spread":
        return v, v - 100*sqrt(252/n*fsum(r*r for r in returns(rows))), None
    ratio = travel_ratio(rows, v)
    if ratio is not None:
        return v, ratio, travel_ratio(rows[1:] + [(rows[-1][0],)*3], v)


def rank(values, today, value, axis, years):
    try:
        lo = today.replace(year=today.year-years)
    except ValueError:
        lo = today.replace(year=today.year-years, day=28)
    hist = {d: v[axis] for d, v in values.items() if lo <= d < today and v is not None}
    if hist and value is not None:
        n = len(hist)
        p = 50 * sum((v < value) + (v <= value) for v in hist.values()) / n
        return dict(value=value, p=p, n=n, first=str(min(hist)))


def recalculate(book, prices, years):
    points = {}
    for name, choices in CASES.items():
        for term in choices:
            for pair in book:
                legs = []
                if name == "correlation":
                    if "USD" in pair:
                        continue
                    legs = [c+"USD" if c+"USD" in book else "USD"+c for c in (pair[:3], pair[3:])]
                if name == "fva":
                    start, end = STRUCTURES[term]
                    tapes = [book[pair][t] for t in (start, end, end-start)]
                else:
                    tapes = [book.get(sym, {}).get(TENORS[term], {}) for sym in [pair] + legs]
                    if name == "vega":
                        tapes.append(book[pair][63])
                dates = set.intersection(*(set(tape) for tape in tapes))
                if len(dates) < 2:
                    continue
                if name in ('gamma', 'spread', 'correlation'):
                    # Only missing spot windows can take the joint date back.
                    dates = {d for d in dates if common_window(prices, legs or [pair], d, TENORS[term])}
                    if len(dates) < 2:
                        continue
                today = max(dates)
                values = {d: axes(name, term, pair, legs, [tape[d] for tape in tapes], prices, d) for d in dates}
                if values[today] is None:
                    continue
                xv, yv, flat = values[today]
                x, y = rank(values, today, xv, 0, years), rank(values, today, yv, 1, years)
                if not x or not y:
                    continue
                watch = ("Buy watch" if max(x["p"], y["p"]) < 50 else
                         "Sell watch" if min(x["p"], y["p"]) > 50 else "Mixed")
                row = dict(date=str(today), x=x, y=y, watch=watch, score=100-x["p"]-y["p"])
                if flat is not None:
                    next_day = today + timedelta(days=1)
                    while next_day.weekday() > 4 or (next_day.month, next_day.day) in [(1, 1), (12, 25)]:
                        next_day += timedelta(days=1)
                    row["flat"] = rank(values, next_day, flat, 1, years)
                points[name, term, pair, f"{years}Y"] = row
    return points


def compare(points, candidate, output):
    actual = {}
    for name, terms in candidate["maps"].items():
        for term, looks in terms.items():
            for look, row in ((look, r) for look, group in looks.items() for r in group["rows"]):
                key = name, term, row["pair"], look
                if key in actual:
                    raise ValueError(f"Duplicate dot {key}")
                actual[key] = dict(row, flat=(row.get("extra") or {}).get("flat"))
    fields = ["map", "tenor", "pair", "lookback", "as_of", "n", "first", "watch", "d_score", "d_x", "d_x_p",
              "d_y", "d_y_p", "flat_n", "flat_first", "d_flat", "d_flat_p", "mismatches"]
    failures = 0
    for name, terms in CASES.items():
        if set(candidate["maps"].get(name, {})) != set(terms):
            print("Missing or unexpected tenor set", name)
            failures += 1
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for key in sorted(points.keys() | actual.keys()):
            result = dict(zip(fields, key))
            issues = []
            if key not in points:
                issues.append("unexpected dot")
            elif key not in actual:
                issues.append("missing dot")
            else:
                got, want = actual[key], points[key]
                result.update(as_of=want["date"], n=want["x"]["n"], first=want["x"]["first"], watch=want["watch"])
                for col in ("watch", "date"):
                    if got[col] != want[col]:
                        issues.append(col)
                result["d_score"] = got["score"]-want["score"]
                for axis in ("x", "y", "flat"):
                    if not want.get(axis) or not got.get(axis):
                        if want.get(axis) != got.get(axis):
                            issues.append(axis + " missing")
                        continue
                    if axis == "flat":
                        result.update(flat_n=want[axis]["n"], flat_first=want[axis]["first"])
                    for col in ("n", "first"):
                        if got[axis][col] != want[axis][col]:
                            issues.append(axis + "_" + col)
                    result["d_"+axis] = got[axis]["value"]-want[axis]["value"]
                    result["d_"+axis+"_p"] = got[axis]["p"]-want[axis]["p"]
                for col, v in result.items():
                    if col.startswith("d_"):
                        if abs(v) > 1.1e-8:
                            issues.append(col)
                        result[col] = format(v, ".4g")
            if issues:
                failures += 1
            result["mismatches"] = " ".join(issues)
            writer.writerow(result)
    print(len(actual), "preview dots.", failures, "differences beyond serialization precision.")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vol_data", type=Path)
    parser.add_argument("replay_root", type=Path)
    parser.add_argument("maps_json")
    parser.add_argument("csv_out", type=Path)
    args = parser.parse_args()
    book, prices = observations(args.vol_data), bars(args.replay_root)
    points = recalculate(book, prices, 1) | recalculate(book, prices, 2)
    print(len(points), "independent dots", dict(Counter(k[0] for k in points)))
    if args.maps_json != "-":
        raise SystemExit(bool(compare(points, json.loads(Path(args.maps_json).read_bytes()), args.csv_out)))
