"""Audit Japan source clocks without consulting any outcome or changing any event.

Run after jp_sources.py. All event and press labels are already in jp_events.
This script checks six independent clock calibrations and shows which times
are policy reports, schedule wires, official feed times or simply unavailable.
"""
from datetime import datetime, timedelta, timezone
import re

from jp_sources import read, save, twitter_clock


JST = timezone(timedelta(hours=9))


def post_time(doc):
    return twitter_clock(doc['locator']).replace(tzinfo=None, microsecond=0)


def wire_time(doc):
    # Daily files can also carry late items from the previous evening.
    # Read the indexed line's own date, never reconstruct it from the URL.
    stamp = doc['locator'].split('|')[0]
    if len(stamp) == 8:
        stamp = doc['date'] + ' ' + stamp
    return datetime.fromisoformat(stamp) + timedelta(hours=1)


def calibrate(docs):
    reports = {}
    for r in read('calibration'):
        raw = docs[r['source_id']]
        check = docs[r['check_source']]
        assert r['file_date'] == raw['date']
        stamp = r['file_date'] + 'T'
        anchor = datetime.fromisoformat(stamp + r['file_anchor_time']) - timedelta(hours=7)
        report = datetime.fromisoformat(stamp + r['file_report_time']) - timedelta(hours=7)
        assert anchor.isoformat() == r['inferred_anchor_jst']
        assert report.isoformat() == r['inferred_report_jst']
        other = post_time(check) if r['check_source'].startswith('FL') else wire_time(check)
        assert other.isoformat() == r['check_jst']
        diff = int((anchor - other).total_seconds())
        assert diff == int(r['discrepancy_seconds'])
        assert abs(diff) < 90  # Audit the reported discrepancies, no sample selection.
        reports[r['source_id']] = report
    return reports


def main():
    docs = {d['source_id']: d for d in read('documents')}
    inferred = calibrate(docs)
    official = {}
    for post in docs['BOJ16']['locator'].split('|')[:-1]:
        stamp = twitter_clock(post).replace(tzinfo=None, microsecond=0)
        official[stamp.date().isoformat()] = stamp

    out = []
    for event in read('events'):
        date = event['date']
        keys = event['source_id'].split('|')
        key = keys[0]
        doc = docs[key]
        clock = None
        label = 'Date only'
        ref = ''
        if key == 'BOJ16':
            clock, label, ref = official[date], 'BoJ English account post', key
        elif key == 'CLOCK26' or key.startswith('RSS'):
            value = re.search(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+09:00', doc['locator'])[0]
            clock = datetime.fromisoformat(value).replace(tzinfo=None)
            label, ref = 'BoJ feed publication', key
        elif key in inferred:
            clock, label, ref = inferred[key], 'Sina wire with calibrated day', key
        elif key.startswith('FL') or 'FL210319' in keys:
            ref = key if key.startswith('FL') else 'FL210319'
            clock, label = post_time(docs[ref]), 'ForexLive post'
        else:
            same_day = [k for k in keys if k.startswith('DL') and docs[k]['date'] == date]
            if same_day:
                ref = same_day[0]
                clock, label = wire_time(docs[ref]), 'China financial wire'
                if date in {'2022-12-20', '2024-03-19', '2024-06-14', '2024-07-31'}:
                    label += ' on policy'
        if clock:
            assert clock.date().isoformat() == date
        policy, policy_source = '', ''
        if date == '2025-06-17':
            policy_source = 'CA250617'
            ts = docs[policy_source]['locator'].split('|')[0]
            policy = (datetime.fromisoformat(ts) + timedelta(hours=9)).time().isoformat()
        if date == '2026-06-16':
            policy_source = 'CNP26'
            ts = int(docs[policy_source]['locator'].split('|')[0])
            policy = datetime.fromtimestamp(ts, JST).time().isoformat()
        out.append(dict(event_id=event['event_id'], date_jst=date, kind=event['kind'],
                        timing=event['timing'], clock_jst=clock.time().isoformat() if clock else '',
                        clock_type=label, clock_source=ref, policy_report_jst=policy,
                        policy_report_source=policy_source))
    save('clocks', out)
    for r in read('exclusions'):
        assert all(k in docs for k in r['source_id'].split('|'))
    print(len(out), 'date records checked,', len(inferred), 'independent clock cross-checks.')


if __name__ == '__main__':
    main()
