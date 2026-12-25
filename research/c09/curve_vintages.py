"""Audit the scheduled US spread clocks against ALFRED as-of snapshots.

Only predictor history and release assignments are inspected. Each issue is
queried for the seven reference months needed for that turn. The computed
spread using rounded components is a cross-check, never a replacement.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from decimal import Decimal
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from h15_issues import editions
from protocol import HERE, digest
from turn_attribution import rows

# signal -> name, FRED spread, positive component, negative component, C08 orientation
CODES = {
    "1854": ("baa", "BAA10YM", "BAA", "GS10", -1),
    "1932": ("curve2", "T10Y2YM", "GS10", "GS2", 1),
    "1968": ("curve3m", "T10Y3MM", "GS10", "GS3M", 1),
}
HOST = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
FIRST = date(1996, 12, 7)
DIRECT = date(2014, 6, 7)


def window(d):
    assert 7 <= d.day <= 14
    k = 12*d.year+d.month-1
    return [date(i//12, i%12+1, 1) for i in range(k-7, k)]


def inputs(root):
    """Verify issue date, symbol, reference range and every normalized public CSV."""
    checks = []
    records = {}
    for file in sorted(root.glob("*.json")):
        for url, text in json.loads(file.read_text()).items():
            header, *lines = text.splitlines()
            code, stamp = header.removeprefix("observation_date,").split("_")
            issue = date.fromisoformat(stamp)
            dates = window(issue)
            expect = f"{HOST}?id={code}&vintage_date={issue}&cosd={dates[0]}"
            assert url == expect and header == "observation_date,"+code+"_"+issue.strftime("%Y%m%d")
            assert (code, issue) not in records
            values = parse(lines)
            assert set(values) <= set(dates)
            body = ("\n".join([header, *lines])+"\n").encode()
            records[code, issue] = values
            checks.append(dict(series=code, asof=issue, months=len(values), url=url,
                               sha256=sha256(body).hexdigest()))
    return records, sorted(checks, key=lambda r: (r["asof"], r["series"]))


def follow_up(root, records):
    """Track late tables only for missing values through the fourteenth."""
    late, checks = inputs(root)
    response, requested = {}, set()
    for key, data in records.items():
        code, issue = key
        assert issue.day == 7
        if len(data) == 7:
            response[key] = issue
            continue
        for delay in range(1, 8):
            d = issue+timedelta(days=delay)
            requested.add((code, d))
            if len(late[code, d]) == 7:
                response[key] = d
                break
    assert requested == late.keys()
    return response, checks


def parse(lines):
    values = {}
    for d, x in csv.reader(lines):
        t = date.fromisoformat(d)
        assert t.day == 1 and t not in values
        if x not in ("", "."):
            value = Decimal(x)
            assert value.is_finite()
            values[t] = value
    return values


def frozen(fred):
    """These FRED monthly spreads reconstructed all the relevant signed clocks."""
    checks = {r["file"]: r["sha256"] for r in rows("release_inputs.csv.gz")}
    data = {}
    for _, code, *_ in CODES.values():
        src = fred/(code+".csv")
        assert digest(src) == checks["fred/"+src.name]
        header, *lines = src.read_text().splitlines()
        assert header == "observation_date,"+code
        data[code] = parse(lines)
    return data


def sign(x, orientation):
    assert len(x) == 7
    averages = [sum(x[i:i+3])*orientation for i in range(5)]
    middle = averages.pop(2)
    return int(middle < min(averages))-int(middle > max(averages))


def agreement(data, baseline, dates, orientation):
    count = len(data)
    assert set(data) <= set(dates)
    if count < 7:
        return count, "", ""
    signed = sign([data[t] for t in dates], orientation)
    expected = sign([baseline[t] for t in dates], orientation)
    return count, sum(data[t] == baseline[t] for t in dates), int(signed == expected)


def supplement(pub, code, records, board):
    """Use the dated Board column only if ALFRED lacks the latest month."""
    original = records.get((code, pub), {})
    if pub not in board:
        return original
    stamp, ref, values = board[pub]
    if stamp > pub or values[code] is None:
        return original
    if ref in original:
        assert original[ref] == values[code]
    return {**original, ref: values[code]}


def assess(records, final, board, response):
    pins = json.loads((HERE/"grid_receipt.json").read_text())["sha256"]
    assert digest(HERE/"discovery_clocks.csv.gz") == pins["discovery_clocks.csv.gz"]
    a2 = {r["release"] for r in rows("episodes.csv") if r["lead"] == "L2" and r["release"]}
    a4 = {r["first_release"] for r in rows("alarm_dates.csv") if r["lead"] == "L2"}
    uses = Counter((r["sample"], r["signal_"+k], r["turn_"+k])
                   for r in rows("turn_attribution.csv") for k in "12" if r["turn_"+k])
    expected = set()
    for r in rows("discovery_clocks.csv.gz"):
        signal = r["signal"]
        if signal not in CODES:
            continue
        series, code, a, b, orient = CODES[signal]
        d = date.fromisoformat(r["available"])
        months = window(d)
        assert date.fromisoformat(r["month"]) == months[-1]
        baseline = final[code]
        side = sign([baseline[m] for m in months], orient)
        assert side == int(r["direction"])
        if d >= FIRST:
            expected.update([(a, d), (b, d)])
        if d >= DIRECT:
            expected.add((code, d))
        x, y = records.get((a, d), {}), records.get((b, d), {})
        diff = {m: x[m]-y[m] for m in x.keys() & y.keys()}
        direct = records.get((code, d), {})
        n1, same1, agree1 = agreement(direct, baseline, months, orient)
        n2, same2, agree2 = agreement(diff, baseline, months, orient)
        first = supplement(d, a, records, board)
        second = supplement(d, b, records, board)
        combined = {m: first[m]-second[m] for m in first.keys() & second.keys()}
        n3, same3, agree3 = agreement(combined, baseline, months, orient)
        paired_day = max(response[a, d], response[b, d]) if (a, d) in response and (b, d) in response else ""
        key = d.isoformat()
        yield dict(signal=signal, series=series, available=d, weekend=int(d.weekday() >= 5),
                   direction=side, l2_assigned=int(series == "curve2" and key in a2),
                   l2_first=int(series == "curve2" and key in a4),
                   onset_uses=uses["discovery", signal, key], cut_uses=uses["snapshot", signal, key],
                   spread_months=n1 if d >= DIRECT else "", spread_equal=same1, spread_sign=agree1,
                   paired_months=n2 if d >= FIRST else "", paired_equal=same2, paired_sign=agree2,
                   spread_ready=response.get((code, d), ""), paired_ready=paired_day,
                   with_board_months=n3 if d >= FIRST else "", with_board_equal=same3, with_board_sign=agree3)
    assert set(records) == expected, (sorted(expected-set(records))[:10], len(set(records)-expected))


def serial(data):
    f = StringIO()
    writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return f.getvalue().encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path, help="Private issue/, late/ and raw/ directories")
    p.add_argument("--fred", required=True, type=Path, help="Three original monthly spread CSVs")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    records, checks = inputs(args.archive/"issue")
    response, late = follow_up(args.archive/"late", records)
    board, bulletins = editions(args.archive/"raw")
    data = list(assess(records, frozen(args.fred), board, response))
    for name, table in (("curve_inputs.csv.gz", checks+late), ("h15_issues.csv", bulletins),
                        ("curve_vintages.csv", data)):
        path = HERE/name
        body = serial(table)
        if args.check:
            saved = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
            assert saved == body
        else:
            path.write_bytes(gzip.compress(body, mtime=0) if name.endswith(".gz") else body)
    print(len(checks), "as-of files,", len(late), "later checks,", len(board), "Board issues,", len(data), "assessments")
    for key, (series, *_) in CODES.items():
        group = [r for r in data if r["signal"] == key]
        for what in ("spread", "paired", "with_board"):
            print(series, what, Counter(r[what+"_months"] for r in group),
                  Counter(r[what+"_sign"] for r in group))


if __name__ == "__main__":
    main()
