"""Collect the public minutes dates, policy votes and contemporaneous regime.

Run from research/d12 with C12 ba4d863 fetched. One observation per public
release, grouping minutes of conference calls released together.
"""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html import unescape
from io import BytesIO
from pathlib import Path
import re
import subprocess

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
FED = "https://www.federalreserve.gov"
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
SCHEDULE = "/newsevents/2026-december.htm"
DECISION = "/newsevents/pressreleases/monetary20261209a.htm"


@lru_cache(maxsize=None)
def get(path):
    response = requests.get(FED + path, timeout=25, allow_redirects=False)
    assert not response.is_redirect
    response.raise_for_status()
    return " ".join(unescape(response.content.decode("utf-8", errors="replace")).split())


def dates(year):
    src = f"/monetarypolicy/fomchistorical{year}.htm" if year else "/monetarypolicy/fomccalendars.htm"
    page = get(src)
    records = []
    for match in re.finditer(r"\(Released ([a-zA-Z]+ \d{1,2}, ?\d{4})\)", page, re.I):
        section = page[match.start() - 130:match.end() + 95]
        link = re.search(r'href="(/(?:fomc/minutes/|monetarypolicy/fomc(?:minutes)?)(\d{8})\.htm)(?:#[^"]*)?"', section, re.I)
        if not link:
            continue
        release = pd.Timestamp(match.group(1))
        if pd.Timestamp('2004-01-01') <= release <= pd.Timestamp('2026-12-24'):
            records.append((release, pd.Timestamp(link.group(2)), src, link.group(1)))
    return records


def vote(path):
    # Restrict to formal voting lines. Multiple votes require explicit review.
    page = " ".join(re.sub(r'<[^>]+>', ' ', get(path)).split())
    lines = [page[x.end():x.end()+55].strip() for x in re.finditer(
        r"\b(?:Votes?|Voting) against this action\s*:\s*", page, re.I)]
    if path.endswith('20220504.htm'):
        # No "against" line. Confirm the full favourable vote and no dissent.
        s = get('/newsevents/pressreleases/monetary20220504a.htm')
        assert 'all participants agreed that it was appropriate to raise' in page
        assert 'Voting for the monetary policy action' in s and 'Voting against' not in s
        return False
    # In these releases the second vote covers a separate item or appended call.
    # The published vote on the focal meeting's directive comes first.
    multiple = ('20041110.htm', '20080130.htm', '20081029.htm', '20111213.htm')
    assert len(lines) == (2 if path.endswith(multiple) else 1), (path, lines)
    return not re.match(r'none\b', lines[0], re.I)


def clock(day):
    if day == pd.Timestamp('2026-12-30'):
        return '14:00', FED + SCHEDULE
    if day < pd.Timestamp('2019-01-01') and day != pd.Timestamp('2013-04-10'):
        return '', ''
    path = f"/newsevents/pressreleases/monetary{day:%Y%m%d}a.htm"
    s = get(path)
    assert "Minutes of the Federal Open Market Committee" in s, path
    if day == pd.Timestamp('2013-04-10'):
        assert 'For release at 9:00 a.m.' in s
        return '09:00', FED + path
    assert 'For release at 2:00 p.m.' in s, path
    return '14:00', FED + path


def clocks(frame):
    with ThreadPoolExecutor(3) as pool:
        frame[['confirmed_NY', 'clock_url']] = list(pool.map(clock, frame.release))


def build():
    with ThreadPoolExecutor(3) as pool:
        rows = [item for group in pool.map(dates, [*range(2003, 2021), None]) for item in group]
        frame = pd.DataFrame(sorted(set(rows)), columns=['release', 'meeting', 'calendar_url', 'vote_url'])
        print(len(frame), frame.groupby(frame.release.dt.year).size().to_dict(), flush=True)
        assert frame.release.is_unique
        frame['dissent'] = list(pool.map(vote, frame.vote_url))
    cal = " ".join(re.sub('<[^>]+>', ' ', get(SCHEDULE)).split())
    dec = " ".join(re.sub('<[^>]+>', ' ', get(DECISION)).split())
    assert re.search(r'2:00 p.m. FOMC Minutes Meeting of December 8-9 30\b', cal)
    assert "12-0 vote" in dec and "raise the target range" in dec
    frame.loc[len(frame)] = [pd.Timestamp('2026-12-30'), pd.Timestamp('2026-12-09'),
                             SCHEDULE, DECISION, False]
    frame['scheduled_only'] = frame.release.gt('2026-12-24')
    events = pd.read_csv(BytesIO(subprocess.check_output(
        ['git', 'show', C12+':research/c12/events.csv'])), low_memory=False)
    fed = events[(events.bank=='Fed') & (events.kind=='decision')].copy()
    fed['date'] = pd.to_datetime(fed.date)
    actions = fed.set_index('date').delivered_bp.to_dict()
    # March 15 was unscheduled. The vote and easing are in the linked FOMC minutes.
    assert 'to 0 to 1/4 percent' in get('/monetarypolicy/fomcminutes20200315.htm')
    actions[pd.Timestamp('2020-03-15')] = -100
    frame['action_bp'] = frame.meeting.map(actions)
    assert frame.action_bp.notna().all() and frame.dissent.notna().all() and len(frame) == 185
    frame['hiking'] = frame.action_bp.mask(frame.action_bp.eq(0)).ffill().gt(0)
    for col in ['calendar_url', 'vote_url']:
        frame[col] = FED + frame[col]
    clocks(frame)
    frame.to_csv(HERE/'t8_calendar.csv', index=False, date_format='%Y-%m-%d')
    print(frame.groupby(['scheduled_only', 'hiking', 'dissent']).size())


if __name__ == '__main__':
    build()
