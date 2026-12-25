"""Dating the already published L1 assessments with UK and US records.

Read only dates, seven-print directions and survey inputs. The US calendar
supplies session dates only. No first alarm, case or forward move is rescored.
"""

from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
from statistics import correlation
from subprocess import check_output
from xml.etree import ElementTree

from alarm_windows import calendars, records, save
from ism_timing import calendars as issue_calendars, current, snapshot
from path_check import checked
from pmi_charts import check_month, serial, stamp

# File stem, dates from the axis, first PDF move of the US manufacturing
# composite. Do not substitute production, the UK CBI, or the services curve.
AXES = {
    "may94": ("q294", "1985-01", "1994-03", 65.340, 211.810),
    "aug97": ("q397", "1992-01", "1997-07", 63.145, 645.667),
    "nov98": ("q498", "1990-01", "1998-09", 59.425, 239.125),
    "aug00": ("q300", "1995-01", "2000-05", 60.425, 193.550),
    "feb01": ("ir2001feb", "1975-01", "2001-01", 73.095, 432.170),
    "feb02": ("ir2002feb", "1999-01", "2002-01", 52.135, 213.868),
}
SCHEDULE = range(serial("1992-12"), serial("2015-01"))  # next-month releases


def paths(page):
    """Keep line and Bezier endpoints. A move can restart the same path."""
    stroke = []
    for operands, op in page.get_contents().operations:
        if op in (b"l", b"m", b"c", b"v", b"y"):
            stroke.append(tuple(map(float, operands[-2:])))
        elif stroke:
            if op == b"S":
                yield stroke
            stroke = []


def second_reader(path, page):
    raw = check_output(["pdftocairo", "-svg", "-f", str(page), "-l", str(page), path, "-"])
    for elt in ElementTree.fromstring(raw).iter():
        data = elt.get("d", "")
        if elt.get("stroke-width") and data.count("L") >= 30:
            yield [tuple(map(float, seg.split()[-2:])) for seg in re.split("[MLC]", data.strip())[1:]]


def locate(lines, start):
    (line,) = [z for z in lines if max(abs(a - b) for a, b in zip(z[0], start, strict=True)) < 0.003]
    unique = []
    for x, y in line:
        if unique and x == unique[-1][0]:
            # At three stroke joins in February 2002 the pen restarts
            # one eighth of a point above the last position at the same x.
            _, previous = unique.pop()
            assert abs(y - previous) <= 0.126
            y = (y + previous) / 2
        unique.append((x, y))
    return unique


def assign(points, first, last):
    """Use axis spacing. A missing month stays missing even on a straight line."""
    step = (points[-1][0] - points[0][0]) / (last - first)
    assert step > 0
    k = first
    series = {k: points[0][1]}
    for (x, _), (u, y) in zip(points, points[1:]):
        assert u > x
        k += max(1, round((u - x) / step))
        # A tiny horizontal step at a curve join still has two ordinates.
        assert abs(points[0][0] + (k - first) * step - u) < min(1.1, 1.1 * step)
        series[k] = y
    assert k == last
    return series


def chart(path, page, issue, reference):
    from pypdf import PdfReader

    _, a, b, x, y = AXES[issue]
    start = (x, y)
    first, last = serial(a), serial(b)
    points = locate(paths(PdfReader(path).pages[page - 1]), start)
    check = locate(second_reader(path, page), start)
    error = max(abs(i - j) for p, q in zip(points, check, strict=True) for i, j in zip(p, q, strict=True))
    assert error < 0.003
    line = assign(points, first, last)
    assert list(line) == list(assign(check, first, last))
    corr = correlation(line.values(), [float(reference[t]) for t in line])
    assert corr > 0.98
    return line, dict(
        issue=issue,
        file=path.name,
        page=page,
        first=a,
        last=b,
        vertices=len(line),
        max_reader_difference_pt=f"{error:.4f}",
        correlation_2014=f"{corr:.5f}",
        omitted="|".join(stamp(t) for t in range(first, last + 1) if t not in line),
    )


def page_text(file, page):
    doc = check_output(["pdftotext", "-layout", "-f", str(page), "-l", str(page), file, "-"])
    return " ".join(doc.decode().split())


def documents(work):
    manifest = list(records("pmi_issue_files.csv"))
    docs = {Path(r["file"]).stem: checked(work / "pmi-issues" / r["file"], r["sha256"]) for r in manifest}
    assert len(docs) == len(manifest) == 12
    paper = page_text(docs["release"], 34)
    assert "NAPM NAPM Monthly First business day 10:00 1/1993" in paper
    assert "1/2015" in paper and "General rules with a few exceptions in history" in paper
    march = docs["m199903"]
    assert "NAPM) index had strengthened" in page_text(march, 2)
    note = page_text(march, 11)
    assert "2-3 March 1999" in note and "subsequently become available" in note
    assert "Purchasing Managers Index, had also risen in February" in page_text(march, 15)
    return docs, {Path(r["file"]).stem: int(r["pdf_pages"]) for r in manifest if "|" not in r["pdf_pages"]}


def minutes(docs, pages):
    """Extract overlapping pairs, checking the shared reference month."""
    readings = {}
    for i in range(5, 9):
        key = f"m20010{i}"
        p = page_text(docs[key], pages[key])
        (phrase,) = re.findall(r"National Association of Purchasing Managers.{1,17}?[Ii]ndex had (.{42})", p)
        left, right = map(Decimal, re.findall(r"\d{2}\.\d", phrase))
        if "to" in phrase.split("from")[0]:
            left, right = right, left
        j = 2001 * 12 + i - 3
        assert readings.setdefault(j, left) == left
        readings[j + 1] = right
    assert len(readings) == 5
    return {
        k: int(readings[k] > readings[k - 1]) - int(readings[k] < readings[k - 1])
        for k in readings
        if k - 1 in readings
    }


def first_sessions():
    """US session dates implement the paper's usual schedule, not actual reports."""
    days = calendars(list(records("alarm_inputs.csv.gz")))["SPX_RV63"]
    times = {}
    for day in days:
        ref = day.year * 12 + day.month - 2
        if ref >= SCHEDULE.start:
            times.setdefault(ref, day)
    assert list(times) == list(range(SCHEDULE.start, serial("2026-12")))
    return times


def references(source):
    """Restore dates for earlier references bundled into a later update. Never add signs."""
    history = {serial(r["reference"]): r for r in records("ism_timing.csv") if r["signal"] == "L1"}
    for t in range(serial("1975-07"), serial("2026-12")):
        available = max(source[k][0] for k in range(t - 6, t + 1))
        r = history.get(t, {})
        if r:
            assert str(available) == r["scheduled"]
        else:
            assert str(available) == history[t + 1]["scheduled"]
        yield t, r, available


def generate(work):
    docs, pages = documents(work)
    changes = minutes(docs, pages)
    ref = snapshot(work / "ism-audit")["napm"]
    ff = issue_calendars(work)[0]["L1"]
    times = first_sessions()
    lines, reports = {}, []
    for issue, (key, *_) in AXES.items():
        line, row = chart(docs[key], pages[key], issue, ref)
        lines[issue] = line
        reports.append(row)
    data = []
    for t, r, available in references(current(work)["PMI_USA"]):
        session = times.get(t)
        day = ff.get(t, ("",))[0]
        if r.get("calendar_publication"):
            assert str(day) == r["calendar_publication"]
        row = dict(
            reference=stamp(t) + "-01",
            scheduled=available,
            retained=int(bool(r)),
            direction=r.get("direction", ""),
            l1_hit=r.get("l1_hit", ""),
            l1_first=r.get("l1_first", ""),
            paper_period=int(t in SCHEDULE),
            first_session=session,
            calendar_publication=day,
            days_after_session=(available - session).days if session else "",
            mpc_monthly_change=changes.get(t, ""),
        )
        row.update({issue: check_month(z, t, 1) for issue, z in lines.items()})
        data.append(row)
    for row in reports:
        k = row["issue"]
        totals = Counter(r[k] for r in data if r[k])
        usable = [r for r in data if r[k] in ("-1", "0", "1")]
        row.update(
            assessments=totals.total(),
            missing=totals["gap"],
            unclear=totals["unclear"],
            resolved=len(usable),
            agree=sum(r["direction"] == r[k] for r in usable),
        )
    return data, reports


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data, reports = generate(args.work)
    save(reports, "pmi_uk_charts.csv", args.check)
    save(data, "pmi_timeline.csv", args.check)
    print(
        f"Reconciled {sum(r['vertices'] for r in reports)} plotted months and {sum(r['retained'] for r in data)} L1 assessments."
    )
