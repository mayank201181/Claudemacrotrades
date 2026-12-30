"""Early BoE USD repo calendars. Differentiate a term notice from an allocation."""
from __future__ import annotations

from datetime import datetime, timedelta
import re
import subprocess

import QuantLib as ql

if __package__:
    from . import official as of
else:
    import official as of

DAY = of.DAY


def english(d):
    return datetime.strptime(d, '%d %B %Y').date()


def published(src):
    """Explicit earlier tables. Preserve published plans even when amended."""
    def read(key):
        b = subprocess.check_output(['pdftotext', '-layout', str(src.path(key)), '-'])
        return b.decode()

    for key, count in (('d2_0', 2), ('dollar_3', 6), ('dollar_1', 7),
                       ('dollar_2', 5), ('d2_4', 18)):
        body = read(key)
        release = english(re.search(r'\b\d{1,2} [A-Za-z]+ 200[89]\b', body)[0])
        pattern = (r'(\d{1,2} \w+) +(\d+) days +(\d{1,2} \w+) +(\d{1,2} \w+)'
                   r'\s*(\d{4})\*? +(\d{4})\*? +(\d{4})')
        entries = re.findall(pattern, body)
        assert len(entries) == count
        for a, term, s, m, y, w, z in entries:
            op, settle, due = (english(v + ' ' + year) for v, year in ((a, y), (s, w), (m, z)))
            assert release <= op <= settle and due == settle + timedelta(days=int(term))
            yield (op, settle, due), (release, key)

    body = of.txt(src.read('d2_19'))
    assert 'Published on 24 January 2014' in body
    day = r'(\d+ [A-Za-z]+ 2014)'
    entries = re.findall(day + r' (\d+) days ' + day + ' ' + day, body)
    assert len(entries) == 28
    for a, term, s, m in entries:
        op, settle, due = map(english, (a, s, m))
        assert due == settle + timedelta(days=int(term))
        yield (op, settle, due), (DAY('2014-01-24'), 'd2_19')

    # A few dates appear only in the contemporaneous text.
    for key, release, op, settle, due, phrase in (
        ('d2_27', '2008-09-26', '2008-09-26', '2008-09-26', '2008-10-03',
         'one week will take place today'),
        ('dollar_4', '2008-10-01', '2008-10-01', '2008-10-01', '2008-10-07',
         'maturity date of 7 October'),
        ('dollar_4', '2008-10-01', '2008-10-03', '2008-10-03', '2008-10-10',
         'maturing on 10 October'),
        ('dollar_0', '2008-10-13', '2008-10-14', '2008-10-14', '2008-10-17',
         'Tuesday 14 October for $30bn'),
        ('dollar_0', '2008-10-13', '2008-10-15', '2008-10-17', '2008-10-24',
         'maturity on Friday 24 October'),
        ('d2_13', '2010-12-21', '2010-12-22', '2010-12-23', '2011-01-06',
         'exceptionally as a 14 day operation')
    ):
        text = ' '.join(read(key).split())
        assert phrase in text and DAY(release).strftime('%-d %B %Y') in text
        yield (DAY(op), DAY(settle), DAY(due)), (DAY(release), key)


def audit(src, data):
    """Only match original terms when operation, settlement AND maturity agree."""
    actual = {(r[0].date(), r[2].date(), r[3].date())
              for r in data.itertuples(index=False, name=None)}
    dates = [{row[j] for row in actual} for j in range(3)]
    covered, revisions = {}, []
    for slot, (release, key) in published(src):
        if slot in actual:
            covered.setdefault(slot, (release, key))
            continue
        # Retain provisional legs without using them to identify actual allocations.
        for j, (stage, day) in enumerate(zip(('operation', 'settlement', 'maturity'), slot)):
            if day in dates[j] and any(old[0] == slot[0] and old[j] == day for old in actual):
                continue
            name = f'BoE USD repo provisional {stage}'
            note = f'Tender {slot[0]}. Stated value {slot[1]} and due {slot[2]}. Plan differs from results.'
            revisions.append(of.event(f'boe_prior_{key}_{slot[0]}_{stage}', 'repo_plan_change',
                                      'GBP', 0, day, release, 'by', name,
                                      of.links(src, ('boer', key)), note, unit='USD'))
    # The 18 Sep notice explicitly prescribes daily overnight offers.
    # Require matched same-day settlement and the very next joint banking day.
    text = subprocess.check_output(['pdftotext', '-layout', str(src.path('dollar_6')), '-'])
    assert 'offer to lend each day US dollar funds overnight' in ' '.join(text.decode().split())
    joint = ql.JointCalendar(of.CALS['GBP'], of.CALS['USD'])
    for slot in actual:
        op, settle, due = slot
        if (DAY('2008-09-18') <= op <= DAY('2008-11-07') and op == settle and
                joint.advance(ql.Date.from_date(op), 1, ql.Days).to_date() == due):
            covered[slot] = (DAY('2008-09-18'), 'dollar_6')
    return covered, revisions
