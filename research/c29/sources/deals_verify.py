"""Validate the hand-coded ledger against the pinned public records.

Supply a cache path outside the repository. Requires requests and pdftotext.
No third-party code is run. This checks evidence anchors and dates. It cannot
establish that a bank drew a commitment or that a treasury desk traded spot.
"""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import gzip
import html
import json
from pathlib import Path
import re
import subprocess
import unicodedata
from time import sleep
from urllib.parse import urlparse

import requests

HERE = Path(__file__).resolve().parent
HOSTS = {'raw.githubusercontent.com', 'www.federalreserve.gov'}
NAME = 'deals_evidence.csv'


def read_csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def fetch(cache, url):
    target = urlparse(url)
    assert target.scheme == 'https' and target.netloc in HOSTS
    if target.netloc == 'raw.githubusercontent.com':
        assert re.fullmatch('[0-9a-f]{40}', target.path.split('/')[3])
    cache.mkdir(exist_ok=True, parents=True)
    path = cache / sha256(url.encode()).hexdigest()
    if not path.is_file():
        r = requests.get(url, timeout=120, allow_redirects=False)
        assert r.status_code == 200, (url, r.status_code)
        path.write_bytes(r.content)
        sleep(0.35)
    return path


def normalized(text):
    return ''.join(c for c in text.lower() if c.isalnum())


def date_in(text, day):
    day = date.fromisoformat(day)
    return any(normalized(day.strftime(fmt)) in text for fmt in (
        '%B %-d %Y', '%-d %B %Y', '%-dth %B %Y', '%d-%b-%y', '%-d-%b-%y', '%Y-%m-%d',
    ))


def verify_contract(r, path, metadata):
    filename = r['reference']
    assert r['announcement'] == metadata[filename]
    s = html.unescape(re.sub('<[^>]+>', ' ', path.read_text(errors='ignore')))
    content = normalized(s)
    assert date_in(content, r['agreement'])
    if r['finance']:
        assert date_in(content, r['finance'])
    if r['first_estimate']:
        assert date_in(content, r['first_estimate'])
    # Validate every share count, including treasury subtractions. Dollar
    # equivalents in linked releases may be stated as billions, not millions.
    rule = r['screen_basis']
    if not r['screen_source']:
        for v in re.findall(r'\b[\d,]+,\d{3}\b', rule):
            assert normalized(v) in content, (r['case'], v)
    direct = re.fullmatch(r'USD (\d+(?:\.\d+)?) × ([\d,]+) shares', rule)
    if direct:
        price, shares = Decimal(direct[1]), int(direct[2].replace(',', ''))
        assert re.search(r'\$\s*' + re.escape(direct[1]) + r'(?:\.0+|0+)?(?!\d)', s)
        assert round(price * shares / 1_000_000, 3) == Decimal(r['screen_usd_m'])


def verify(cache):
    csv.field_size_limit(40_000_000)
    records = list(read_csv(HERE / NAME))
    inputs = {u for row in records for key in row if key.endswith('source')
              for u in row[key].split('|') if u}
    paths = {url: fetch(cache, url) for url in sorted(inputs)}

    def file(suffix):
        return next(p for u, p in paths.items() if u.endswith(suffix))

    metadata = {r['filename']: r['date_announcement'] for r in read_csv(file('dma_corpus_metadata.csv'))}
    tech = list(read_csv(file('/deals.csv')))
    audit = list(read_csv(file('accuracy_audit.csv')))
    terms = json.loads(file('precedent-transactions.auto.json').read_bytes())['transactions']
    terms = {r['id']: r for r in terms if r['status'] == 'ok'}
    def tdnet(url):
        text = subprocess.check_output(['pdftotext', '-layout', str(paths[url]), '-']).decode()
        return normalized(unicodedata.normalize('NFKC', text))
    with gzip.open(file('subs.json.gz')) as f:
        submissions = json.load(f)
    changes = defaultdict(list)
    with file('universe.jsonl').open() as f:
        for item in map(json.loads, f):
            changes[str(item['cik'])].append(item)
    with file('sec_excerpts.jsonl').open() as f:
        steel = {e['id']: e for e in map(json.loads, f)}

    for r in records:
        key = r['case']
        day = r['endpoint']
        ref = r['reference']
        match = r['evidence']
        cik = r['cik']
        source = r['source']
        if '/contracts/' in source:
            verify_contract(r, paths[source], metadata)
        if source.endswith('deals.csv') or r['screen_source'].endswith('deals.csv'):
            candidates = [t for t in tech
                          if t['Date'] == datetime.strptime(r['announcement'], '%Y-%m-%d').strftime('%d-%b-%y')]
            if source.endswith('deals.csv'):
                candidates = [t for t in candidates if t['Target'] == ref.split(' | ')[1]]
            if key in {'mellanox', 'nxp'}:
                candidates = [t for t in candidates if t['Target'].lower().startswith(key)]
            elif key != 'stt':
                candidates = [t for t in candidates if t['EV_USD_m'] and
                              Decimal(t['EV_USD_m']) == Decimal(r['screen_usd_m'])]
            else:
                h10 = paths[r['screen_source']].read_text()
                sg = re.search('SINGAPORE(.*?)</tr>', h10, re.S)[1]
                fixing = Decimal(re.findall(r'>([ 0-9.]+)</td>', sg)[-1].strip())
                assert round(Decimal(6600) / fixing, 3) == Decimal(r['screen_usd_m'])
            assert len(candidates) == 1, (key, len(candidates))
            if match in {'press', 'notice', 'abandoned'}:
                assert date_in(normalized(str(candidates[0])), day), key
        if source.endswith('transactions.auto.json') or r['screen_source'].endswith('transactions.auto.json'):
            rec = terms[ref.split(' | ')[-1]]
            assert rec['announced'] == r['agreement'] and int(rec['target']['cik']) == int(cik)
            if source.endswith('transactions.auto.json'):
                assert Decimal(str(rec['equityValue'])) == Decimal(r['screen_usd_m'])
                if not r['announcement'] and r['announcement_source'] == source:
                    assert rec['filed'] == r['terms_by']

        def filed(item, filing):
            return any(x[0] == '8' and x[1] == filing and item in x[2].split(',')
                       for c in {cik, ref.split('..')[0]}
                       for x in submissions.get(c, [None] * 4 + [[]])[4])
        if r['finance_source'].endswith('subs.json.gz'):
            assert filed('1.01', r['finance_by']), key
        if r['terms_by'] > r['announcement'] and (
                '/contracts/' in source or r['announcement_source'].endswith('subs.json.gz')):
            assert filed('1.01', r['terms_by']), key
        if match == '2file':
            assert filed('2.01', day), key
        if '/sec-dataset/' in r['endpoint_source']:
            filings = json.loads(paths[r['endpoint_source']].read_bytes())
            assert int(cik) == filings['cik']
            assert any(f['date'] == day and {'2.01', '5.01'} <= set(f['items'])
                       for f in filings['events'])
            assert any(f['date'] == r['terms_by'] and '1.01' in f['items']
                       for f in filings['events'])
        elif match in {'501', '201', '102', '25', '15'}:
            if match == '15':
                assert any(o['resolved_on'] == day and o['resolved_form'].startswith('15-')
                           for o in changes[cik]), key
            else:
                expected = 'dereg:25-NSE' if match == '25' else f'item{match[0]}.{match[1:]}:8-K'
                assert any(expected + '@' + day in o['evidence'] for o in changes[cik]), key
        if match == 'audit':
            assert any(t['issuer_cik'] == cik and day in t['note'] for t in audit), key
        if match == 'steel':
            assert steel['S1']['accepted_et'][:10] == r['announcement']
            assert date_in(normalized(steel['S5']['excerpt']), day)
            assert date_in(normalized(steel['S6']['excerpt']), day)
            q3_url, fy_url = r['endpoint_source'].split('|')[1:]
            for pdf in [q3_url, fy_url]:
                s = tdnet(pdf)
                assert '取得対価にかかる為替リスクをヘッジするため為替予約を締結' in s
                assert '35102' in s
        if match == 'action':
            rec = next(t for t in json.loads(file('actions.json').read_bytes())['actions']
                       if t['action_type'] == 'MERGER' and 'Monsanto' in t['provenance']['source'])
            assert rec['dates']['effective_date'] == day and rec['dates']['announcement'] == r['announcement']
            assert any('item5.01:8-K@' + r['public_by'] in f['evidence'] for f in changes[cik])
        if key == 'ampere':
            text = tdnet(r['finance_source'])
            assert r['finance'] == '2025-04-10' and '契約締結日2025年4月10日' in text
            assert r['draw'] == day == '2025-11-25' and '借入実行日2025年11月25日' in text
            assert '2025年11月25日に本合意に基づく買収取引が完了' in text
            assert '総借入額65億米ドル' in text
        if key == 'aethon':
            text = tdnet(source)
            assert r['agreement'] == '2026-01-16' and '契約締結日2026年1月16日' in text
            assert 'aethonの全持分取得5200百万米ドル' in text
            assert day == '2026-07-14' and '米国時間7月14日付で完了' in tdnet(r['endpoint_source'])
        if key == 'abbrush':
            assert '買収を禁止' in tdnet(r['announcement_source'].split('|')[1])
        if match == 'fed':
            text = subprocess.check_output(['pdftotext', str(file('royal-bk-of-canada-3g-20151231.pdf')), '-'])
            assert 'november22015rbcconsummateditsmergerwithcnc' in normalized(text.decode())
    print(f'Checked {len(records)} offers against {len(inputs)} source files.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    verify(parser.parse_args().cache)
