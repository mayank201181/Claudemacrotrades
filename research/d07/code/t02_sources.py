"""Reacquire D07 topic 2 from the public receipts. No links embedded in documents are followed."""
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
import time
from urllib.parse import urlsplit
from zipfile import ZipFile

import pandas as pd
import requests

import news
from sources import BASE, CACHE, CODE, END, NY, WORK, read_git

ROOT = WORK / 't02'
RECEIPTS = pd.read_csv(CODE / 't02_sources.csv', keep_default_na=False).set_index(
    'file', verify_integrity=True)
HOSTS = {'raw.githubusercontent.com', 'api.github.com', 'codeload.github.com',
         'query1.finance.yahoo.com', 'www.twse.com.tw'}
FJ = 'mh-archive-pipeline.tar.gz'
CALENDAR = pd.read_csv(CODE / 't02_calendar.csv', dtype=str, keep_default_na=False)
IDS = {n for row in CALENDAR.docs for n in row.split()}
LAST_RULE = '2026-25447'
KEYWORDS = (r'(?i)chip|semicon|huawei|zte\b|nvidia|SMIC\b|jinhua|YMTC|H200|China tech threat|'
            r'entity list|blacklist|export control|supercomput|loongson|ASML|Hynix|Inspur')


def normalized(key, data):
    """Only mutable envelopes may change. Freeze all fields used, including date-filtered prices."""
    if key.startswith('commit_'):
        row, = json.loads(data)
        return [row['sha'], row['commit']['message']]
    if key == 'twii.json':
        row, = json.loads(data)['chart']['result']
        meta = row['meta']
        assert meta['symbol'] == '^TWII' and meta['exchangeTimezoneName'] == 'Asia/Taipei'
        dates = pd.to_datetime(row['timestamp'], unit='s', utc=True).tz_convert('Asia/Taipei')
        return [(d.date().isoformat(), c) for d, c in
                zip(dates, row['indicators']['quote'][0]['close'], strict=True)
                if c is not None and d.date() <= END.date()]
    if key.startswith('tw20'):
        row = json.loads(data)
        assert row['stat'] == 'OK' and row['fields'][-1] == 'Closing Index'
        assert row['date'] == key[2:8] + '01' and 'TAIEX' in row['title']
        return [(v[0].replace('/', '-'), float(v[-1].replace(',', ''))) for v in row['data']
                if v[0].replace('/', '-') <= END.date().isoformat()]
    return None


def semantic_hash(key, data):
    record = normalized(key, data)
    return sha256(json.dumps(record, sort_keys=True).encode()).hexdigest() if record else ''


@lru_cache(maxsize=256)
def source(name):
    r = RECEIPTS.loc[name]
    path = ROOT / name
    if name == 'scanner.py':
        assert r.url == f'{BASE}:scripts/scanner/scanner.py'
        raw = read_git(BASE, 'scripts/scanner/scanner.py')
    elif name == 'wires.zip':
        assert r.url == news.URL and r.sha256 == news.PIN
        news.wires()
        return None
    else:
        url = urlsplit(r.url)
        assert url.hostname in HOSTS and url.scheme == 'https' and Path(name).name == name
        if not path.exists():
            ROOT.mkdir(parents=True, exist_ok=True)
            response = requests.get(r.url, timeout=150, allow_redirects=False,
                                    headers={'User-Agent': 'D07-public-research/1.0'})
            if response.status_code != 200:
                raise RuntimeError(f'{name} HTTP {response.status_code}')
            raw = response.content
            time.sleep(3.5 if name.startswith('tw20') else .5)
        else:
            raw = path.read_bytes()
    if sha256(raw).hexdigest() != r.sha256:
        assert r.field_sha256 and semantic_hash(name, raw) == r.field_sha256, name
    if name != 'scanner.py' and not path.exists():
        path.write_bytes(raw)
    return raw


def taiwan():
    """Event windows use the exchange calendar. The requested scanner has its own Yahoo tape."""
    script = source('scanner.py').decode()
    for s in ('def seasonal(label, s, today, k=20)', 'i = first_on_or_after(start)',
              '(dates[i] - start).days > 5', 'return 100 * math.log(closes[i + k] / closes[i])',
              '("TAIEX", "^TWII"'):
        assert s in script
    def panel(keys):
        pairs = [v for key in keys for v in normalized(key, source(key))]
        x = pd.Series([v for d, v in pairs], index=pd.to_datetime([d for d, v in pairs]),
                      dtype=float, name='TAIEX')
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index[-1] == END
        assert x.min() > 0
        return x
    scanner = panel(['twii.json'])
    twse = panel([m.strftime('tw%Y%m.json') for m in pd.date_range('2014-12-01', END, freq='MS')])
    check = 1e4 * (scanner / twse - 1).dropna().abs()
    assert len(check) == 2928 and check.max() < .001
    assert len(twse) == 2939 and abs(scanner.iat[-1] - twse.iat[-1]) < .01
    return twse, scanner


def register():
    rows = []
    for doc in sorted(IDS - {LAST_RULE}):
        text = source(doc + '.md').decode()
        assert 'Bureau of Industry and Security' in text[:2100]
        # The filed stamp in the official text is different from the issue and effective dates.
        mark = re.search(r'\[FR Doc\. (\S+) Filed (.+?)\]', text[-600:])
        assert mark and mark[1] == doc
        filed = datetime.strptime(mark[2], '%m-%d-%y; %I:%M %p')
        meta, = json.loads(source('commit_' + doc + '.json'))
        message = meta['commit']['message']
        issue = re.search(r'Text-as-of: (\d{4}-\d{2}-\d{2})', message)[1]
        origin = re.search(r'\nSource: (https://www.govinfo.gov/bulkdata/FR/[^\n]+)', message)[1]
        assert pd.Timestamp(filed).normalize() <= pd.Timestamp(issue) <= END
        rows.append(dict(document=doc, filed_et=filed.isoformat(timespec='minutes'),
                         issue_date=issue, title=text.splitlines()[0].lstrip('# '),
                         original_link_in_archive=origin, text_receipt=doc + '.md',
                         issue_receipt='commit_' + doc + '.json'))
    # This later document is available as an excerpt with GovInfo front matter. No time inferred.
    key = LAST_RULE + '.jsonl'
    raw = [json.loads(line) for line in source(key).splitlines()]
    item, = [a for a in raw if a['id'] == LAST_RULE + ':purpose_summary']
    j = item['source']
    assert 'backside power delivery' in item['context'] and 'December 15, 2026' in item['context']
    assert j['publication_date'] == '2026-12-15'
    rows.append(dict(document=LAST_RULE, filed_et='', issue_date=j['publication_date'],
                     title='Implementation of Certain Controls on Critical Quantum and Semiconductor Technologies',
                     original_link_in_archive=j['url'], text_receipt=key, issue_receipt=key))
    d = pd.DataFrame(rows).set_index('document', verify_integrity=True)
    d.to_csv(CODE / 't02_register.csv')
    return d


def fj_items():
    """Daily folders and clocks are Taipei local. Use the explicit offset, including the next date."""
    source(FJ)
    wanted = {t[2:] for line in CALENDAR.clock if line.startswith('FJ') for t in line.split()}
    rows = {}
    with tarfile.open(ROOT / FJ, 'r|gz') as tar:
        for part in tar:
            if not re.search(r'/data/archive/2026/(?:11|12)/2026-\d\d-\d\d\.json$', part.name):
                continue
            assert part.isfile() and part.size < 2_000_000
            for j in json.load(tar.extractfile(part)):
                if j['guid'] in wanted:
                    assert j['source'] == 'FinancialJuice'
                    mark = pd.Timestamp(j['published_at']).tz_convert(NY)
                    assert mark <= END.tz_localize(NY) + pd.Timedelta(hours=17)
                    assert re.search('chip|blacklist|entity list', j['headline'], re.I)
                    rows['FJ' + j['guid']] = mark.tz_localize(None)
    assert len(rows) == len(wanted)
    return rows


def timeline():
    """Audit the hand-coded selection against filing stamps, report days and successful votes."""
    reg, fj = register(), fj_items()
    source('wires.zip')
    w = news.headlines(KEYWORDS, start='2018-01-01')
    w = w.set_index(w.article_id.str[:12], verify_integrity=True)
    votes = pd.read_csv(BytesIO(source('rolls.csv')))
    study = pd.read_csv(BytesIO(source('semis.csv'))).set_index('event_id')
    announcements = json.loads(source('releases.json'))['scan']
    rows = []
    for row in CALENDAR.itertuples(index=False):
        date = pd.Timestamp(row.day)
        docs = reg.loc[row.docs.split()]
        rec = dict(row._asdict())
        if row.wire:
            story = w.loc[row.wire]
            assert abs((pd.Timestamp(story.publication_day) - date).days) <= 1
            rec.update(story_day=story.publication_day, provider=story.provider,
                       provenance=story.headline_semantics, article_id=story.article_id)
        if row.vote:
            chamber, bill, yeas, nays = row.vote.split()
            candidates = votes.loc[(votes.chamber == chamber) & (votes.bill_number == bill)
                                   & (votes.date == row.day) & (votes.yea_count == int(yeas))
                                   & (votes.nay_count == int(nays))
                                   & votes.vote_result.isin(['Passed', 'Bill Passed', 'Motion Agreed to'])]
            # On 27 July 2022 there were two affirmative Senate motions. One date only.
            assert len(candidates) == (2 if row.day == '2022-07-27' else 1)
            rec['vote_records'] = ' '.join(candidates.rollnumber.astype(str))
        if row.study:
            aux = study.loc[row.study]
            assert aux.date == row.day and aux.country == 'US'
        if row.day == '2025-05-13':
            assert any(i.get('date') == row.day and 'Rescission' in i.get('title', '')
                       and i['agency'] == 'BIS' for i in announcements)
        if len(docs):
            rec['filed_et'] = ' / '.join(docs.filed_et)
            rec['issue_dates'] = ' / '.join(docs.issue_date)
        if row.clock == 'FR':
            # The lead document is first in docs. Secondary items may have separate filing stamps.
            stamp = pd.Timestamp(docs.filed_et.iloc[0])
        elif row.clock.startswith('FJ'):
            stamps = [fj[t] for t in row.clock.split()]
            rec['news_times_et'] = ' / '.join(s.isoformat() for s in stamps)
            stamp = min(stamps)
        elif row.clock == 'Disclosure':
            assert aux.announce_tz == NY and aux.timing_known == 'yes'
            stamp = pd.Timestamp(row.day + ' ' + aux.announce_time)
            assert stamp.hour >= 16
        else:
            assert row.clock == 'Day' and (row.wire or row.vote or row.study)
            stamp = date  # Sentinel only. Day-level observations never get a printed release time.
        assert stamp.normalize() == date and date <= END
        rec['time_et'] = '' if row.clock == 'Day' else stamp.strftime('%H:%M:%S')
        rec['late_december'] = date.month == 12 and date.day >= 18
        rows.append(rec)
    ledger = pd.DataFrame(rows)
    assert ledger.day.is_unique and ledger.day.is_monotonic_increasing
    assert ledger.day.iloc[-1] == END.date().isoformat()
    ledger.to_csv(CODE / 't02_actions.csv', index=False)
    return ledger


def check_position_coverage():
    """Check the direct listed contract names, including years before the first policy date."""
    names = set()
    for year in range(2011, 2027):
        with ZipFile(CACHE / f'tff{year}.zip') as z:
            filename, = z.namelist()
            lines = z.read(filename).decode('latin1').splitlines()
            names.update(line.split(',')[0] for line in lines[1:])
    pattern = r'(?i)Taiwan|TAIEX|TWD\b|Korea|KRW\b|\bWON\b|KOSPI|SOX\b|semiconductor|PHLX'
    assert len(names) > 100 and not any(re.search(pattern, k) for k in names)
