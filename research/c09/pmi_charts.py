"""Read four manufacturing histories from three vintage Greenbook supplements.

Compare chart shapes to the original dated assessments. Extract no market data,
find no new targets and leave each publication date and signed clock in place.
"""

from argparse import ArgumentParser
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import correlation
from subprocess import check_output
from xml.etree import ElementTree

from alarm_windows import records, save
from path_check import checked
from pmi_formula import bbe
from ism_timing import CODES, snapshot

# Dates, first month and line order come from the axes, panel labels and
# widths on the cited pages. In 2008 the axes use tenths of a PDF point.
# Each series has (PDF page, line number counting from zero, stroke width, first year).
EARLY = {
    "L1": (21, 0, 0.96, 1984),
    "1554": (20, 0, 0.96, 1991),
    "864": (20, 5, 0.24, 1991),
    "1445": (20, 6, 0.96, 1991),
}
CHARTS = {
    "nov02": ("FOMC20021106gbsup20021101.pdf", "2002-10", 1.0, EARLY),
    "may03": (
        "FOMC20030506gbsup20030502.pdf",
        "2003-04",
        1.0,
        {k: (page - 4, *rest) for k, (page, *rest) in EARLY.items()},
    ),
    "aug08": (
        "FOMC20080805gbsup20080801.pdf",
        "2008-07",
        0.1,
        {
            "L1": (15, 0, 9.6, 2002),
            "1554": (15, 1, 9.6, 2002),
            "864": (15, 5, 9.6, 2002),
            "1445": (15, 9, 9.6, 2002),
        },
    ),
}


def serial(stamp):
    d = date.fromisoformat(stamp[:7] + "-01")
    return d.year * 12 + d.month - 1


def stamp(t):
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def strokes(page):
    width, points = None, []
    for operands, op in page.get_contents().operations:
        if op == b"w":
            width = float(operands[0])
        elif op == b"m":
            points = [tuple(map(float, operands))]
        elif op == b"l":
            points.append(tuple(map(float, operands)))
        elif op == b"S":
            if len(points) > 60:
                yield width, points
            points = []


def poppler(path, page):
    output = check_output(["pdftocairo", "-svg", "-f", str(page), "-l", str(page), path, "-"])
    for elem in ElementTree.fromstring(output).iter():
        data = elem.get("d", "")
        if not elem.get("stroke-width") or data.count("M") != 1 or data.count("L") < 60:
            continue
        parts = data.split()
        assert parts[0] == "M" and set(parts[3::3]) == {"L"}
        yield (
            float(elem.get("stroke-width")),
            [(float(x), float(y)) for x, y in zip(parts[1::3], parts[2::3], strict=True)],
        )


def locate(points, scale, first, last):
    """Use the labelled dates to resolve x. Translation and scale cancel from the sign."""
    x0, y0 = points[0]
    dx = (points[-1][0] - x0) / (last - first)
    assert dx * scale > 1
    series = {}
    for x, y in points:
        j = round((x - x0) / dx)
        assert abs((x - x0) - j * dx) * scale < 0.30
        value = (y - y0) * scale / 0.24
        assert abs(value - round(value)) < 0.04
        assert 0 <= j <= last - first and first + j not in series
        series[first + j] = round(value)
    assert list(series) == sorted(series)
    return series


def bounded(values, tolerance=1):
    """Compare the middle three-point average with four flanks using unshared terms only."""
    assert len(values) == 7
    lo, hi = [], []
    for plus, minus in (([0, 1], [3, 4]), ([1], [4]), ([5], [2]), ([5, 6], [2, 3])):
        difference = sum(values[i] for i in plus) - sum(values[i] for i in minus)
        error = (len(plus) + len(minus)) * tolerance
        lo.append(difference - error)
        hi.append(difference + error)
    if min(lo) > 0:
        return "1"
    if max(hi) < 0:
        return "-1"
    if min(hi) <= 0 and max(lo) >= 0:
        return "0"
    return "unclear"


def check_month(series, t, tolerance):
    if t - 6 < min(series) or t > max(series):
        return ""
    if not all(j in series for j in range(t - 6, t + 1)):
        return "gap"
    return bounded([series[j] for j in range(t - 6, t + 1)], tolerance)


def catalog(root, source, reference):
    from pypdf import PdfReader

    for issue, (filename, end, scale, panels) in CHARTS.items():
        path = checked(root / filename, source[filename])
        pdf = PdfReader(path)
        traced = {}
        for signal, (page, no, width, year) in panels.items():
            if page not in traced:
                traced[page] = list(strokes(pdf.pages[page - 1])), list(poppler(path, page))
            first, last = year * 12, serial(end)
            a, b = traced[page]
            assert a[no][0] == b[no][0] == width
            line = locate(a[no][1], scale, first, last)
            copy = locate(b[no][1], scale, first, last)
            # Cairo can simplify the path. It must preserve every point it retained.
            assert copy.items() <= line.items() and len(line) - len(copy) <= 1
            corr = correlation(line.values(), [float(reference[CODES[signal][1]][m]) for m in line])
            assert corr > 0.98
            row = dict(
                issue=issue,
                file=filename,
                page=page,
                signal=signal,
                series=CODES[signal][0],
                first=stamp(first),
                last=end,
                vertices=len(line),
                poppler_vertices=len(copy),
                omitted="|".join(stamp(i) for i in range(first, last + 1) if i not in line),
                correlation_2014=f"{corr:.5f}",
            )
            yield row, line


def generate(root):
    src = {r["file"]: r["sha256"] for r in records("pmi_documents.csv")}
    ism = {r["file"]: r["sha256"] for r in records("ism_inputs.csv")}
    for file in ("fedstl.idx", "fedstl.dat"):
        checked(root / file, ism[file])
    workbook = "data_BBE2005.xlsx"
    earlier = {k: v[0] for k, v in bbe(checked(root / workbook, src[workbook])).items()}
    charts = list(catalog(root, src, snapshot(root)))
    lookup = {(r["issue"], r["signal"]): line for r, line in charts}
    output = []
    for r in records("ism_timing.csv"):
        signal, month = r["signal"], serial(r["reference"])
        data = {
            k: r[k]
            for k in ("signal", "reference", "scheduled", "direction", "l1_hit", "l1_first", "onset_uses")
        }
        data["bbe"] = check_month(earlier, month, 0) if signal == "L1" else ""
        for issue in CHARTS:
            data[issue] = check_month(lookup[issue, signal], month, 1)
        if data["bbe"] or any(data[k] for k in CHARTS):
            output.append(data)
    report = []
    for row, _ in charts:
        issue = row["issue"]
        sub = [r for r in output if r["signal"] == row["signal"] and r[issue]]
        totals = Counter(r[issue] for r in sub)
        known = [r for r in sub if r[issue] in ("0", "1", "-1")]
        report.append(
            dict(
                **row,
                assessments=len(sub),
                gaps=totals["gap"],
                unclear=totals["unclear"],
                resolved=len(known),
                agree=sum(r["direction"] == r[issue] for r in known),
            )
        )
    return report, output


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--historical", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    reports, signs = generate(args.historical)
    save(reports, "pmi_charts.csv", args.check)
    save(signs, "pmi_chart_signs.csv", args.check)
    print(f"Verified {len(reports)} chart histories and {len(signs)} existing assessment dates.")
