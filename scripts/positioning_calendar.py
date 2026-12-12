"""Refresh the Positioning coverage check and holiday block with python -m scripts.positioning_calendar."""
import datetime as dt
from pathlib import Path
import re
from scripts.freshness import _sessions

YEARS = range(2026, 2028)
VENUES = 'XNYS XSIF XKRX XTAI XNSE XSES XHKG XSHG XASX XJPX XETR'.split()


def build():
    sql = Path('supabase/migrations/009_positioning.sql').read_text().split(') v(series_id', 1)[0]
    ids = re.findall(r"^  \('([^']+)'", sql, re.MULTILINE)
    assert ids and len(set(ids)) == len(ids)
    lines = [f'  const configured = {len(ids)};', '  const closures = {']
    for venue in VENUES:
        closed = []
        for year in YEARS:
            start = dt.date(year, 1, 1)
            sessions = _sessions(venue, year)
            assert 200 < len(sessions) < 270
            d = start
            while d.year == year:
                if d.weekday() < 5 and d not in sessions:
                    closed.append(d.strftime('%y%m%d'))
                d += dt.timedelta(days=1)
        lines.append(f"    {venue}: '{' '.join(closed)}',")
    lines.extend(['  };', f'  const years = [{min(YEARS)}, {max(YEARS)}];'])
    return '\n'.join(lines)


if __name__ == '__main__':
    path = Path('site/positioning.js')
    start, end = '  // python -m scripts.positioning_calendar\n', '  // end calendar'
    head, rest = path.read_text().split(start)
    _, tail = rest.split(end)
    path.write_text(head + start + build() + '\n' + end + tail)
