"""D08 §4. Check public laws, Senate votes, BIS filing times and the live House alert.

The earlier D07 t02_calendar informed manual selection. All legal dates are re-read here.
Only dated, pinned public archive files are used. No external code or document links run.
"""
from datetime import datetime, timezone
from hashlib import file_digest
import json
from pathlib import Path
import re
import tarfile

from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import pandas as pd
import requests

from sources import CODE, END, NY, WORK, verify

HERE = WORK / 't04'
ACTS = '05cf57fbc7ce1e82cbe0f4f2f84d9d4e1eb8a352'
REG = '849aa664b19815e3d7c23363cd3b3f8e39c3a93b'
HOSTS = {'raw.githubusercontent.com', 'codeload.github.com'}
SOURCES = pd.read_csv(CODE / 't04_sources.csv').set_index('file', verify_integrity=True)
TAPE = {
    '9853859': 'Remote access restrictions',
    '9864964': 'Megaspeed listing report',
    '9893134': 'Quantum and chip controls',
    '9901111': 'Megaspeed Indonesia report',
    '9903319': 'Vote expected',
    '9903432': 'Passage pending',
    '9903674': 'Passage expected',
    '9903689': 'House approval reported',
}
# Manual selection is by subject and direction. Bundle actions in the same package.
# A product or access rule takes precedence over a simultaneous list change.
RULES = {
    '2019-10778': 'Wideband microwave transistors',
    '2020-07241 2020-07240': 'Military end use and civil exception',
    '2020-10856': 'Huawei foreign direct product rule',
    '2020-18213': 'Huawei affiliates and foreign chips',
    '2020-18334': 'EUV design software',
    '2020-28101': 'Hong Kong treatment including microprocessors',
    '2022-17125': 'Gate-all-around design tools and substrates',
    '2022-21658': 'Advanced computing and chip equipment',
    '2023-00888': 'Macau extension',
    '2023-23055 2023-23049 2023-23048': 'Advanced chips, equipment and Biren',
    '2024-19633': 'Chip and quantum controls',
    '2024-28270 2024-28267': 'High-bandwidth memory and tools',
    '2025-00636': 'AI diffusion framework as announced',
    '2025-00711 2025-00480 2025-00704': 'Foundry due diligence',
    '2025-16735': 'China fab waiver removal',
    '2026-23529': 'Remote access to compute',
}
LISTS = {
    '2018-16474': 'CETC units', '2018-23693': 'Fujian Jinhua',
    '2019-10616': 'Huawei listing', '2019-13245': 'Sugon and Haiguang',
    '2020-28031': 'SMIC', '2021-07400': 'Phytium and supercomputers',
    '2021-14656': 'Hangzhou Hualan', '2021-25808': 'New H3C',
    '2021-27406': 'Jingjia and AisinoChip', '2022-27151': 'YMTC and Cambricon',
    '2023-04558': 'Inspur and Loongson', '2023-07840': 'Avtex and suppliers',
    '2023-12726': 'Shanghai Supercomputing', '2023-22536': 'Integrated circuit diversion',
    '2023-25684': 'Si2 Microsystems', '2024-03969': 'Microelectronics diversion',
    '2024-07760': 'Chinese military suppliers and Biren alias',
    '2024-10485': 'CETC Chip Technology', '2024-25411': 'E-Chips and suppliers',
    '2025-05427 2025-05426': 'Inspur units and IC design suppliers',
    '2025-17893': 'Fudan Microelectronics', '2026-23999': 'Megaspeed',
}
# A hardening of export rules can mean a new control mandate, or raising
# the bar for removing an already-controlled customer. Neither is a GPU cap.
LAWS = {
    '115-232': ('Statute', 'ECRA §1758', 'shall establish appropriate controls'),
    '116-92': ('Statute', 'Huawei §1260I', 'LIMITATION ON REMOVAL OF HUAWEI'),
    '117-167': ('Adjacent', 'CHIPS grant guardrails', 'material expansion of semiconductor'),
    '117-263': ('Adjacent', 'ECRA US persons and procurement', '1753(a)(2)(F)'),
    '118-50': ('Outside Asia', 'Iran FDP extension', 'APPLICATION OF FOREIGN-DIRECT PRODUCT RULES TO IRAN'),
    '118-159': ('Adjacent', 'Huawei supplier procurement', 'PROCUREMENT OF COVERED SEMICONDUCTOR'),
    '119-34': ('Adjacent', 'Licence reporting', 'LICENSING TRANSPARENCY'),
}
LEXICON = ('semiconductor', 'microelectronic', 'integrated circuit', 'huawei',
           'foreign-direct product', 'foreign direct product', 'export control reform act',
           'export administration regulations', 'entity list', 'advanced computing',
           'microprocessor', 'dual-use items', '50 u.s.c. 48', 'export control classifica')
REVIEW = {
    '115-239': 'Tariff schedule',
    '115-254 115-272 116-6 116-93 117-58': 'Statutory references without a chip control',
    '116-260': 'Assessment of semiconductor and AI controls',
    '116-283': 'Incentives and technical edit to 50 USC 4816',
    '116-94 117-103 117-328 118-42 118-47 119-74 119-75': 'Appropriations or non-chip controls',
    '117-169': 'Solar credits', '117-173 118-105': 'Permitting',
    '117-336': 'Trade secret theft sanctions authority',
    '117-43 117-81 118-31 119-21': 'Procurement, research or industrial policy',
    '118-187': 'Source code sharing exemptions', '119-111': 'Russia and Iran sanctions',
    '119-37 119-83': 'Funding or eligibility screens',
}
NOTES = {k: reason for group, reason in REVIEW.items() for k in group.split()}


def fetch(key):
    r = SOURCES.loc[key]
    assert urlsplit(r.url).hostname in HOSTS and r.url.startswith('https://')
    assert Path(key).name == key
    HERE.mkdir(exist_ok=True)
    path, meta = HERE / key, HERE / (key + '.json')
    if not path.exists():
        with requests.get(r.url, timeout=360, stream=True, allow_redirects=False,
                          headers={'User-Agent': 'D08-public-research/1.0'}) as resp:
            if resp.status_code != 200:
                raise ValueError(f'{key} HTTP {resp.status_code}')
            part = path.with_suffix(path.suffix+'.part')
            with part.open('wb') as f:
                for chunk in resp.iter_content(2**20):
                    f.write(chunk)
            with part.open('rb') as f:
                assert file_digest(f, 'sha256').hexdigest() == r.sha256
            meta.write_text(json.dumps(dict(file=key, url=r.url, sha256=r.sha256,
                            fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
            part.replace(path)
    with path.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == r.sha256
    return path


def get_texts(file, pattern):
    """Never materialize a tar pathname on disk."""
    with tarfile.open(fetch(file), 'r|gz') as tar:
        for p in tar:
            m = re.search(pattern, p.name)
            if m and p.isfile():
                assert 0 < p.size < 50_000_000
                yield m[1], tar.extractfile(p).read().decode()


def wires():
    marks = {}
    for _, s in get_texts('tape.tar.gz', r'/data/archive/2026/(?:11|12)/(2026-\d\d-\d\d)\.json$'):
        for j in json.loads(s):
            key = j['guid']
            if key in TAPE:
                stamp = pd.Timestamp(j['published_at']).tz_convert(NY).tz_localize(None)
                assert j['source'] == 'FinancialJuice' and stamp <= END + pd.Timedelta(hours=17)
                if key == '9903689':
                    assert 'House approves' in j['headline'] and 'sends to' in j['headline']
                marks[key] = stamp
    assert set(marks) == set(TAPE)
    pd.DataFrame([dict(time_et=marks[k], source_id='FJ'+k, item=v)
                  for k, v in TAPE.items()]).to_csv(CODE / 't04_alerts.csv', index=False)
    return marks


def signs():
    """Use dated public posts only to bracket sessions, never as legal text."""
    times = {
        '2018-08-13 18:19:29': 'landed at Fort Drum',
        '2018-08-13 19:37:25': 'in Fort Drum',
        '2018-08-13 22:36:15': 'sign our new Defense Bill',
        '2019-12-21 01:19:22': 'Signing Ceremony for the National Defense Authorization Act',
    }
    found = {}
    for post in json.loads(fetch('tweets.json').read_text()):
        d = post['date']
        if d in times and times[d] in post['text']:
            found[d] = pd.Timestamp(d, tz='UTC').tz_convert(NY).tz_localize(None)
    assert set(found) == set(times)
    return list(map(found.get, times))


def votes():
    senate = ET.parse(fetch('s181.xml')).getroot()
    assert senate.findtext('vote_result_text') == 'Conference Report Agreed to (87-10)'
    assert senate.findtext('document/document_name') == 'H.R. 5515'
    start = pd.Timestamp(datetime.strptime(senate.findtext('vote_date'), '%B %d, %Y, %I:%M %p'))
    v = pd.read_csv(fetch('rolls.csv'))
    eligible = v[(v.chamber == 'Senate') & v.vote_result.eq('Conference Report Agreed to')]
    a, = eligible.loc[(eligible.congress == 115) & eligible.bill_number.eq('HR5515')
                      & eligible.yea_count.eq(87) & eligible.nay_count.eq(10), 'date']
    b, = eligible.loc[(eligible.congress == 116) & eligible.bill_number.eq('S1790')
                      & eligible.yea_count.eq(86) & eligible.nay_count.eq(8), 'date']
    assert start.normalize() == pd.Timestamp(a)
    return {'115-232': start, '116-92': pd.Timestamp(b) + pd.Timedelta(hours=10)}


def statutes():
    # Some clauses disappear from the flattened text. Check the actual enacted
    # restriction in the second GovInfo source, and separately read S1071 as enrolled.
    x = ' '.join(''.join(ET.parse(fetch('ndaa2020.xml')).getroot().itertext()).split())
    assert 'SEC. 1260I.' in x and 'may not remove Huawei Technologies' in x
    y = ET.parse(fetch('ndaa2026.xml')).getroot()
    assert y.attrib['bill-stage'] == 'Enrolled-Bill'
    assert any('Semiconductor technology' in ''.join(i.itertext()) and
               ''.join(i.itertext()).startswith('8521.') for i in y.iter('section'))
    arrival, venue, confirmed, live = signs()
    assert arrival < venue < confirmed < live
    recorded = votes()
    rows, screened, all_ids, valid = [], [], set(), []
    for pl, text in get_texts('laws.tar.gz', r'/public-laws/11[5-9]/pl-(\d+-\d+)\.md$'):
        all_ids.add(pl)
        m = re.search(r'Approved (\w+\.? \d+, 20\d\d)\.', text[-800:])
        if not m:
            assert pl in {'119-101', '119-102'}
            m = re.search(r'\n(July \d+, 2026)\n', text[:1000])
        dt = pd.Timestamp(m[1])
        if dt < pd.Timestamp('2018-01-01') or dt > END:
            continue
        valid.append(dt)
        content = text.lower()
        hits = [word for word in LEXICON if word in content]
        if not hits:
            continue
        url = f'https://github.com/lexifina/united-states-congress-law/blob/{ACTS}/public-laws/{pl[:3]}/pl-{pl}.md'
        assert pl in LAWS or pl in NOTES, pl
        screened.append(dict(document=pl, approved=str(dt.date()), matched=' / '.join(hits),
                             decision=NOTES.get(pl) or ' · '.join(LAWS[pl][:2]), url=url))
        if pl not in LAWS:
            continue
        group, name, phrase = LAWS[pl]
        assert phrase in text
        source, stamp = 'Approval day, 10 ET assumption', dt + pd.Timedelta(hours=10)
        if pl == '115-232':
            source, stamp = 'Signed, Fort Drum proxy', venue
        if pl == '116-92':
            source, stamp = 'Signed, live ceremony proxy', live
        assert stamp.normalize() == dt and recorded.get(pl, dt) <= dt
        rows.append(dict(group=group, context=name, documents=pl, anchor_et=stamp,
                         clock=source, passage_et=recorded.get(pl, pd.NaT),
                         alternative_et=confirmed if pl == '115-232' else pd.NaT,
                         url=url))
    gaps = {f'{k}-{v}' for k in range(115,120)
            for v in range(1, max(int(i[4:]) for i in all_ids if i.startswith(str(k)))+1)} - all_ids
    assert gaps == {'115-141', '115-285', '115-439', '117-159', '118-53', '118-63', '119-60', '119-77'}
    assert len(rows) == len(LAWS) and len(all_ids) == 1556
    pd.DataFrame(screened).sort_values('approved').to_csv(CODE / 't04_laws.csv', index=False)
    return rows, (len(valid), len(screened), max(valid).date())


def regulations(tape):
    """Use the filing, when present, rather than the later printed issue."""
    packages = [('Rule', RULES), ('Listing', LISTS), ('Outside Asia rule', {
        '2023-03930': 'Iran foreign direct product rule',
        '2024-08622': 'Iran and Russia direct product expansion',
        '2024-16566': 'Iran law implementation',
    })]
    needed = {doc for _, book in packages for package in book for doc in package.split()}
    filed, seen, titles = {}, 0, {}
    for doc, text in get_texts('reg.tar.gz', r'/federal-register/(?:201[89]|202[0-6])/([\w-]+)\.md$'):
        if 'bureau of industry and security' not in text[:3000].lower():
            continue
        seen += 1
        if doc not in needed:
            continue
        m = re.search(r'\[FR Doc\. (\S+) Filed (.+?)\]', text[-600:])
        assert m and m[1] == doc and re.search('(?i)rule', text[:3000])
        if doc == '2022-17125':
            assert 'Section 1758' in text and 'semiconductor' in text.lower()
        if doc == '2024-16566':
            assert 'Public Law 118-50' in text and 'July 23, 2024' in text
        filed[doc] = pd.Timestamp(datetime.strptime(m[2], '%m-%d-%y; %I:%M %p'))
        titles[doc] = text.splitlines()[0].lstrip('# ')
    assert set(filed) == needed, needed - set(filed)
    extras = {'2026-23529': tape['9853859'], '2026-23999': tape['9864964'],
              '2023-23055': filed['2023-23048']}
    rows = []
    for group, book in packages:
        for package, name in book.items():
            lead = package.split()[0]
            url = f'https://github.com/lexifina/united-states-federal-register-law/blob/{REG}/federal-register/{lead[:4]}/{lead}.md'
            rows.append(dict(group=group, context=name, documents=package, anchor_et=filed[lead],
                             clock='BIS filing', file_title=titles[lead],
                             alternative_et=extras.get(lead, pd.NaT), url=url))
    dec = [json.loads(line) for line in fetch('december.jsonl').read_text().splitlines()]
    item, = [j for j in dec if j['id'] == '2026-25447:purpose_summary']
    assert 'backside power delivery' in item['context'] and item['source']['publication_date'] == '2026-12-15'
    rows.append(dict(group='Rule', context='Quantum and chip licensing', documents='2026-25447',
                     anchor_et=tape['9893134'], clock='FJ9893134, 15 Dec issue confirms',
                     url=SOURCES.at['december.jsonl', 'url']))
    rows.append(dict(group='Pending', context='House passage', documents='FJ9903689',
                     anchor_et=tape['9903689'], clock='House approval report',
                     url=SOURCES.at['tape.tar.gz', 'url']))
    return rows, seen


def timeline():
    verify()
    a, audit = statutes()
    b, count = regulations(wires())
    calendar = pd.DataFrame(a+b).sort_values('anchor_et').reset_index(drop=True)
    assert calendar.anchor_et.is_unique and calendar.anchor_et.iloc[-1].normalize() == END
    assert calendar.anchor_et.max() < END + pd.Timedelta(hours=17)
    calendar.to_csv(CODE / 't04_calendar.csv', index=False)
    return calendar, (*audit, count)


if __name__ == '__main__':
    d, evidence = timeline()
    print(d.groupby('group').size(), evidence)
