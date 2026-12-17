"""Extract BoJ decision days, 1998–2026. Run python boj.py for an offline replay.

The direct BOJ domain returned 403 in the research cloud. The official tables
were fetched via Exa web_fetch_exa (Markdown), then reduced in Python to the
source date columns in boj_cells.csv. To refresh, put those URL-tagged exports
from the URLs in boj_coverage.csv in work/boj as *.txt and use --extract.
The archives before 2010 are covered by the official annual minutes indexes.
Only the last meeting day is used, never the minutes publication day.
"""
from collections import defaultdict
import argparse
import calendar
import csv
import datetime as dt
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
BASE = "https://www.boj.or.jp/en/mopo/mpmsche_minu/"
IMES = "https://www.imes.boj.or.jp/research/papers/english/21-E-02.pdf"
REPORT = "https://www.boj.or.jp/en/mopo/diet/d_report/hanki02a.htm"
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if i}


def write(name, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)



def appendix_dates(path):
    """Quarterly launch schedules, then six-month and annual attachments."""
    for section in path.read_text(encoding="utf-8").split("URL: ")[1:]:
        url = section.splitlines()[0].strip()
        launch = "mpm9712a.htm" in url
        link = re.search(r"/minu_(\d{4})/g\d{2}(\d{2})\d{2}\.(?:htm|pdf)$", url)
        if not (launch or link) or "Date of MPM" not in section:
            continue
        y, m = (1997, 12) if launch else (int(link[1]), int(link[2]))
        if y >= 2015 or (y >= 2008 and m != 12):
            continue
        year = y + int(m == 12)
        if year == 1998:
            # Supersede the provisional launch dates after March.
            keep = {12: range(1, 4), 3: range(4, 10), 9: range(10, 13)}.get(m, ())
        elif year <= 2007:
            keep = {12: range(1, 7), 6: range(7, 13)}.get(m, ())
        else:
            keep = range(1, 13)
        month = None
        for line in section.split("Date of MPM")[-1].splitlines():
            if line.startswith("Dec. "):  # Last row can fall outside the Markdown table
                line = "| Dec. | " + line[5:].split("To be announced")[0] + " | |"
            if not line.startswith("|"):
                continue
            a, b, c = [x.strip() for x in line.split("|")[1:4]]
            if a[:3].lower() in MONTHS:
                month = a[:3].title()
            if not month or MONTHS[month.lower()] not in keep or not b[:1].isdigit():
                continue
            cell = b + (" " + c if line.count("|") > 6 else "")
            cell = re.sub(r"<sup>.*?</sup>", "", cell)
            for day in re.finditer(r"\d+\s*\([A-Za-z]+\.?\)(?:,\s*\d+\s*\([A-Za-z]+\.?\))?", cell):
                yield year, f"{month} {day[0]}", url


def revisions(path):
    """Changed decision dates in the minutes and the schedule addenda."""
    for section in path.read_text(encoding="utf-8").split("URL: ")[1:]:
        url = section.splitlines()[0].strip()
        if not re.search(r"/(?:minu_2004/g\d{6}|m_ref/ads\d+)\.htm$", url):
            continue
        if "Date of MPM" not in section or "Revised" not in section:
            continue
        for line in section.split("Date of MPM")[-1].splitlines():
            if not line.startswith("|"):
                continue
            a, b = [x.strip() for x in line.split("|")[1:3]]
            if re.search(r"\d{4}", a):
                year = int(re.search(r"\d{4}", a)[0])
            if b.count(",") == 2:
                new = re.match(r"^.*?\),.*?\)", b)[0]
                yield year, f"{a} {new}", url


def extract(folder):
    cells = {}
    for path in sorted(folder.rglob("*.txt")):
        for year, cell, url in revisions(path):
            cells[(year, "amended", cell)] = dict(year=year, kind="amended", cell=cell, url=url)
        for year, cell, url in appendix_dates(path):
            cells[(year, "initial", cell)] = dict(year=year, kind="initial", cell=cell, url=url)
        url, year, special_table = "", None, False
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("URL: "):
                url = line[5:].strip()
                year = None
                special_table = False
                if url.startswith(BASE + "minu_"):
                    year = int(url.split("minu_")[-1].split("/")[0])
            if url == IMES:
                if line.startswith("## Table"):
                    special_table = "Table 1: List of Unscheduled" in line
                match = re.match(r"\| (\d{1,2}/\d{1,2}/\d{4}) \|", line)
                if special_table and match:
                    cell = match.group(1)
                    year = int(cell.split("/")[-1])
                    cells[(year, "exception", cell)] = dict(year=year, kind="exception",
                                                            cell=cell, url=url)
            if url == REPORT:
                if line.startswith("#") and "First Half of Fiscal" in line:
                    year = int(re.search(r"Fiscal (\d{4})", line)[1])
                match = re.search(r"At the MPM on ([A-Za-z]+ \d+), .* was shortened", line)
                if match:
                    cell = match.group(1)
                    cells[(year, "exception", cell)] = dict(year=year, kind="exception",
                                                            cell=cell, url=url)
            if not url.startswith(BASE):
                continue
            heading = re.search(r"Scheduled Dates of Monetary Policy Meetings in (\d{4})", line)
            if heading and line.startswith("#"):
                year = int(heading[1])
            if re.fullmatch(r"## \d{4}", line):
                year = int(line.split()[-1])
            if not line.startswith("|"):
                continue
            a, b = [x.strip() for x in line.split("|")[1:3]]
            if re.search(r"/m_ref/(?:rel|mref)\d{6}[a-z]\.", url) and year and year >= 2016:
                if not re.match(r"[A-Za-z]+\.?\s+\d", a):
                    continue
                # Earlier English PDFs can split the final weekday into the
                # adjacent column. The amendment prints new, then old dates.
                kind = "amended" if url.endswith(".htm") else "initial"
                if kind == "amended" and a.count(",") < 2:
                    continue
                cell = a
                if kind == "amended":
                    cell = re.match(r"^.*?\),.*?\)", a)[0]
                if re.search(r"\d$", cell):
                    cell += " " + re.match(r"^\([^)]+\)", b)[0]
            elif url in (BASE + "past.htm", BASE + "index.htm"):
                if not re.match(r"[A-Za-z]+\.?\s+\d", a) or year > 2026:
                    continue
                cell = a
                kind = "calendar"
            elif re.match(r"Meeting\s*on", b) and url.startswith(BASE + "minu_") and url.endswith("index.htm"):
                cell = b
                kind = "minutes"
            elif url == BASE + "m_ref/index.htm" and re.search(
                r"Calling of|Ad hoc|Schedule for the Next|Schedule of the Monetary Policy Meeting", b
            ):
                year = int(a.split()[-1])
                cell = a + " | " + b
                kind = "notice"
            else:
                continue
            cell = cell.split("[")[0].strip()
            cells[(year, kind, cell)] = dict(year=year, kind=kind, cell=cell, url=url)
    write("boj_cells.csv", [cells[key] for key in sorted(cells)])


def parse(year, cell):
    if "/" in cell:
        return dt.datetime.strptime(cell, "%m/%d/%Y").date()
    s = cell.split("|")[0]
    day = int(re.findall(r"\b\d{1,2}\b", s)[-1])
    month = [MONTHS[w[:3].lower()] for w in re.findall(r"[A-Za-z]+", s)
             if w[:3].lower() in MONTHS][-1]
    date = dt.date(int(year), month, day)
    weekdays = re.findall(r"\(([A-Za-z]+)\.?\)", s)
    if weekdays:
        assert date.strftime("%a") == weekdays[-1][:3], (date, cell)
    assert date.weekday() < 5, (date, cell)
    return date


def generate():
    calendar_dates, minutes, notice, exception, initial, amended = {}, {}, {}, {}, {}, {}
    kinds = {"calendar": calendar_dates, "minutes": minutes, "notice": notice,
             "exception": exception, "initial": initial, "amended": amended}
    coverage = defaultdict(list)
    with (ROOT / "boj_cells.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = parse(row["year"], row["cell"])
            assert d not in kinds[row["kind"]], row
            kinds[row["kind"]][d] = row
            coverage[row["kind"], row["url"]].append(d)
    assert {d.year for d in minutes} == set(range(1998, 2027))
    assert {d.year for d in calendar_dates} == set(range(2010, 2027))
    overlap = lambda dates: {d for d in dates if 2010 <= d.year and d <= max(minutes)}
    assert overlap(calendar_dates) == overlap(minutes), overlap(calendar_dates) ^ overlap(minutes)
    primary = {d: row for d, row in minutes.items() if d.year < 2010}
    primary.update(calendar_dates)
    assert len(primary) == len(set(minutes) | set(calendar_dates))
    assert set(exception) <= set(primary)
    assert all(coverage["exception", u] for u in [IMES, REPORT])
    assert {d for d in primary if d.year == 1998} == {d for d in initial if d.year == 1998}
    assert all(sum(day.year == y for day in initial) == 14 for y in range(2011, 2016))
    assert all(sum(day.year == y for day in initial) == 8 for y in range(2016, 2027))
    assert set(amended) <= set(primary)
    assert {d for d in primary if d.year >= 2022} == {d for d in initial if d.year >= 2022}
    rows = []
    for date in sorted(primary):
        row = primary[date]
        # Alert for ad hoc meetings and short-notice schedule changes. An
        # absent flag does not prove a vintage schedule was available.
        notices = [day for day in notice if 0 <= (date - day).days <= 4]
        # Where only a retrospective record is available, assign visibility
        # at the close on decision day as a conservative lower bound.
        change = min(notices) if notices else date if date in exception else ""
        source = notice[change]["url"] if notices else exception.get(date, {}).get("url", "")
        prior = date if date in initial else ""
        if not prior:
            # Match only genuinely superseded dates, never the closest
            # regular meeting to an unscheduled meeting in the same month.
            replaced = [day for day in initial.keys() - primary.keys()
                        if (day.year, day.month) == (date.year, date.month)]
            assert len(replaced) <= 1, (date, replaced)
            prior = replaced[0] if replaced else ""
            assert change or date in amended, date
        rows.append(dict(date=date, source=row["url"], source_type=row["kind"],
                         minutes_crosscheck="Y" if date in minutes and date in calendar_dates else "",
                         short_notice=change,
                         notice_source=source,
                         notice_basis="notice" if notices else "same day assumed" if change else "",
                         prior_scheduled_date=prior,
                         prior_schedule_source=initial.get(prior, {}).get("url", ""),
                         amendment_source=amended.get(date, {}).get("url", "")))
    advance = [r["prior_scheduled_date"] for r in rows if r["prior_scheduled_date"]]
    assert len(advance) == len(set(advance)) == len(initial)
    write("boj.csv", rows)
    notes = {"calendar": "Last day from Date of MPM, includes prospective schedule",
             "minutes": "Last day from meeting date column, primary before 2010 and cross-check thereafter",
             "notice": "Selected unscheduled and revised meeting notices. Not a full vintage calendar",
             "exception": "Unscheduled or shortened meetings, IMES Table 1 or semiannual report para 9",
             "initial": "Approved advance dates from launch notice, prior minutes or schedule PDF",
             "amended": "Schedule change announced before the two-session forecast window"}
    write("boj_coverage.csv", [dict(source="BoJ " + kind, url=url, start=min(dates), end=max(dates),
         rows=len(dates), notes=notes[kind] + ". BoJ via Exa, direct Python blocked for BoJ schedule.")
         for (kind, url), dates in sorted(coverage.items())])
    print(f"{len(rows)} decision dates, {len(overlap(minutes))} calendar/minutes matches, "
          f"{len(advance)} advance dates, from {min(primary)} through {max(primary)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="Rebuild date cells from Exa exports")
    if parser.parse_args().extract:
        extract(ROOT / "work" / "boj")
    generate()

