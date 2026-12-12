"""Refresh the embedded date-only browser calendars with python -m scripts.lag_calendars."""
import json
from datetime import date, timedelta
from pathlib import Path
from scripts.freshness import ISO, LOCAL, VENUE, _sessions

YEARS = range(2026, 2029)
BEGIN, END = '  // BEGIN SESSION DATA', '  // END SESSION DATA'


def render():
    venue = {**VENUE, 'BRENT': 'XCME', 'WTI': 'XCME', 'NATGAS': 'XCME'}
    ids = sorted(set('+'.join(venue.values()).split('+')) | ISO)
    # A toggle marks a weekday closure or a working weekend.
    lines = [BEGIN, f'  const firstYear = {min(YEARS)}, lastYear = {max(YEARS)};',
             '  const venues = ' + json.dumps(venue, sort_keys=True) + ';',
             '  const local = new Set(' + json.dumps(sorted(LOCAL)) + ');',
             '  const changes = {']
    for code in ids:
        exceptions = []
        for year in YEARS:
            sessions = _sessions(code, year)
            day = date(year, 1, 1)
            assert 190 < len(sessions) < 275, code
            while day.year == year:
                if (day.weekday() < 5) != (day in sessions):
                    exceptions.append(day.strftime('%y%m%d'))
                day += timedelta(days=1)
        lines.append(f"    {code}: '{' '.join(exceptions)}',")
    return '\n'.join(lines + ['  };', END])


if __name__ == '__main__':
    path = Path('site/lag.js')
    source = path.read_text()
    before, _, region = source.partition(BEGIN)
    assert END in region
    path.write_text(before + render() + region.partition(END)[2])
