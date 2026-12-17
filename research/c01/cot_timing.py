"""Reconstruct CFTC releases from schedules and published exception notices.

No future report participates in an earlier week's z-score. Where an explicit
correction affected the downloaded observation, withhold it through that
correction date. The caller uses strict date comparisons, never same-day fills.
"""
from __future__ import annotations

import html
import json
import re
from collections import Counter
from email.utils import parsedate_to_datetime

import holidays
import pandas as pd

DAY = pd.Timedelta(days=1)
WEEK = 7 * DAY
MONTH = (r"(?:January|February|March|April|May|June|July|August|September|"
         r"October|November|December)")
DATE = rf"(?:{MONTH} \d{{1,2}}, \d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{4}})"


def article(path):
    """One plain text line per CMS paragraph or table row."""
    match = re.search(r"<article[^>]*>(.*?)</article>", path.read_text(), re.DOTALL)
    if not match:
        raise ValueError(f"No CFTC article in {path}")
    s = re.sub(r"</(?:p|tr|li|h[1-9])>", "\n", match.group(1))
    text = html.unescape(re.sub("<[^>]*>", " ", s))
    return [" ".join(x.split()) for x in text.splitlines() if x.strip()]


def dates(line):
    return [pd.Timestamp(x) for x in re.findall(DATE, line)]


def one(lines, needle):
    hits = [line for line in lines if needle in line]
    if len(hits) != 1:
        raise ValueError(f"Ambiguous or missing notice {needle}")
    return hits[0]


def friday(t):
    # Holiday as-of Friday substitutes for NEXT Tuesday in historical data.
    return (t + DAY).to_period("W-FRI").end_time.normalize()


def schedule_annual(raw):
    lines = article(raw / "calendar.html")
    year = int(one(lines, "Release Schedule").split()[0])
    table = {}
    for line in lines:
        if re.match(MONTH + r" \d", line):
            month = line.split()[0]
            for d in re.findall(r"\d+", line):
                release = pd.Timestamp(f"{month} {d}, {year}")
                scheduled = release - (release.weekday() - 4) % 7 * DAY
                if scheduled in table:
                    raise ValueError(f"Two releases for {scheduled}")
                table[scheduled] = release
    if len(table) < 50:
        raise ValueError("Missing official annual schedule")
    return table


def delayed(raw, notices):
    """Map nominal Friday to conservatively dated issuance."""
    result = {}
    # 2013 provides release weeks, not precise dates. Use the last business day
    # of each named recovery week where a day was not given.
    bulletin = one(article(raw / "backlog2013.html"), "first report being published")
    first, due, second_week, third_week, resumed = dates(bulletin)
    if not (second_week + 4 * DAY == first + WEEK and third_week + 4 * DAY == resumed):
        raise ValueError("Changed 2013 schedule")
    for i, t in enumerate((first, second_week + 4 * DAY, second_week + 4 * DAY,
                           resumed, resumed)):
        result[due + i * WEEK] = (t, "shutdown2013_week_bound")

    # Issuance twice weekly until the ordinary release schedule catches up.
    bulletin = one(article(raw / "backlog2019.html"), "last COT report was published")
    if "Tuesday and another on Friday" not in bulletin:
        raise ValueError("Changed 2019 schedule")
    _, due, _, new = dates(bulletin)
    for _ in range(20):
        if new <= due:
            break
        result[due] = (new, "shutdown2019_schedule")
        due += WEEK
        new += (4 if new.dayofweek == 4 else 3) * DAY
    if new > due:
        raise ValueError("Unresolved 2019 backlog")

    # The regulator posted each issue of the ION backlog separately.
    ion = [line for line in notices if "staff is issuing" in line
           and "originally scheduled to be published" in line]
    if not ion:
        raise ValueError("Missing ION archive")
    for line in ion:
        actual, due = dates(line)[:2]
        result[due] = (actual, "ion_notice")

    # The accelerated timetable superseded the November announcement.
    latest = notices[:next(i for i, s in enumerate(notices) if "First catch-up" in s)]
    if not any("Accelerate Publication" in s for s in latest):
        raise ValueError("Unrecognized shutdown schedule")
    updated = [dates(s) for s in latest if len(dates(s)) == 3]
    if not updated:
        raise ValueError("Missing accelerated shutdown schedule rows")
    for report, _, actual in updated:
        result[friday(report)] = (actual, "shutdown2025_schedule")
    return result


def revisions(notices):
    """Return [start, stop, earliest safe release, affected contracts, tag]."""
    corrections = []
    # The regulator explicitly revised historical compressed energy files.
    energy = one(notices, "historical Compressed Reports (in text and EXCEL formats)")
    publication, _, start = dates(energy)[:3]
    corrections.append((start, publication, publication, {"067651"}, "energy_reclassification"))
    # Individual official corrections affecting the legacy futures sample.
    for key, codes in (
        ("CME Group Russian Ruble", {"090741", "092741", "096742", "097741", "099741", "112741", "232741"}),
        ("Updated commitments reports for", None),
        ("position reporting errors affecting several contract markets", {"042601", "043602", "13874A"}),
        ("additional reportable positions have been added", {"043602", "13874A", "209742", "088691"}),
    ):
        line = one(notices, key)
        publication, source_date = dates(line)[:2]
        if codes and not all(code in " ".join(notices[notices.index(line):notices.index(line)+23])
                             for code in codes):
            raise ValueError(f"Changed list of affected contracts: {key}")
        corrections.append((source_date, source_date, publication, codes, "correction_notice"))
    return corrections


def calendar(raw, report_dates):
    """Report dates and releases are local calendar dates, in New York."""
    notices = article(raw / "notices.html")
    annual, backlog = schedule_annual(raw), delayed(raw, notices)
    years = range(min(report_dates).year, max(report_dates).year + 2)
    federal = holidays.US(years=years, categories=("government",))
    processing = pd.offsets.CustomBusinessDay(n=3, holidays=sorted(federal))
    paths = [raw / "weekly" / f"{report:%Y%m%d}.json" for report in report_dates if report.year >= 2018]
    headers = [json.loads(p.read_text()) for p in paths if p.is_file()]
    by_day = Counter(parsedate_to_datetime(h["modified"]).date() for h in headers
                     if h["status"] == 200 and h["modified"])
    rows = []
    for report in sorted(report_dates):
        week_end = friday(report)
        published = max(week_end, report + processing)
        stamp = pd.NaT
        flag = "friday_est" if published == week_end else "holiday_est"
        if report.dayofweek != 1:
            flag = "irregular_asof_est"
        if week_end in annual:
            published, flag = annual[week_end], "cftc_calendar"
        if week_end in backlog:
            published, flag = backlog[week_end]
        sidecar = raw / "weekly" / f"{report:%Y%m%d}.json"
        if report.year >= 2018 and sidecar.exists():
            obj = json.loads(sidecar.read_text())
            if obj["status"] == 200:
                body = sidecar.with_suffix(".htm").read_text(encoding="latin1")
                if f"POSITIONS AS OF {report:%m/%d/%y}" not in body:
                    flag += "+archive_wrong_asof"
                elif obj["modified"]:
                    modified = parsedate_to_datetime(obj["modified"])
                    stamp = pd.Timestamp(modified).tz_convert("America/New_York").tz_localize(None).normalize()
                    if stamp == published:
                        flag += "+archive_match"
                    elif report.year >= 2019 and stamp > published and by_day[modified.date()] < 3:
                        # Never assume a file update proves that an observation
                        # was already available on the regular schedule.
                        flag += "+archive_later"
                        published = stamp
                    elif stamp < published:
                        flag += "+archive_earlier"
                    else:
                        flag += "+migration"
            else:
                flag += "+archive_missing"
        if not report < published:
            raise ValueError(f"Publication on or before as-of date for {report}")
        rows.append(dict(report_date=report, week_end=week_end, release_date=published,
                         archive_modified=stamp, quality=flag))
    return pd.DataFrame(rows), revisions(notices)
