"""Validate the independently transcribed release evidence and assemble Japan CSVs.

This module never reads a price, yield or reaction table. Inputs are the dated
public non-price records jp_documents, jp_notices, jp_guidance and jp_buckets.
Run `python code/jp_sources.py` from research/c27, or from any other directory.
The --verify flag re-fetches pinned evidence and checks the named locator.
"""
import argparse
import csv
import datetime as dt
import re
import subprocess
import time
from http.client import IncompleteRead
from urllib.error import URLError
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

D = Path(__file__).resolve().parents[1] / 'inputs'
LAST = '2026-12-26'


def read(name):
    with (D / f'jp_{name}.csv').open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (D / f'jp_{name}.csv').open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def norm(text):
    return re.sub(r'\s+', ' ', text).strip().lower()


def twitter_clock(post_id):
    # Legacy Twitter post identifiers include server UTC in their high bits.
    ms = (int(post_id) >> 22) + 1288834974657
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=9)))


def verify(group):
    url, records = group
    assert urlparse(url).hostname in {'www.mof.go.jp', 'www.bis.org',
                                      'raw.githubusercontent.com', 'www.federalreserve.gov',
                                      'stooq.com', 'www.rba.gov.au', 'www.bankofengland.co.uk'}
    for attempt in range(3):
        try:
            with urlopen(url, timeout=45) as response:
                data = response.read()
            break
        except (IncompleteRead, URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 2:
                raise RuntimeError(f'Could not verify {url}') from exc
            time.sleep(2 ** attempt)
    if data.startswith(b'%PDF'):
        data = subprocess.check_output(['pdftotext', '-layout', '-', '-'], input=data)
    text = norm(data.decode('utf8', 'replace'))
    for doc in records:
        for token in doc['locator'].split('|'):
            assert token and norm(token) in text, (doc['source_id'], token)
        print('Verified', doc['source_id'])


def target_table(docs):
    rows = read('guidance')
    for i, row in enumerate(rows):
        assert row['source_id'] in docs
        assert row['decision_date'] < row['start_date']
        if i:
            assert rows[i-1]['after_tn'] == row['before_tn']
        assert Decimal(row['after_tn']) - Decimal(row['before_tn']) == Decimal(row['delta_tn'])
    return {r['period']: r for r in rows}


def release_table(docs, targets):
    out = []
    for record in read('notices'):
        date, period = record['date'], record['period']
        assert '2016-01-01' <= date <= LAST and dt.date.fromisoformat(date).weekday() <= 4
        assert record['kind'] in ('schedule', 'policy', 'midquarter', 'operation')
        assert record['change'] in ('cut', 'hike', 'flat', 'unknown', 'mixed')
        assert record['timing'] in ('pre_close', 'at_close', 'after_close', 'unknown')
        assert record['guidance'] in ('preannounced', 'new', 'unknown')
        assert record['expected'] in ('yes', 'no', 'unknown')
        assert record['mpm'] in ('yes', 'no', 'unknown')
        prior = record['prior_id']
        if record['expected'] != 'unknown':
            assert prior and docs[prior]['type'] == 'press'
        if prior and docs[prior]['date'] == date:
            # Same-day pre-release call and result both carry dated post IDs.
            result = docs[record['source_id'].split('|')[0]]
            assert prior.startswith('FL') and result['source_id'].startswith('FL')
            assert twitter_clock(docs[prior]['locator']) < twitter_clock(result['locator'])
        elif prior:
            assert docs[prior]['date'] < date
        for key in record['source_id'].split('|'):
            assert key in docs
        before, after = record['before_tn'], record['after_tn']
        if before and after:
            delta = Decimal(after) - Decimal(before)
            assert record['change'] == ('cut' if delta < 0 else 'hike' if delta > 0 else 'flat')
            if period in targets:
                assert delta == Decimal(targets[period]['delta_tn'])
        else:
            delta = ''
        cut = {'cut': 'yes', 'hike': 'no', 'flat': 'no'}.get(record['change'], 'unknown')
        first = docs[record['source_id'].split('|')[0]]
        out.append(dict(event_id='J' + date.replace('-', ''), date=date, timing=record['timing'],
                        kind=record['kind'], cut=cut, before_tn=before, after_tn=after,
                        expected=record['expected'], source_url=first['url'],
                        prior_url=docs[prior]['url'] if prior else '', period=period,
                        change=record['change'], delta_tn=delta, maturity=record['maturity'],
                        guidance=record['guidance'], source_id=record['source_id'],
                        prior_id=prior, notes=record['notes'], mpm=record['mpm']))
    assert len({r['date'] for r in out}) == len(out)
    out.sort(key=lambda r: r['date'])
    save('events', out)
    return out


def coverage(events, targets):
    periods = [f'{y}-{m:02d}' for y in range(2016, 2021) for m in range(1, 13)]
    periods += [f'{y}-Q{q}' for y in range(2021, 2027) for q in range(1, 5)] + ['2027-Q1']
    out = []
    # A quarterly release can have a split period, e.g., July then August-September 2024.
    for p in periods:
        rows = [e for e in events if e['period'] == p]
        initial = [r for r in rows if r['kind'] == 'schedule']
        updates = [r for r in rows if r['kind'] == 'midquarter']
        t = targets.get(p, {})
        label = ('dated schedule' if initial else 'guidance only' if t else
                 'revision only' if updates else 'no verified schedule')
        out.append(dict(period=p, status=label,
                        publication_dates='|'.join(e['date'] for e in initial),
                        source_ids='|'.join(e['source_id'] for e in initial),
                        revision_dates='|'.join(e['date'] for e in updates),
                        policy_or_offer_dates='|'.join(e['date'] for e in rows
                                                       if e['kind'] in ('policy', 'operation')),
                        announced_path_tn=t.get('after_tn', ''),
                        path_decision=t.get('decision_date', ''),
                        path_source=t.get('source_id', '')))
    assert len(out) == 85
    save('coverage', out)


def buckets(docs, events):
    fields = ('le1', 'gt1_le3', 'gt3_le5', 'gt5_le10', 'gt10_le25', 'gt25', 'linker')
    out = []
    for r in read('buckets'):
        assert r['source_id'] in docs
        assert any(e['date'] == r['date'] and e['period'] == r['period'] and
                   e['kind'] == 'schedule' for e in events)
        vals = {k: int(r[k]) if r[k] else None for k in fields}
        coupon = sum(vals[k] for k in fields[:-1])
        assert coupon == int(r['nominal_total_bn'])
        full = coupon + vals['linker'] if vals['linker'] is not None else ''
        if full:
            assert full == int(r['incl_linker_bn'])
        delta = {}
        for k in (*fields, 'nominal_total_bn', 'incl_linker_bn'):
            lag = out[-1][k] if out else ''
            delta[f'change_{k}'] = int(r[k]) - int(lag) if lag and r[k] else ''
        if delta['change_nominal_total_bn'] != '':
            assert sum(delta['change_' + k] for k in fields[:-1]) == delta['change_nominal_total_bn']
        out.append(dict(r, **delta))
    save('maturities', out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    rows = read('documents')
    docs = {d['source_id']: d for d in rows}
    assert len(docs) == len(rows)
    for doc in rows:
        assert doc['date'] <= LAST
        dt.date.fromisoformat(doc['date'])
        if doc['url'].startswith('https://raw.githubusercontent.com/'):
            assert re.search(r'/[a-f0-9]{40}/', doc['url']), doc['url']
        if doc['source_id'].startswith('FL'):
            assert twitter_clock(doc['locator']).date().isoformat() == doc['date']
    if args.verify:
        groups = {}
        for doc in rows:
            groups.setdefault(doc['url'], []).append(doc)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(verify, groups.items()))
    targets = target_table(docs)
    events = release_table(docs, targets)
    coverage(events, targets)
    buckets(docs, events)
    print(len(events), 'distinct release dates,', len(docs), 'documents, 85 requested slots.')


if __name__ == '__main__':
    main()
