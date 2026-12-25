"""Audit US discovery marks on the original 486 paths. No signal or date is reselected.

A comparison requires every close from the same public archive on the session
dates used in the study. Never splice archives, move an endpoint or use an
additional later close. Ignore the unused extra dates in an alternate archive.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import gzip
from hashlib import file_digest
import io
import json
import math
from pathlib import Path
import re
from statistics import median, quantiles
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
DATES = {"SPX": "2026-12-16", "NDX": "2026-12-16", "RUT": "2026-12-16", "DXY": "2026-12-15"}
FRED = {"SP500": "SPX", "NASDAQ100": "NDX"}


def read(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def checked(path, expected):
    with path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == expected, path.name
    return path


def add(series, s, day, value):
    if "1970-01-01" <= day <= DATES[s] and value not in ("", "."):
        t = date.fromisoformat(day)
        x = float(value.replace(",", ""))
        assert math.isfinite(x) and x > 0 and t not in series
        series[t] = x


def originals(work):
    hashes = json.loads((HERE / "grid.json").read_bytes())["input_hashes"]
    result = defaultdict(dict)
    for file, symbols in [("cash.csv", ("NDX", "SPX", "RUT")), ("fx.csv", ("DXY",))]:
        for r in read(checked(work / "inputs" / file, hashes[file])):
            for sym in symbols:
                add(result[sym], sym, r["date"], r[sym])
    for s, series in result.items():
        assert str(max(series)) == DATES[s]
    return result


def comparisons(work):
    fred = defaultdict(dict)
    for r in read(HERE / "market_inputs.csv"):
        code = r["series"]
        if code in FRED:
            p = checked(work / "state-audit" / r["file"], r["sha256"])
            for row in read(p):
                add(fred[code], FRED[code], row["observation_date"], row[code])
    for code, symbol in FRED.items():
        yield symbol, code, fred[code]
    for r in read(HERE / "path_files.csv"):
        assert re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/.+\.csv", r["url"])
        assert re.fullmatch(r"(?:DXY|SPX|RUT|NDX)-[a-f0-9]{12}\.csv", r["file"])
        p = checked(work / "market-mirrors" / "bytes" / r["file"], r["sha256"])
        symbol = p.name[:3]
        records = {}
        with p.open(encoding="utf-8-sig", newline="") as f:
            input_rows = csv.reader(f)
            headers = next(input_rows)
            assert headers[0].lower() == "date"
            col = headers.index(r["close_column"])
            for fields in input_rows:
                if not fields or not fields[0]:
                    continue
                t = datetime.strptime(fields[0], r["date_format"]).date()
                add(records, symbol, str(t), fields[col])
        yield symbol, p.stem, records


class Marks(NamedTuple):
    change: float
    best: float
    worst: float
    first: date | None
    sessions: int | None
    favourable_count: int
    best_date: date | None
    last: date | None
    last_session: int | None
    reversal: date | None


def marks(days, series, sign):
    if any(t not in series for t in days):
        return None
    start = series[days[0]]
    moves = [sign * 100 * (series[t] / start - 1) for t in days]
    positive = [i for i, v in enumerate(moves) if v > 0]
    if not positive:
        return Marks(sign * moves[-1], 0, min(moves), None, None, 0, None, None, None, None)
    first, last = positive[0], positive[-1]
    # Keep the first observation of a tied extreme. A final reversal is the next
    # session after the last favourable close, even when it closes exactly flat.
    best = max(moves)
    return Marks(
        sign * moves[-1],
        best,
        min(moves),
        days[first],
        first,
        len(positive),
        days[moves.index(best)],
        days[last],
        last,
        days[last + 1] if last + 1 < len(days) else None,
    )


def check_row(r, main, days):
    assert len(days) == int(r["horizon"]) + 1
    assert str(days[0]) == r["entry"] and str(days[-1]) == r["end"]
    for field, v in zip(("change", "favourable_extreme", "adverse_extreme"), main[:3], strict=True):
        assert math.isclose(float(r[field]), v, abs_tol=1e-10, rel_tol=1e-12)
    assert r["first_favourable"] == str(main.first or "")
    if main.first:
        assert int(float(r["sessions_to_first"])) == main.sessions
        assert int(float(r["days_to_first"])) == (main.first - date.fromisoformat(r["decision"])).days
        assert (
            int(float(r["release_to_first"]))
            == (main.first - date.fromisoformat(max(r["turn_1"], r["turn_2"]))).days
        )
    else:
        assert r["sessions_to_first"] == r["days_to_first"] == r["release_to_first"] == ""
    assert (main.change * int(r["sign"]) > 0) == (r["hit"] == "True")


def direction(x):
    return int(x > 0) - int(x < 0)


def audit(work):
    original = originals(work)
    sessions = {s: sorted(tape) for s, tape in original.items()}
    extra = defaultdict(dict)
    for s, name, raw in comparisons(work):
        extra[s][name] = raw
    out = []
    for r in read(HERE / "odds_episodes.csv"):
        if r["sample"] != "discovery":
            continue
        s = r["market"]
        assert r["economy"] == "USA" and r["unit"] == "pct"
        day = date.fromisoformat(r["decision"])
        sign = int(r["sign"])
        begin = bisect_right(sessions[s], day)
        base = original[s]
        days = sessions[s][begin : begin + 1 + int(r["horizon"])]
        main = marks(days, base, sign)
        check_row(r, main, days)
        seen = 0
        for source, alt in extra[s].items():
            other = marks(days, alt, sign)
            if other is None:
                continue
            seen += 1
            out.append(
                dict(
                    id=r["id"],
                    decision=r["decision"],
                    market=s,
                    source=source,
                    entry=r["entry"],
                    end=r["end"],
                    marks=len(days),
                    sign=direction(main.change),
                    other_sign=direction(other.change),
                    first=main.first,
                    other_first=other.first,
                    session=main.sessions,
                    other_session=other.sessions,
                    change_gap_pp=round(abs(main.change - other.change), 10),
                    best_gap_pp=round(abs(main.best - other.best), 10),
                    worst_gap_pp=round(abs(main.worst - other.worst), 10),
                    entry_gap_bp=round(10000 * (alt[days[0]] / base[days[0]] - 1), 8),
                    favourable_count=main.favourable_count,
                    best_date=main.best_date,
                    last=main.last,
                    last_session=main.last_session,
                    reversal=main.reversal,
                    other_favourable_count=other.favourable_count,
                    other_best_date=other.best_date,
                    other_last=other.last,
                    other_last_session=other.last_session,
                    other_reversal=other.reversal,
                )
            )
        assert seen, (r["id"], day)
    return out


def quartiles(x):
    low, _, high = quantiles(x, n=4, method="inclusive")
    return low, median(x), high


def timing(rows):
    """Read back hit-only lead times and show the same dates under the FRED observation."""
    published = {r["id"]: r for r in read(HERE / "odds_map.csv")}
    by_date = {
        (r["id"], r["decision"]): r
        for r in read(HERE / "odds_episodes.csv")
        if r["sample"] == "discovery" and r["hit"] == "True"
    }
    for name in sorted({r["id"] for r in rows if r["source"] == "NASDAQ100"}):
        hits = [
            (r, by_date[name, r["decision"]])
            for r in rows
            if r["id"] == name and r["source"] == "NASDAQ100" and (name, r["decision"]) in by_date
        ]
        assert len(hits) == int(published[name]["hits"])
        for col in ("decision", "turn"):
            base = [
                date.fromisoformat(r["decision"] if col == "decision" else max(r["turn_1"], r["turn_2"]))
                for _, r in hits
            ]
            original, other = [
                quartiles([(item[key] - day).days for (item, _), day in zip(hits, base, strict=True)])
                for key in ("first", "other_first")
            ]
            assert original == tuple(
                float(published[name][f"{col}_to_first_days_{k}"]) for k in ("p25", "median", "p75")
            )
            if original != other:
                print(name, col, "days to first favourable close", original, "FRED", other)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    items = audit(args.work)
    timing(items)
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=items[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    path = HERE / "path_checks.csv.gz"
    if args.write:
        path.write_bytes(gzip.compress(f.getvalue().encode(), mtime=0))
    else:
        assert gzip.decompress(path.read_bytes()) == f.getvalue().encode()
    print("Comparisons", dict(Counter(r["source"] for r in items)))
    print("Terminal sign differences", sum(r["sign"] != r["other_sign"] for r in items))
    print("First-date differences", sum(r["first"] != r["other_first"] for r in items))


if __name__ == "__main__":
    main()
