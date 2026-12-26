"""Compare the site's and watchdog's expected report with every published CFTC release time."""
from datetime import date, datetime, time, timedelta, timezone
import calendar
import json
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path.cwd()))
from cftc_live.schedule import SEMIWEEKLY_FROM, expected_report, release_utc


def published():
    page = Path(__file__).with_name("sources.txt").read_text().split("*Delayed")[0]
    words = page[page.index("2026 Release Schedule"):].split()
    for token in words:
        if token in calendar.month_name:
            mm = list(calendar.month_name).index(token)
        elif re.fullmatch(r"\d{4}", token):
            yy = int(token)
        elif re.fullmatch(r"\d{2}\*?", token):
            d = date(yy, mm, int(token.rstrip("*")))
            yield datetime.combine(d, time(15, 30), ZoneInfo("America/New_York")).astimezone(timezone.utc)


def main():
    dates = sorted(published())
    expected = set(dates)
    first, last = dates[0].date(), date(dates[-1].year, 12, 31)
    start = first - timedelta(days=3)
    actual, cases = set(), []
    for i in range((last - start).days + 1):
        pos = start + timedelta(days=i)
        point = release_utc(pos)
        if point and point.date() <= last:
            actual.add(point)
    print("published release instants", len(dates), "computed", len(actual), "matched",len(expected & actual))
    print("missing (UTC)", sorted(d.isoformat() for d in expected - actual)[:8])
    print("early/unscheduled (UTC)", sorted(d.isoformat() for d in actual - expected)[:8])
    for j, t in enumerate(dates):
        offset = 3 if t.date() < SEMIWEEKLY_FROM else 5 if t.weekday() == 0 else 2
        position_day = (t.date() - timedelta(days=offset)).isoformat()
        if j:
            cases.append(((t - timedelta(milliseconds=1)).isoformat(), previous))
        cases.append((t.isoformat(), position_day))
        previous = position_day
    mismatch = sum(expected_report(datetime.fromisoformat(ts))[0] != expect for ts, expect in cases)
    probe = """const window = {};
    eval(require('fs').readFileSync('site/cftc.js', 'utf8'));
    const dates = JSON.parse(require('fs').readFileSync(0,'utf8'));
    console.log(dates.filter(([ts,day]) => window.MacroDeskCftc.freshness(day,new Date(ts)).exp !== day).length);"""
    js = subprocess.check_output(["node", "-e", probe], input=json.dumps(cases), text=True)
    print("checks each side of release", len(cases), "Python mismatches", mismatch, "JS mismatches", js.strip())
    print("switch", SEMIWEEKLY_FROM, "first due", release_utc(SEMIWEEKLY_FROM).isoformat())


if __name__ == "__main__":
    main()
