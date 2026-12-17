"""Check the vintage and timing of Q09's existing US permit assignments.

Read permit releases, publication metadata, and archival economic tables only.
No index prices, outcomes or validation countries are inputs. The intervals
below are evidence about the original inputs. They never generate new triggers.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
CUT = date(2026, 12, 16)
START = 1970 * 12
ORIGIN = "https://www.federalreserve.gov/monetarypolicy/files/"
STAMP = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?"


def month(t):
    if isinstance(t, str):
        t = date.fromisoformat(t)
    return t.year * 12 + t.month - 1


def start(k):
    return date(k // 12, k % 12 + 1, 1)


def rows(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="") as stream:
        yield from csv.DictReader(stream)


def check(path, expected):
    assert sha256(path.read_bytes()).hexdigest() == expected, path.name
    return path


def history(body, label):
    it = csv.reader(body.splitlines())
    assert next(it) == ["observation_date", label]
    series = {}
    for ref, x in it:
        k = month(ref)
        if k < START or x in (".", ""):
            continue
        assert k not in series and ref == str(start(k))
        series[k] = Fraction(x)
        assert series[k] > 0
    return series


def issued(work):
    traces = {r["file"]: r["sha256"] for r in rows(HERE / "release_inputs.csv.gz")}
    root = work / "release-audit" / "standard"
    calendar = check(root / "dates/27.txt", traces["dates/27.txt"])
    releases = defaultdict(list)
    for raw in calendar.read_text().splitlines():
        t = date.fromisoformat(raw)
        releases[month(t) - 1].append(t)
    current = check(root / "fred/PERMIT.csv", traces["fred/PERMIT.csv"])
    return releases, history(current.read_text(), "PERMIT")


def earlier(work):
    """The same historical St Louis Fed export used for the ISM support check."""
    root = work / "ism-audit"
    for row in rows(HERE / "ism_inputs.csv"):
        check(root / row["file"], row["sha256"])
    meta = (root / "fedstl.idx").read_text().splitlines()[1:]
    values = (root / "fedstl.dat").read_text().splitlines()
    off = 0
    for desc, period in zip(meta[::2], meta[1::2], strict=True):
        n = int(period.split()[-1])
        if desc.startswith("permit "):
            assert "Building Permits" in desc and "SAAR" in desc
            assert period.split()[:4] == ["M", "1960.01", "-", "2013.12"] and n == 648
            return {
                1960 * 12 + i: Fraction(val)
                for i, val in enumerate(values[off : off + n])
                if 1960 * 12 + i >= START
            }
        off += n
    raise AssertionError("Missing historical index entry")


def assigned():
    """Identify the 22 existing US assignments, current turn and recent reversal."""
    path = HERE / "discovery_clocks.csv.gz"
    check(path, json.loads((HERE / "grid_receipt.json").read_bytes())["sha256"][path.name])
    tape = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            if not line.startswith("2378,"):
                continue
            _, ref, stamp, side, flag = line.split(",")
            t = date.fromisoformat(stamp)
            assert t not in tape
            tape[t] = month(ref), int(side), int(flag)
    events = []
    for r in rows(HERE / "release_evidence.csv"):
        if r["id"] == "Q09":
            assert r["signal"] == "2378" and r["side"] == "1"
            events.append((r["sample"], date.fromisoformat(r["decision"]), date.fromisoformat(r["turn"])))
    assert len(events) == 23 and events[-1][0:2] == ("snapshot", CUT)
    (last,) = (r for r in rows(HERE / "odds_now.csv") if r["id"] == "Q09")
    events.append(("reversal", CUT, date.fromisoformat(last["leg1_latest_turn"])))
    items = []
    for sample, d, t in events:
        k, side, verified = tape[t]
        assert k - 18 >= START and t <= d <= CUT
        assert side == (-1 if sample == "reversal" else 1)
        items.append((sample, d, t, k, side, verified))
    return items


def single_vintage(data, k):
    """The original strict three-month moving-average extremum, with one edition."""
    if k not in data:
        return ""
    y = [100 * (data[j] / data[j - 12] - 1) for j in range(k - 6, k + 1)]
    sm = [round(sum(y[p : p + 3]) / 3, 10) for p in range(5)]
    middle = sm.pop(2)
    return int(middle < min(sm)) - int(middle > max(sm))


def observations(archive):
    """Resolve only the ALFRED issues inventoried in the public ledger."""
    body = {}
    for file in sorted(archive.glob("*.json")):
        captures = json.loads(file.read_bytes())
        assert not set(body).intersection(captures)
        body.update(captures)
    out = {}
    for doc in rows(HERE / "permit_documents.csv"):
        if doc["source"] != "ALFRED":
            continue
        link = doc["url"]
        parsed = parse_qs(urlparse(link).query)
        day = date.fromisoformat(doc["issue"])
        assert link.startswith(STAMP) and parsed["id"] == ["PERMIT"] and parsed["vintage_date"] == [str(day)]
        content = body[link]
        assert sha256(content.encode()).hexdigest() == doc["sha256"]
        data = history(content, "PERMIT_" + day.strftime("%Y%m%d"))
        k = month(parsed["coed"][0]) if "coed" in parsed else None
        if k is not None:
            assert set(data) == set(range(k - 18, k + 1))
        assert (day, k) not in out
        out[day, k] = data
    assert len(out) == 27
    return out


def pdf_text(path, page=None):
    selected = [] if page is None else ["-f", str(page), "-l", str(page)]
    return subprocess.check_output(["pdftotext", "-layout", *selected, str(path), "-"]).decode()


def tabular(text, layout):
    """First all-unit permits row. Numeric columns are one-based, including annuals."""
    match = re.search(r"(?im)^ *(?:Total )?permits(?: issued)? +(?:\(r\) +)?[.0-9].*", text)
    assert match
    line = match[0]
    if layout == "millions":
        return [
            Fraction(x.replace(",", ".")) * 1000 for x in re.findall(r"(?<!\d)[0123]?[.,]\d\d(?!\d)", line)
        ]
    assert layout == "thousands"
    return [
        Fraction(x.replace(",", ""))
        for x in re.findall(r"(?<![\d.])(?:[12],?\d{3}|[5-9]\d{2})(?![.\d])", line)
    ]


def vertical(text, label):
    """In 1971, the monthly reference runs down the page and permits are at right."""
    match = re.search(r"(?m)^\s*(?:1971 *- *)?" + label + r"\b.*?([12],\d{3})\s*$", text)
    assert match
    return Fraction(match[1].replace(",", ""))


def record_dates(path, d):
    """Two staff chronology tables explicitly date the corresponding housing starts releases."""
    pattern = {
        date(1983, 8, 17): r"July\s+8-16-83",
        date(1987, 2, 4): r"Dec\.\s+01-21-87",
    }
    if d not in pattern:
        return
    (line,) = (
        s for s in pdf_text(path).splitlines() if s.strip().startswith("Housing starts, private (thous.)")
    )
    assert re.search(pattern[d], line), d


def staff(folder, releases, needed):
    # These internal Federal Reserve documents were not public on their cover dates.
    # The date bounds describe which vintages had been prepared. They establish no
    # exact timestamp for public availability of any specific permits observation.
    estimates = defaultdict(list)
    seen = set()
    for r in rows(HERE / "permit_documents.csv"):
        if r["source"] == "ALFRED":
            continue
        link = r["url"]
        d = date.fromisoformat(r["issue"])
        name = link.split("/")[-1]
        assert link == ORIGIN + name and name not in seen
        assert name.lower().endswith(d.strftime("%Y%m%d") + ".pdf")
        seen.add(name)
        path = check(folder / name, r["sha256"])
        if not r["page"]:
            assert not r["layout"] and not r["months"] and not r["columns"]
            continue
        text = pdf_text(path, r["page"])
        record_dates(path, d)
        layout = r["layout"]
        vertical_table = layout == "vertical"
        digits = None if vertical_table else tabular(text, layout)
        quantum = 10 if layout == "millions" else 1
        for ref, col in zip(r["months"].split("|"), r["columns"].split("|"), strict=True):
            k = month(ref + "-01")
            assert k in needed and 1 <= month(d) - k <= 4 and releases[k][0] <= d
            if vertical_table:
                assert start(k).strftime("%B") == col
                x = vertical(text, col)
            else:
                assert int(col) > 0
                x = digits[int(col) - 1]
            assert x > 0 and x.denominator == 1
            estimates[k].append((d, int(x), quantum))
    assert len(seen) == 308 and len(estimates) == 139 and sum(map(len, estimates.values())) == 296
    return estimates


def bounds(annual):
    """All four strict contrasts. Cancel shared growth terms before bounding.

    Each triple is compared with the middle triple. A bound including zero
    gives no affirmative evidence. Leave room for the 10-place MA rounding.
    """
    assert len(annual) == 7
    tests = (([0, 1], [3, 4]), ([1], [4]), ([5], [2]), ([5, 6], [2, 3]))
    min_delta, max_delta = [], []
    for plus, minus in tests:
        min_delta.append(sum(annual[i][0] for i in plus) - sum(annual[j][1] for j in minus))
        max_delta.append(sum(annual[i][1] for i in plus) - sum(annual[j][0] for j in minus))
    limits = [(a*100/3, b*100/3) for a, b in zip(min_delta, max_delta)]
    eps = Fraction(3, 10**12)
    if min(min_delta) > eps:
        return "supports_trough", limits
    if min(max_delta) < -eps:
        return "inconsistent", limits
    return "unresolved", limits


def interval(estimates, k, asof):
    vals = []
    for j in range(k - 6, k + 1):
        pair = []
        for i in (j, j - 12):
            usable = [(v, q) for t, v, q in estimates.get(i, ()) if t <= asof]
            if not usable:
                break
            low = min(Fraction(2 * v - q, 2) for v, q in usable)
            high = max(Fraction(2 * v + q, 2) for v, q in usable)
            assert 0 < low <= high
            pair.append((low, high))
        if len(pair) == 2:
            (lo, hi), (den_min, den_max) = pair
            vals.append((lo / den_max, hi / den_min))
    if len(vals) != 7:
        return len(vals), "incomplete", []
    status, limits = bounds(vals)
    return len(vals), status, limits


def audit(work):
    release, cut = issued(work)
    old = earlier(work)
    items = assigned()
    needed = {
        j
        for _, _, _, k, _, verified in items
        if not verified
        for gap in (0, 12)
        for j in range(k - gap - 6, k - gap + 1)
    }
    assert len(needed) == 145 and all(len(release[j]) == 1 for j in needed)
    estimates = staff(work / "fed-books", release, needed)
    snapshots = observations(work / "permit-vintages" / "issues")
    first = snapshots.pop((date(1999, 8, 17), None))
    out = []
    for sample, decision, t, k, side, verified in items:
        n_early = n_late = staff_early = staff_late = issue = asof = ""
        limits = []
        if verified:
            assert t in release[k] and t <= decision
            cal = t
            issue = single_vintage(snapshots.pop((t, k)), k)
            asof = single_vintage(snapshots.pop((decision, k)), k)
            assert issue == side
        else:
            assert t == start(k + 1) + timedelta(days=59)
            (cal,) = release[k]
            n_early, staff_early, _ = interval(estimates, k, t)
            n_late, staff_late, limits = interval(estimates, k, decision)
            assert single_vintage(cut, k) == single_vintage(first, k) == single_vintage(old, k) == side
        out.append(
            dict(
                sample=sample,
                decision=decision,
                reference=str(start(k))[:7],
                scheduled=t,
                assigned_sign=side,
                original_first_print=verified,
                age_days=(decision - t).days,
                calendar_date=cal,
                calendar_age_days=(decision - cal).days,
                same_issue_sign=issue,
                decision_issue_sign=asof,
                aug1999_snapshot_sign=single_vintage(first, k),
                gretl_snapshot_sign=single_vintage(old, k),
                cut_history_sign=single_vintage(cut, k),
                staff_pairs_by_schedule=n_early,
                staff_range_by_schedule=staff_early,
                staff_pairs_by_decision=n_late,
                staff_range_by_decision=staff_late,
            )
        )
        for i, label in enumerate(("minus2", "minus1", "plus1", "plus2")):
            for j, edge in enumerate(("low", "high")):
                out[-1][f"staff_{label}_{edge}_pp"] = f"{float(limits[i][j]):.6f}" if limits else ""
    assert len(out) == 24 and not snapshots
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    out = audit(args.work)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(out[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(out)
    path = HERE / "permit_audit.csv"
    if args.write:
        path.write_text(buf.getvalue())
    else:
        assert path.read_text() == buf.getvalue()
    print("Checked 22 assigned permits turns, the current turn and reversal against dated source files.")


if __name__ == "__main__":
    main()
