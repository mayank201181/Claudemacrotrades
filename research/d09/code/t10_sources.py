"""Hand-coded adverse currency comments. Match the dated public records before applying price filters."""
import csv
from io import TextIOWrapper
import json
import re
import tarfile
from zipfile import ZipFile

import pandas as pd

from news import headlines
from sources import CACHE, CODE, END, HOSTS, fetch

# One communication per bank and report date. A weaker exchange rate explicitly
# adds price pressure, impedes policy or prompts a defence. Exclude descriptive
# FX moves, favourable depreciation, hypothetical risks alone, analyst opinions
# and generic promises of stability. This is a sourced sample, not a census.
COUNTRIES = dict(AU='Australia', NZ='NewZealand', CA='Canada', NO='Norway',
                 SE='Sweden', KR='Korea', ID='Indonesia')
STATEMENTS = {
    'AU': [
        ('2008-11-04', 'take longer', 'Depreciation delays return to inflation target'),
        ('2008-12-02', 'take longer', 'Depreciation delays return to inflation target'),
        ('2014-02-04', 'faster than anticipated pass-through', 'FX pass-through may explain upside inflation surprise')],
    'CA': [
        ('2019-01-09', 'upward pressure on inflation', 'Lower CAD adds inflation pressure')],
    'NZ': [
        ('2008-09-10', 'exchange rate depreciation and higher wage costs', 'Weaker currency keeps inflation elevated')],
    'NO': [
        ('2008-10-29', 'should the krone remain weak', 'Prolonged krone weakness risks high inflation'),
        ('2015-09-24', 'pushed up consumer price inflation', 'Weaker krone raised CPI'),
        ('2019-08-15', 'contribute to higher inflation', 'Krone weakness poses inflation risk'),
        ('2019-09-19', 'pulled up the policy rate path', 'Weaker krone lifts rate path'),
        ('2019-10-24', 'result in higher inflation', 'Weak krone could raise inflation'),
        ('2019-12-19', 'higher policy rate path', 'Weak krone implies higher rates'),
        ('2022-06-23', 'and a weaker krone', 'Concern over inflation upside from weaker krone'),
        ('2023-05-04', 'if the krone remains weaker', 'Sustained weakness could require higher rates'),
        ('2023-11-02', 'sustaining inflation', 'Depreciation sustains inflation'),
        ('2023-12-14', 'more challenging to bring down inflation', 'Krone complicates disinflation'),
        ('2024-01-25', 'restrain disinflation', 'Krone restrains disinflation'),
        ('2024-03-21', 'keeping inflation elevated', 'Krone keeps inflation elevated'),
        ('2024-05-03', 'keeping inflation elevated', 'Krone keeps inflation elevated'),
        ('2024-08-15', 'particularly concerned', 'Concern over inflation implications of krone'),
        ('2024-09-19', 'restrain further disinflation', 'Krone restrains disinflation'),
        ('2024-11-07', 'restrain further disinflation', 'Krone restrains disinflation')],
    'KR': [
        ('2008-10-09', 'depreciation of the korean won', 'Weaker won sustains high inflation'),
        ('2022-10-12', 'additional inflationary pressures', 'Stronger response to weaker won'),
        ('2023-10-19', 'higher global oil prices and exchange rates', 'FX and oil present inflation risk'),
        ('2024-11-28', 'upward pressure from a rising exchange rate', 'FX adds price pressure despite stable forecast')],
    'ID': [
        ('2009-02-04', 'avoid excessive forex market volatility', 'Rupiah stabilisation against excess volatility'),
        ('2009-03-04', 'safeguard the rupiah from excessive fluctuation', 'Pledge to protect rupiah'),
        ('2012-06-12', 'manage depreciation pressure', 'Encourage FX supply to resist depreciation'),
        ('2014-02-13', 'impact of rupiah depreciation', 'Cites inflation risk from weaker rupiah'),
        ('2015-04-14', 'rupiah depreciation effect', 'Monitor inflation risk from depreciation'),
        ('2018-05-30', 'policy rate response will be taken to stabilise', 'Front-loaded rates to stabilise rupiah'),
        ('2018-06-29', 'specifically the rupiah exchange rate stability', 'Stability rationale for tightening'),
        ('2018-09-27', 'to strengthen the rupiah stability', 'Domestic NDF and hike to strengthen stability'),
        ('2020-07-16', 'still fundamentally undervalued', 'Rupiah undervalued'),
        ('2022-10-20', 'primarily imported inflation', 'FX intervention to contain imported inflation'),
        ('2022-11-17', 'primarily imported inflation', 'FX intervention to contain imported inflation'),
        ('2022-12-22', 'to control imported inflation', 'Strengthen stabilisation to limit imported inflation'),
        ('2023-10-19', 'bolsters rupiah stabilisation policy', 'Rate decision guards against imported inflation'),
        ('2024-04-24', 'decision to raise the bi rate strengthens rupiah stability', 'Rate increase explicitly defends rupiah')]
}

# Use date delivered in the BIS text collection. Some archive uploads are later.
# These entries add dates, not duplicate comments at the same press conference.
SPEECHES = {
    'r081117c.pdf': ('SE', '2008-11-13', 'a weak krona provides higher imported inflation',
                     'Ingves warns of imported inflation despite limited export support'),
    'r160111b.htm': ('CA', '2016-01-07', 'impact of the lower canadian dollar',
                     'Poloz says weaker CAD distorts core inflation through import prices'),
    'r160209b.htm': ('CA', '2016-01-20', 'risk that a further rapid depreciation',
                     'Poloz warns of inflation and expectations risks from further weakness'),
    'r221007a.htm': ('CA', '2022-10-06', 'will offset some of this global improvement',
                     'Macklem says weaker CAD dilutes relief from global disinflation'),
    'r231127f.htm': ('NO', '2023-11-09', 'a weaker krone makes monetary policy trade-offs',
                     'Bache says weak krone complicates policy and sustains inflation'),
    'r250102a.htm': ('NO', '2024-12-19', 'has restrained the decline in inflation',
                     'Bache says earlier depreciation slowed disinflation'),
    'r250324d.htm': ('CA', '2025-03-20', 'the cost of imported machinery and equipment has risen',
                     'Macklem links weaker CAD to rising equipment costs for business')}


# Article id prefixes in the pinned public metadata. Use publication date,
# including weekends, without claiming intraday ordering.
WIRES = {
    '20be356a14': ('AU', '2022-10-23', 'only slightly to inflation', 'Small inflation effect of AUD drop'),
    '392fca575b': ('SE', '2023-03-07', 'wants stronger', 'Thedeen wants a stronger krona'),
    'bcd98d7c46': ('KR', '2020-03-19', 'joint verbal warning', 'Joint finance ministry and bank warning on KRW slide'),
    '6613e5a971': ('KR', '2022-10-15', 'guidance harder', 'Governor links weaker won to guidance difficulty'),
    '3bb9503de9': ('KR', '2024-06-26', 'downward pressure', 'Bank flags risk of further KRW falls'),
    '8475de29af': ('KR', '2026-01-02', 'misaligned', 'Governor sees misaligned won'),
    '1f11573118': ('KR', '2026-01-05', 'stabilise wobbly won', 'Joint minister and governor pledge'),
    '6141b6a81d': ('ID', '2018-04-25', 'increase forex hedging', 'Calls for FX hedging to stabilise IDR'),
    'bdacb48ea3': ('ID', '2026-01-14', 'defend depreciating rupiah', 'Continue intervention against IDR depreciation'),
    'c1bdee8706': ('ID', '2026-04-07', 'after the rupiah hits a record low', 'Bank reports intervention at record low'),
    '3bbe97cdf3': ('ID', '2026-04-22', 'intensify rupiah defence', 'Pledge to step up IDR defence'),
    '63f9786857': ('ID', '2026-05-05', 'safeguard rupiah', 'Bank promises response to fresh low'),
    '78b1a6212e': ('ID', '2026-05-07', 'in large amounts', 'Governor promises large interventions'),
    '0437c587a7': ('ID', '2026-05-12', 'to defend rupiah', 'Official promises targeted interventions'),
    '0a8c52e341': ('ID', '2026-06-03', 'support rupiah as currency falls', 'Pledge to support falling IDR')}
ASIA = {
    'hhk58x': ('NZ', '2026-10-15', '纽元贬值推升', 'Conway links weaker NZD to CPI pressure'),
    'hkyyoi': ('NZ', '2026-10-28', '输入型通胀', 'Breman cites imported inflation risk from depreciation'),
    'ev0vsg': ('NZ', '2026-11-10', '纽元持续贬值', 'Depreciation aggravates inflation'),
    '1k9wy8l': ('NZ', '2026-12-09', '纽元贬值是通胀压力', 'Silk cites weaker NZD as inflation pressure'),
    '16awhx4': ('NZ', '2026-12-21', '低汇率水平是个问题', 'Breman says low FX complicates disinflation'),
    'r5ocj3': ('SE', '2026-11-26', '克朗走弱', 'Jansson links weaker SEK to upside inflation risk'),
    '15tj2uo': ('ID', '2026-11-12', '印尼央行表示', 'Bank confirms multiple interventions at record low'),
    'q1bwf7': ('ID', '2026-11-18', '加强印尼盾', 'Bank links rate decision to strengthening IDR'),
    'p4acnf': ('ID', '2026-11-26', '纪录低点', 'Bank confirms intervention at record low'),
    'b5j67u': ('ID', '2026-12-16', '被低估', 'Bank describes rupiah as undervalued at hike')}


def acquire():
    HOSTS.update({'www.bis.org', 'codeload.github.com'})
    records = pd.read_csv(CODE / 't10_sources.csv')
    for r in records.itertuples():
        if r.file != 'wires.zip':
            fetch((r.file, r.url, r.sha256))


def remarks():
    rows = []
    def add(cc, date, reason, source, locator, stamp=''):
        rows.append(dict(cc=cc, event=pd.Timestamp(date), reason=reason, source=source,
                         locator=locator, published=stamp))

    raw = pd.read_csv(CACHE / 't10_statements.csv')
    for cc, group in STATEMENTS.items():
        for date, phrase, reason in group:
            country = COUNTRIES[cc]
            t = raw.loc[raw.country.eq(country) & raw.date.eq(date), 'text']
            assert len(t) == 1 and phrase in ' '.join(t.iloc[0].lower().split()), (cc,date,phrase)
            add(cc, date, reason, 't10_statements.csv', f'{country} {date}')

    found = set()
    csv.field_size_limit(10_000_000)
    with ZipFile(CACHE / 't10_speeches.zip') as z, z.open('speeches.csv') as stream:
        for row in csv.DictReader(TextIOWrapper(stream, encoding='utf-8')):
            key = row['url'].rsplit('/', 1)[-1]
            if key not in SPEECHES:
                continue
            cc, date, phrase, reason = SPEECHES[key]
            assert date == row['date'][:10] and phrase in ' '.join(row['text'].lower().split()), key
            add(cc, date, reason, 't10_speeches.zip', f'https://www.bis.org/review/{key}')
            found.add(key)
    assert found == set(SPEECHES)

    wires = headlines(r'(?i)rupiah|korea|BOK|swedish|australian dollar', start='2018-01-01')
    for key, (cc, date, phrase, reason) in WIRES.items():
        r, = wires[wires.article_id.str.startswith(key)].itertuples()
        assert str(r.publication_day)[:10] == date and phrase in r.headline.lower(), key
        add(cc, date, reason, 'wires.zip', f'{r.provider} {r.article_id} [{r.headline_semantics}]')

    found = set()
    with tarfile.open(CACHE / 't10_asia.tar.gz') as arc:
        for f in arc:
            if not re.search(r'/data/archive/2026-..-..\.json$', f.name):
                continue
            data = json.load(arc.extractfile(f))
            for item in data['items']:
                key = item['id']
                if key not in ASIA:
                    continue
                cc, date, phrase, reason = ASIA[key]
                stamp = pd.Timestamp(item['time'])
                # The 22 Dec NZ interview was reported on 21 Dec at 15:50 NY.
                clock = 'America/New_York' if cc == 'NZ' else 'Europe/Paris'
                d = stamp.tz_convert(clock)
                if cc == 'NZ' and d.hour >= 17:
                    d += pd.Timedelta(days=1)
                assert date == str(d.date()) and phrase in ' '.join(
                    item.get(k) or '' for k in ['title','summary','content']), key
                add(cc, date, reason, 't10_asia.tar.gz', f"{data['day']}.json#{key}", stamp.isoformat())
                found.add(key)
    assert found == set(ASIA)
    return pd.DataFrame(rows).sort_values(['cc','event'])
