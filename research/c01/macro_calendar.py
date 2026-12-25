"""Derive the non-price US CPI publication ledger from public archived documents.

The original Exa indexed text/markdown is private scratch, never source code.
Use --list to get the BLS exception-period archive links. Parse only the named
official tables. See macro_notes.md for retrieval and coverage.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

if __package__:
    from .macro import BLS, CUTOFF, RELEASES
else:
    from macro import BLS, CUTOFF, RELEASES

INDEX_URL = "https://data.bls.gov/timeseries/CUUR0000SA0?years_option=all_years"
BLS_HIST = "https://www.bls.gov/bls/histreleasedates.pdf"
BLS_NEWS = "https://www.bls.gov/news.release/history/cpi_"
REVISION_NOTE = "https://www.asc.ohio-state.edu/mcculloch.2/ts/revision.htm"
ZONE = "America/New_York"


def publication_dates(doc: str):
    # Release 10 includes seasonal-factor revisions (which do not enter NSA)
    # and notices of corrections. In the early archive use BLS's explicit
    # release-date table to distinguish CPI announcements from corrections.
    assert RELEASES in doc and BLS_HIST in doc
    section = doc.split("Release Dates:\n----------", 1)[1]
    text_dates = re.findall(r"(?m)^\d{4}-\d{2}-\d{2}$", section)
    dates = pd.Series(pd.to_datetime(text_dates))
    dates = dates[(dates.dt.year >= 1999) & (dates.dt.date <= CUTOFF.date())]
    assert dates.is_monotonic_increasing and dates.is_unique
    historical = doc.split("## Release dates for the Consumer Price Index,")[1]
    primary = {}
    for year, contents in re.findall(r"(?m)^\| (\d{4}) \| (.+) \|$", historical):
        if int(year) < dates.min().year - 1:
            continue
        for month, cell in enumerate(contents.split(" | "), 1):
            d = pd.Timestamp(cell if "," in cell else cell + ", " + year)
            if d >= dates.min():
                primary[pd.Period(f"{year}-{month:02d}", freq="M")] = d
    assert set(primary.values()) <= set(dates)
    periods = dates.dt.to_period("M") - 1
    # Subsequent duplicate dates are January seasonal-factor updates followed
    # by the full January release. Use the actual latter release.
    rows = []
    for ref, candidates in dates.groupby(periods):
        if ref not in primary and len(candidates) > 1:
            assert ref.month == 1 and len(candidates) == 2
        rows.append(
            (
                ref,
                primary.get(ref, candidates.iloc[-1]),
                len(candidates),
                "BLS_history+ALFRED" if ref in primary else "ALFRED",
            )
        )
    events = pd.DataFrame(rows, columns=["month", "release", "n_release_dates", "calendar_source"])
    return events, dates[~dates.isin(events.release)]


def correction_interval(note, extra):
    """Use the contemporary source for the affected window, matched to ALFRED."""
    text = note.split(REVISION_NOTE, 1)[1]
    s = re.search(r"On (\w+)\. (\d+), (\d{4}), .*?revising the (\w+ \d{4})-(\w+ \d{4})", text)
    assert s
    day = pd.Timestamp(datetime.strptime(s[1][:3] + " " + s[2] + " " + s[3], "%b %d %Y"))
    assert day in set(extra)
    return pd.Period(s[4], freq="M"), pd.Period(s[5], freq="M"), day


def correction_urls(root):
    events, extra = publication_dates((root / "exa_cpi_calendar").read_text())
    first, last, _day = correction_interval((root / "exa_main").read_text(), extra)
    dates = events[events.month.between(first, last)]
    return {e.month: BLS_NEWS + e.release.strftime("%m%d%Y") + ".txt" for e in dates.itertuples()}


def raw_levels(text):
    # BLS CUUR0000SA0, not seasonally adjusted, unrounded rates from indices.
    assert INDEX_URL in text and "Not Seasonally Adjusted" in text
    values = {}
    rows = re.findall(r"(?m)^\| (\d{4}) \| (.+) \|$", text)
    for year, line in rows:
        if int(year) < 1997:
            continue
        for m, field in enumerate(line.split(" | ")[:12], 1):
            k = pd.Period(f"{year}-{m:02d}", freq="M")
            if k >= pd.Period(CUTOFF.date(), freq="M"):
                continue
            values[k] = float(field) if field and field != "-(X)" else float("nan")
    assert values
    return pd.Series(values).sort_index()


def jan_duplicates(root):
    dates, _ = publication_dates((root / "exa_cpi_calendar").read_text())
    # For recent ambiguous releases not covered by the public historical
    # timestamp list, verify in the named BLS release itself.
    last_observed = pd.to_datetime(pd.read_csv(root / "cpi_history").release_datetime).max()
    recent = dates[(dates.n_release_dates > 1) & (dates.release > last_observed)]
    return {
        r.month: "https://www.bls.gov/news.release/archives/cpi_"
        + r.release.strftime("%m%d%Y")
        + ".htm"
        for r in recent.itertuples()
    }


def rebuild(root):
    text = (root / "exa_cpi_calendar").read_text()
    dates, extra = publication_dates(text)
    note = (root / "exa_main").read_text()
    current = raw_levels(note)
    original = current.copy()
    _first, last, correction = correction_interval(note, extra)
    restored = correction_urls(root)
    releases = (root / "exa_cpi_releases").read_text()
    for m, url in restored.items():
        content = " ".join(releases.split("URL: " + url, 1)[1].split("URL: ", 1)[0].split())
        assert m.strftime("%B %Y").upper() in content and "8:30 A.M." in content
        value = re.search(r"CPI-U\).*?before seasonal adjustment, to a level of ([\d.]+)", content)
        original.loc[m] = float(value[1])
        assert original.loc[m] != current.loc[m]
    # Independent cross-check of all dates covered by the public clock series.
    # It misses at least one early observation. Never use it to create a date.
    checks = pd.to_datetime(pd.read_csv(root / "cpi_history").release_datetime)
    assert set(checks.dt.normalize()) <= set(dates.release)
    assert set(checks.dt.strftime("%H:%M")) == {"08:30"}
    recent = (root / "exa_january").read_text()
    for month, url in jan_duplicates(root).items():
        header = " ".join(recent.split("URL: " + url, 1)[1].split("URL: ", 1)[0].upper().split())
        assert month.strftime("%B %Y").upper() in header and "8:30" in header
    # Last official BLS schedule for this frozen run.
    calendar_text = (root / "exa_bls").read_text()
    assert BLS in calendar_text
    for row in dates.tail(2).itertuples():
        daystr = row.release.strftime("%b. %d, %Y").replace(" 0", " ")
        assert f"| {row.month.strftime('%B %Y')} | {daystr} | 08:30 AM |" in calendar_text
    dates = dates[dates.month >= pd.Period("1999-01")].copy()
    assert set(dates.month) == set(current[current.index >= dates.month.min()].dropna().index)
    rows = []
    # Apply a publicly documented correction only *after* its publication.
    # It is a new information event for the last reported month, not a new month.
    timeline = [(r.release, r.month, r.calendar_source) for r in dates.itertuples()]
    timeline.append((correction, last, "ALFRED+correction_notice"))
    for release, month, source in sorted(timeline):
        series = original if release < correction else current
        value = 100 * (series[month] / series[month - 12] - series[month - 6] / series[month - 18])
        status = "NSA_final_on_issue"
        if release == correction:
            status = "correction_applied_at_day_end"
            timing = pd.Timedelta(hours=23, minutes=59, seconds=59)
        else:
            status = "BLS_archive_first_print" if month in restored else status
            if pd.isna(value):
                status = "missing_CPI_lag"
            timing = pd.Timedelta(hours=8, minutes=30)
        available = (release + timing).tz_localize(ZONE).tz_convert("UTC")
        rows.append(
            {
                "reference": month.start_time.date(),
                "release": release.date(),
                "available_utc": available.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "value": value,
                "source": "BLS NSA CPI-U / ALFRED 10",
                "status": status,
                "calendar_source": source,
            }
        )
    events = pd.DataFrame(rows)
    assert events.release.is_unique
    return events


def latest_cli_dates(root):
    """Date precision for the last eligible US and total OECD observations."""
    rows = []
    for area, suffix in [("USA", "us"), ("OECD", "oecd")]:
        url = f"https://fred.stlouisfed.org/series/{area}LOLITOAASTSAM"
        text = (root / f"exa_cli_{suffix}").read_text().split("URL: " + url, 1)[1]
        stamp = re.search(r"Updated: (\w+ \d+, \d{4} \d+:\d+ [AP]M) C[DS]T", text)[1]
        published = pd.Timestamp(stamp, tz="America/Chicago")
        matches = re.findall(r"(?m)^\| (\w+ \d{4}): \| ([0-9.]+) \|", text)
        levels = {pd.Period(month, freq="M"): float(x) for month, x in matches}
        month = max(levels)
        assert month + 1 == pd.Period(published.date(), freq="M")
        assert published <= CUTOFF
        rows.append(
            {
                "area": area,
                "reference": month.start_time.date(),
                "publisher_update": published.isoformat(),
                "source_url": url,
                "delta_3m": round(levels[month] - levels[month - 3], 5),
            }
        )
    return pd.DataFrame(rows)


def cli():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--list", choices=["exceptions", "january"])
    p.add_argument("--output", type=Path)
    p.add_argument("--cli-dates", type=Path)
    args = p.parse_args()
    if args.cli_dates:
        latest_cli_dates(args.root).to_csv(args.cli_dates, index=False)
    if args.list:
        links = correction_urls if args.list == "exceptions" else jan_duplicates
        print(json.dumps(list(links(args.root).values())))
    else:
        frame = rebuild(args.root)
        if args.output:
            frame.to_csv(args.output, index=False, float_format="%.15g")
        print(frame.groupby("status").size())
        print(frame.tail(3).to_string(index=False))


if __name__ == "__main__":
    cli()
