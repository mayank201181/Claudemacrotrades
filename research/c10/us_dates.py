"""C10. Actual CPI / Employment Situation dates. No first-Friday substitutions.

Run `python us_dates.py` offline. To rebuild the public-source excerpts with a
new Exa web_fetch_exa export, save the markdown for each URL in SOURCES in a
directory as <key>.txt. Run `python us_dates.py --extract <directory>`. BLS
historical release tables are by reference period, not by publication year.
The yearly calendar is checked against ALFRED, as ALFRED also includes changes
to series outside the monthly BLS news releases.
"""
import argparse
import csv
import datetime as dt
import re
from calendar import month_abbr
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "us_calendar_extracts.txt"
SOURCES = {
    "archcpi": "https://www.bls.gov/bls/news-release/cpi.htm",
    "archnfp": "https://www.bls.gov/bls/news-release/empsit.htm",
    "bpdf": "https://www.bls.gov/bls/histreleasedates.pdf",
    **{f"bls{y}": f"https://www.bls.gov/schedule/{y}/home.htm" for y in range(2001, 2028)},
    **{f"a{i}": f"https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid={i}"
       for i in (10, 50)},
}
START = dt.date(1991, 1, 1)
ASOF = dt.date(2026, 12, 17)
END = dt.date(2027, 1, 31)
MONTHS = {m.lower(): n for n, m in enumerate(month_abbr) if n}
SERIES = {"a10": "CPI", "a50": "NFP"}


def extract(directory):
    """Retain only relevant, verbatim calendar lines, normalizing whitespace."""
    output = []
    for key, url in SOURCES.items():
        raw = (directory / f"{key}.txt").read_text(encoding="utf-8")
        assert f"URL: {url}" in raw
        output.append(f"@@ {key} {url}")
        for line in raw.splitlines():
            line = " ".join(line.split())
            if key.startswith("arch"):
                if "Not published because of" not in line:
                    continue
            elif key == "bpdf":
                if "Release dates for the Producer" in line:
                    break
                if not re.search(r"^#+ Release dates for (national employment|the Consumer Price Index)|^\| (199\d|2000) \|", line):
                    continue
            elif key.startswith("bls"):
                if not re.search(r"(Employment Situation|Consumer Price Index(?:es)?)(, | for )", line):
                    continue
            else:
                if not re.fullmatch(r"\d{4}-\d\d-\d\d", line) or not START <= dt.date.fromisoformat(line) <= ASOF:
                    continue
            output.append(line)
    FIXTURE.write_text("\n".join(output) + "\n", encoding="utf-8")


def month(name):
    return MONTHS[name[:3].lower()]


def parse():
    source_dates = {}
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if line.startswith("@@ "):
            _, key, url = line.split()
            assert url == SOURCES[key]
            source_dates[key] = set()
            rows = source_dates[key]
        elif key.startswith("arch"):
            name, year = re.match(r"- (\w+) (\d{4})", line).groups()
            kind = "CPI" if key == "archcpi" else "NFP"
            rows.add((dt.date(int(year), month(name), 1), kind))
        elif key == "bpdf":
            if line.startswith("#"):
                kind = "NFP" if "national employment" in line else "CPI"
                continue
            ref_year, *dates = [c.strip() for c in line.strip("|").split("|")]
            assert len(dates) == 12
            for ref_mon, value in enumerate(dates, start=1):
                name, day, year = re.match(r"(\w+) (\d+)(?:, (\d{4}))?", value).groups()
                # Markdown fuses two superscript footnotes to a year and day.
                if int(day) > 31:
                    day = day[:-1]
                date = dt.date(int(year or ref_year), month(name), int(day))
                assert date > dt.date(int(ref_year), ref_mon, 1)
                if START <= date and date.year <= 2000:
                    rows.add((date, kind))
        elif key.startswith("bls"):
            kind = "NFP" if "Employment Situation" in line else "CPI"
            if line.startswith("|"):
                name, day, year = re.search(r", (\w+) (\d+), (\d{4})", line).groups()
                date = dt.date(int(year), month(name), int(day))
            else:
                # Early files list Jan of the following year as well.
                refname, refyear, name, day = re.search(
                    r", (\w+) (\d{4}) (\w+)\.? (\d+)", line).groups()
                year = int(refyear) + int(month(name) < month(refname))
                date = dt.date(year, month(name), int(day))
            if date.year == int(key[3:]) and date <= END:
                rows.add((date, kind))
        else:
            rows.add((dt.date.fromisoformat(line), SERIES[key]))
    assert set(source_dates) == set(SOURCES)
    return source_dates


def write(name, columns, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(columns.split())
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", type=Path)
    args = parser.parse_args()
    if args.extract:
        extract(args.extract)
    grouped = parse()
    bls = {entry: key for key in grouped if key.startswith("b") for entry in grouped[key]}
    omitted = set.union(*(grouped[key] for key in grouped if key.startswith("arch")))
    alfred = set.union(*(grouped[key] for key in SERIES))
    actual = {entry for entry in bls if entry[0] <= ASOF}
    print("BLS entries absent from ALFRED", sorted(actual - alfred))
    print("ALFRED-only dates excluded", len(alfred - actual))
    # All BLS dates should either match ALFRED or replace an ALFRED weekend
    # record in the same month. Fail closed if a new discrepancy appears.
    for d, kind in actual - alfred:
        assert any(k == kind and t.weekday() >= 5 and (d.year, d.month) == (t.year, t.month)
                   for t, k in alfred - actual)
    assert {k for d, k in bls if d > ASOF} == set(SERIES.values())
    assert all(date.weekday() < 5 for date, _ in bls)
    print("n", len(bls), "actual", len(actual), "confirmed", len(actual & alfred))
    for y in range(1991, 2027):
        for kind in SERIES.values():
            n = sum(d.year == y and t == kind for d, t in bls)
            exceptions = sum(d.year == y and t == kind for d, t in omitted)
            assert n == 12 - exceptions, (y, kind, n)
    rows = [(d, t, SOURCES[bls[d, t]]) for d, t in sorted(bls)]
    write("us_dates.csv", "date series source", rows)
    coverage = []
    for key, group in grouped.items():
        if key.startswith("arch"):
            title = f"BLS {min(group)[1]} omitted release check"
            notes = "Reference month only. No standalone release due to federal funding lapse."
        elif key in SERIES:
            title = f"ALFRED {SERIES[key]}"
            notes = (f"Cross-check, {len(group - actual)} dates absent from BLS monthly calendars excluded. "
                     "Release-wide file also includes revisions.")
        else:
            title = "BLS CPI and Employment Situation"
            notes = ("Historical release dates by reference month" if key == "bpdf"
                     else "BLS annual release schedule, including shutdown changes")
            if min(group)[0] > ASOF:
                notes = "Scheduled as of study cutoff, January only."
            else:
                notes += f". {len(group & alfred)}/{len(group)} also on ALFRED."
                for d, kind in sorted(group - alfred):
                    notes += f" Prefer BLS {kind} {d} over ALFRED weekend date."
        coverage.append([title, SOURCES[key], min(group)[0], max(group)[0], len(group),
                         notes + " Exa text snapshot." + (
                             " Revised schedules may not have been known ex ante."
                             if key.startswith("b") and min(group)[0] <= ASOF else "")])
    write("us_coverage.csv", "source url start end rows notes", coverage)


if __name__ == "__main__":
    main()
