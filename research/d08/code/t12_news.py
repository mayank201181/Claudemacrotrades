"""D08 12 · Count dated FX intervention reports. A transaction need not be observable.

The codes below are manual readings of the matched public records. The archived
identifiers, date and evidence class are preserved without copying article text.
"""
import json
from pathlib import Path
import re
import tarfile

import pandas as pd

from news import headlines
from t12_inputs import HOME, CUTOFF, TIMEZONE, read

# A country-level report can be suggestive while still failing to name BI.
NAMED, COUNTRY, OMIT = 'BI active', 'Actor unclear', 'Excluded'
WIRE = {
    'dd34716f9': ('2025-07-31', NAMED, 'Active BI intervention as IDR fell'),
    'bbe47eb6c': ('2026-01-14', NAMED, 'BI in the USDIDR market'),
    '56f400bf1': ('2026-01-27', OMIT, 'Standing commitment'),
    '57a98db10': ('2026-04-01', OMIT, 'Reported USDIDR record of 17,000. No intervention indication'),
    '3b3805a7e': ('2026-04-07', NAMED, 'BI entered FX market'),
    'f9463577f': ('2026-04-22', OMIT, 'Pledge of further action'),
    '78b1a6212': ('2026-05-07', OMIT, 'Announcement of future action'),
    '0437c587a': ('2026-05-12', OMIT, 'Standing commitment'),
    'c7e0e8f20': ('2026-05-18', COUNTRY, 'Currency intervention reported. Actor and time ambiguous'),
    '1648620cc': ('2026-05-19', OMIT, 'Finance ministry bond market action'),
    'dbd559d5d': ('2026-05-29', COUNTRY, 'Country-level action. Separate Sina report published 30 May refers to Friday'),
    '8f2bed25c': ('2026-06-15', OMIT, 'Retrospective relief rally'),
}
CN = {
    '15vvrh8': ('2026-10-15', NAMED, 'BI official reports offshore and domestic intervention'),
    '10vhhs8': ('2026-10-16', NAMED, 'BI reports ongoing intervention. Could span the previous day'),
    '15tj2uo': ('2026-11-12', NAMED, 'Spot and offshore and domestic NDF action plus bonds'),
    'q1bwf7': ('2026-11-18', OMIT, 'Meeting pledge of future intervention'),
    'p4acnf': ('2026-11-26', NAMED, 'BI operating in FX market'),
}


def reports(receipts):
    ledger = []

    def add(values, source, file, key, status):
        d, rule, reason = values
        ledger.append(dict(date=d, rule=rule, reading=reason, source=source,
                           input=file, locator=key, status=status))

    # Search title metadata only. News is a coverage check, never a pre-event regressor.
    w = headlines(r'(?i)rupiah|bank indonesia|USD/?IDR|\bIDR\b|\bBI\b.{0,65}(?:interven|spot |dollars|forex|ndf|FX |stabili|market)|indonesia.{0,90}(?:central bank|cenbank|c\.bank|foreign.exchange|currenc|forex|FX |interven|dollars|ndf)|(?:interven|forex|currenc|FX |ndf).{0,65}indonesia',
                  start='2025-01-01')
    for key, v in WIRE.items():
        row, = list(w[w.article_id.str.startswith(key)].itertuples())
        assert str(row.publication_day)[:10] == v[0]
        if key == '57a98db10':
            assert 'record low of 17,000' in row.headline
        else:
            assert re.search('interven|in Market', row.headline, re.I)
        add(v, row.provider, 'wires.zip', row.article_id, row.headline_semantics)
    assert str(w.publication_day.max())[:10] == '2026-08-19'

    with tarfile.open(HOME / 'cn_archive.tar.gz') as t:
        cn, meeting = {}, {}
        days = 0
        for p in t:
            if not re.search(r'/data/archive/2026-..-..\.json$', p.name):
                continue
            rows = json.load(t.extractfile(p))
            assert Path(p.name).stem == rows['day']
            days += 1
            for item in rows['items']:
                if item['id'] in {'b5j67u', '2luf6h'}:
                    meeting[item['id']] = item
                if item['id'] in CN:
                    cn[item['id']] = item
        assert days == 90 and set(cn) == set(CN)
        for key, v in CN.items():
            row = cn[key]
            d = pd.Timestamp(row['time'])
            assert d <= CUTOFF and str(d.tz_convert(TIMEZONE).date()) == v[0]
            assert '干预' in ' '.join(row.get(k) or '' for k in ['title', 'summary', 'content'])
            add(v, 'Wallstreetcn' if row['source'] == '华尔街见闻' else 'Sina',
                'cn_archive.tar.gz', f'data/archive/{v[0]}.json#{key}', d.isoformat())
        assert '意外加息' in meeting['b5j67u']['title']
        assert '符合预期' in meeting['2luf6h']['summary']

    # Other public archive checks. The March statement is backward-looking.
    # The May 30 item describes the May 29 window and is not a second day.
    history = {}
    for f in receipts.file[receipts.file.str.startswith('sina_')]:
        day = None
        for line, s in enumerate((HOME / f).read_text(encoding='utf-8-sig').splitlines(), 1):
            if s.startswith('['):
                day = s[1:11]
            elif '干预' in s and re.search('印尼|印度尼西亚', s):
                history[day, line] = (f, s)
    assert '已加强外汇干预' in history['2026-03-17', 4721][1]
    add(('2026-03-17', OMIT, 'Past intervention intensified. No dated trade'),
        'Sina', 'sina_2026-03.txt', 'line 4721', 'China archive date')
    assert '周五' in history['2026-05-30', 307][1]

    jin = {}
    for file in receipts.file[receipts.file.str.startswith('news_')]:
        for item in read(file)['items']:
            if re.search(r'印尼|印度尼西亚', item['title']) and '干预' in item['title']:
                if pd.Timestamp(item['published_at']) <= CUTOFF:
                    jin[item['id']] = item
    assert 'jin10:20261126134048813800' in jin
    uid = 'jin10:20261216152228965800'
    assert '将优化' in jin[uid]['title'] and 'NDF' in jin[uid]['title']
    add(('2026-12-16', OMIT, 'Strategy update on spot and both NDF markets'),
        'Jin10', 'news_2026-12-16.json', uid, jin[uid]['published_at'])

    with tarfile.open(HOME / 'w_archive.tar.gz') as t:
        indexes = {}
        for p in t:
            if not re.search(r'/wire/2026-..-..\.jsonl$', p.name):
                continue
            for line, item in enumerate(map(json.loads, t.extractfile(p)), 1):
                if item['source'].startswith('Reuters') and 'rupiah' in item['title'].lower():
                    indexes[item['pub'][:10]] = (item['title'], line)
        assert 'bears tighten' in indexes['2026-11-26'][0] and indexes['2026-11-26'][1] == 148
        assert 'hikes rates again to defend rupiah' in indexes['2026-12-16'][0]

    d = pd.DataFrame(ledger).sort_values('date').reset_index(drop=True)
    assert d.date.is_unique
    d['date'] = pd.to_datetime(d.date)
    return d
