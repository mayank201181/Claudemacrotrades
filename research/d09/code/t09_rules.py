"""Dated evidence for Indonesia's export rules. Calendar dates precede market rolling."""
import json
import pickletools
import tarfile

import pandas as pd

from news import headlines
from sources import CACHE, CODE, HOSTS, fetch, verify

# One row per change. No duplicate announcement for a later decree, amendment to
# scope in the same episode, lifting, or parallel sector headline.
BASKET = ('Nickel', 'Coal', 'Palm')
RULES = [
    ('Ore ban', '2014-01-11', '2014-01-12', ('Nickel',),
     'Reuters Jan 11 general ban, Jan 12 nickel under the new rule. Both weekend dates.'),
    ('Repatriation', '2019-01-10', '2019-01-10', BASKET,
     'PP 1/2019 signing and promulgation. Article 12 makes the latter effective. Domestic routing precursor.'),
    ('Nickel acceleration', '2019-09-02', '2020-01-01', ('Nickel',),
     '4dce1fe8e1 official announcement report. First day of stated month as start proxy. '
     '92cd5ee26c shows the market moving on Aug 30.'),
    ('Coal suspension', '2022-01-01', '2022-01-01', ('Coal',),
     'd896cec059 and 97151e08cf report a January ban already imposed. Both clocks coincide.'),
    ('Palm levy', '2022-03-17', '2022-03-18', ('Palm',),
     '33bd9bd769 levy replaces curbs. 7b30603823 first hike report as start proxy. '
     'Mixed change. The +60 overlaps the April ban.'),
    ('Palm ban', '2022-04-22', '2022-04-28', ('Palm',),
     'f3d24ff442 proposal, d5e7e4f633 explicit Apr 28 start, dc6bd5a9a4 wider scope. '
     'aff9882f3d and 81831387f2 flag the May reopening within the longer windows.'),
    ('Palm quota', '2022-12-30', '2023-01-01', ('Palm',),
     'f827519ae8 names Jan 1 for tighter exports.'),
    ('Retention', '2023-07-12', '2023-08-01', BASKET,
     'PP 36/2023 signed date as announcement proxy. Article 23 gives Aug 1.'),
    ('Longer retention', '2025-01-21', '2025-03-01', BASKET,
     'Kompas Jan 21 report of one-year retention. PP 8/2025 signed Feb 17, PBI 3/2025 Feb 28. '
     'First day of reported March as start proxy.'),
    ('State channel', '2026-05-20', '2026-06-01', BASKET,
     'a6afd07529 presidential plan, 41913f19c1 transition begins, 1c632a67a4 June 5 decree report. '
     '9c745a4c55, 5d1d373363 and f5d7c902e4 identify the sectors. 828396041a still anticipated a '
     'September soft launch in July. PP 21/2026 proceeds rules also change June 1 per ConvertCcy.'),
]

# Headline metadata, dated by publication day as supplied. Prefixes must be unique.
WIRE = {
    '92cd5ee26c': ('2019-08-30', 'ore ban'),
    '4dce1fe8e1': ('2019-09-02', 'january 2020'),
    'd896cec059': ('2022-01-01', 'january'),
    '97151e08cf': ('2022-01-01', 'suspends coal'),
    '33bd9bd769': ('2022-03-17', 'with levy'),
    '7b30603823': ('2022-03-18', 'hikes palm oil export levy'),
    'f3d24ff442': ('2022-04-22', 'ban palm oil exports'),
    'd5e7e4f633': ('2022-04-26', 'april 28'),
    'dc6bd5a9a4': ('2022-04-28', 'widens'),
    'aff9882f3d': ('2022-05-19', 'lift palm'),
    '81831387f2': ('2022-05-23', 'resume palm'),
    '3082e10b16': ('2022-12-21', 'june 2023'),
    'f827519ae8': ('2022-12-30', 'jan. 1'),
    'a6afd07529': ('2026-05-20', 'centralised'),
    '9c745a4c55': ('2026-05-20', 'centralise palm'),
    '5d1d373363': ('2026-05-21', 'state control'),
    '41913f19c1': ('2026-06-01', 'starts transition'),
    '1c632a67a4': ('2026-06-05', 'issues regulation'),
    'f5d7c902e4': ('2026-06-08', 'indonesia export rules'),
    '828396041a': ('2026-07-21', 'soft launch'),
}


def calendar():
    verify()
    HOSTS.add('codeload.github.com')
    for r in pd.read_csv(CODE / 't09_sources.csv').itertuples():
        if r.file != 'wires.zip':  # news.headlines verifies the shared release separately
            fetch((r.file, r.url, r.sha256))
    wires = headlines(r'(?i)indonesi|nickel|palm oil|bauxite|coal export', start='2019-01-01')
    citations = []
    for key, (day, text) in WIRE.items():
        item, = wires[wires.article_id.str.startswith(key)].itertuples()
        assert str(item.publication_day)[:10] == day and text in item.headline.lower(), key
        citations.append((day, key, f'wires.zip · {item.provider} · {item.headline_semantics}'))
    for day, offset, text in [('2014-01-11', 22077, 'Indonesia bans mineral ore exports'),
                              ('2014-01-12', 77979, 'Indonesia bans nickel')]:
        name = f"t09_{day.replace('-', '')}.pkl"
        # Read scalar strings in the raw archive without deserialising any Python objects.
        match = next(arg for _, arg, pos in pickletools.genops((CACHE / name).read_bytes())
                     if pos == offset)
        assert text in match
        citations.append((day, 'Reuters', f'{name} · string at byte {offset}'))
    for source, rule, day, date in [
        ('law', '1/2019', '2019-01-10', '10 Januari 2019'),
        ('law', '36/2023', '2023-07-12', '12 Juli 2023'),
        ('law', '8/2025', '2025-02-17', '17 Februari 2025'),
        ('bank', '3/2025', '2025-02-28', '28 Februari 2025'),
    ]:
        name = f't09_{source}.json'
        rec, = [r for r in json.loads((CACHE / name).read_text())
                if r['nomor'] + '/' + r['tahun'] == rule]
        assert rec['ditetapkan_tanggal'] == date and 'devisa hasil ekspor' in rec['judul'].lower()
        citations.append((day, ('PBI ' if source == 'bank' else 'PP ') + rule, name + ' · ditetapkan_tanggal'))
    for day, rule, name, text in [
        ('2019-01-10', 'PP 1/2019', 't09_2019.001_penutup.md', 'Diundangkan di Jakarta pada tanggal 10 Januari'),
        ('2019-01-10', 'Article 12', 't09_pp19.md', 'pada tanggal diundangkan'),
        ('2023-08-01', 'Article 23', 't09_pp23.md', 'I Agustus 2023'),
        ('2026-06-01', 'PP 21/2026', 't09_convert.json', 'on or after 1 June 2026'),
    ]:
        assert text in (CACHE / name).read_text()
        citations.append((day, rule, name))
    with (CACHE / 't09_indo.jsonl').open() as f:
        row = next(json.loads(line) for line in f if 'Maret 2025, Devisa Hasil Ekspor Wajib' in line)
    assert row['date'] == '21 Januari 2025' and 'Satu Tahun' in row['title']
    citations.append(('2025-01-21', 'Kompas', 't09_indo.jsonl · 21413441'))
    with tarfile.open(CACHE / 't10_asia.tar.gz') as arc:
        file = next(f for f in arc if f.name.endswith('/data/archive/2026-11-04.json'))
        news = next(a for a in json.load(arc.extractfile(file))['items'] if a['id'] == '1c13jnq')
        assert news['time'][:10] == '2026-11-04' and '印尼DSI将于1月1日起征收出口验证费' in news['title']
        citations.append(('2026-11-04', 'DSI fee', 't10_asia.tar.gz · 2026-11-04.json#1c13jnq'))
    rules = pd.DataFrame(RULES, columns=['context', 'announcement', 'start', 'commodity', 'evidence'])
    for col in ('announcement', 'start'):
        rules[col] = pd.to_datetime(rules[col])
    assert rules.context.is_unique and rules.announcement.le(rules.start).all()
    return rules, sorted(citations)
