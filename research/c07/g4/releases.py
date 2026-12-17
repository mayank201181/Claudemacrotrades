"""Reproduce seven linked, definition-specific public notices. See README for inputs."""
from calendar import monthrange
import csv
from datetime import date, datetime
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[3]
with (ROOT / 'countries/calendar.csv').open() as file:
    TZ = {r['country']: r['tz'] for r in csv.DictReader(file) if r['tz']}
OUT, DOC, LINK = [], {}, {}


def load(*names):
    for name in names:
        src = (Path(sys.argv[1]) / ('exa'+name+'.txt')).read_text()
        url, raw = src.split('\n', 1)
        assert url.startswith('URL: https://')
        LINK[name] = url[5:]
        DOC[name] = ' '.join(unicodedata.normalize('NFKC', raw).replace('*', '').split())
    return [DOC[n] for n in names]


def match(pattern, text):
    m = re.search(pattern, text)
    if not m:
        raise ValueError(pattern+' missing from '+text[:70])
    return m


def end(year, month):
    return date(year, month, monthrange(year, month)[1])


def english_period(label):
    t = datetime.strptime(label, '%B %Y')
    return end(t.year, t.month)


def add(key, issuer, measure, unit, current, old, *, revised=None, status='release', prior_status='release',
        revision=None, revision_status='revised', kind='released', time_link=None, note='', forecast=None):
    src, period, day, clock, value = current
    before, previous, prior_day, _, prior = old
    last, rev_day = revision if revision else (src, day)
    assert previous < period < day and previous < prior_day <= rev_day <= day
    source, site, cutoff, estimate = forecast or ('', '', '', None)
    OUT.append(dict(key=key, issuer=issuer, measure=measure, unit=unit, period=period, released=day, clock=clock,
                    tz=TZ[key.split('/')[0]], kind=kind, value=value, status=status, previous=previous, prior=prior,
                    prior_date=prior_day, prior_status=prior_status, revised=revised, revision_status=revision_status,
                    revision_date=rev_day if revised is not None else '', link=LINK[src], prior_link=LINK[before],
                    revision_link=LINK[last] if revised is not None else '', time_source=LINK[time_link or src],
                    note=note, forecast=estimate, forecast_source=site, cutoff=cutoff, forecast_link=LINK.get(source, '')))


def wage(name):
    text, = load(name)
    day = date(*map(int, match(r'(\d{4})\(令和\d+\)年(\d+)月(\d+)日', text).groups()))
    y, m, stage = match(r'毎月勤労統計調査 (\d{4})\(令和\d+\)年(\d+)月分結果(速報|確報)', text).groups()
    assert (stage == '確報') == (name == 'jpTiming') and '前年同月比を示す' in text
    value, sign = match(r'名目賃金\(一人平均\).{1,70}?\(1\) 就業形態計 ・現金給与総額〔規模5人以上〕 [\d,]+円\(([\d.]+)%([増減])\)', text).groups()
    return name, end(int(y), int(m)), day, '08:30', float(value)*(1 if sign == '増' else -1)


first, final, latest = map(wage, ['jpp', 'jpTiming', 'jp'])
assert first[1] == final[1] and first[2] < final[2] and '速報、確報共、原則8時30分' in DOC['jpTiming']
add('Japan/wages', 'MHLW', 'nominal cash earnings, all workers, 5+', '% y/y', latest, first,
    status='preliminary', prior_status='preliminary', revision_status='final', revised=final[-1],
    revision=(final[0], final[2]), kind='usual', time_link=final[0])


def sa(name, quarter, pattern):
    text, = load(name)
    assert 'The current account transactions are all seasonally adjusted and annualised' in text
    d, t = match(r'Release date: (\d+ \w+ \d{4}) embargo at (\d+:\d+)', text).groups()
    day = datetime.strptime(d, '%d %B %Y').date()
    assert ('Third' if quarter == 3 else 'Second') + ' quarter ' + str(day.year) in text
    return name, end(day.year, quarter*3), day, t, -float(match(pattern, text)[1])


latest = sa('za', 3, r'narrowed markedly to R([\d.]+) billion in the third quarter')
old = sa('zas', 2, r'to a deficit of R([\d.]+) billion in the second quarter')
add('South Africa/current_account', 'SARB', 'current account', 'ZAR bn SAAR', latest, old, kind='embargo',
    revised=-float(match(r'from a revised R([\d.]+) billion in the second quarter', DOC['za'])[1]))


def local_balance(text, period):
    table = text.split('Quarter | Current account balance | Goods balance')[1]
    return int(match(period.strftime(r'%b-%y')+r' \| (-?\d+) \|', table)[1])/1e9


def nz(name):
    text, = load(name)
    p, d, t = match(r'(?:in|for) the (\w+ \d{4}) quarter (\d+ \w+ \d{4}), (\d+:\d+)am New Zealand’s seasonally adjusted', text).groups()
    period = english_period(p)
    return name, period, datetime.strptime(d, '%d %B %Y').date(), t, local_balance(text, period)


old = nz('nzJun')
add('New Zealand/current_account', 'Stats NZ', 'current account', 'NZD bn SA', nz('nzn'), old,
    revised=local_balance(DOC['nzn'], old[1]), note='Separate basis from the USD row')


def permits(name):
    text, = load(name)
    p, t, d = match(r'Building permits, (\w+ \d{4}) Released at (\d+:\d+) a.m. Eastern time in The Daily, \w+, (\w+ \d+, \d{4})', text).groups()
    assert 'Seasonally adjusted' in text and p+'p' in text
    prev, value = match(r'millions of dollars % change Canada [\d,.]+ [\d,.]+ ([\d,.]+) ([\d,.]+)', text).groups()
    return (name, english_period(p), datetime.strptime(d, '%B %d, %Y').date(), t.zfill(5),
            float(value.replace(',', ''))), float(prev.replace(',', ''))


latest, prior = permits('Canada_building_permits')
old, _ = permits('caPdf')
assert old[1].strftime('%B %Y')+'r' in DOC[latest[0]]
add('Canada/building_permits', 'Statistics Canada', 'building permit value', 'CAD mn SA', latest, old,
    revised=prior, status='preliminary', prior_status='preliminary', note='Separate basis from OECD dwelling counts')


def construction(name):
    text, = load(name)
    day = date.fromisoformat(match(r'Published: ([\d-]+)', text)[1])
    value, period = match(r'Monthly construction output is estimated to have grown by ([\d.]+)% in (\w+ \d{4})', text).groups()
    return name, english_period(period), day, '07:00', float(value)


latest, old = construction('United_Kingdom_construction_output'), construction('ukSept')
assert latest[2].strftime('Released: %d %B %Y 7:00am') in load('onsTime')[0]
pattern = r'revised increase of ([\d.]+)% in '+old[1].strftime('%B %Y')
add('United Kingdom/construction_output', 'ONS', 'GB construction volume', '% m/m SA', latest, old,
    revised=float(match(pattern, DOC[latest[0]])[1]), time_link='onsTime', note='Separate basis from OECD y/y')


def cpi(name):
    text, = load(name)
    stamp = datetime.strptime(match(r'(\d+/\d+/\d+ \d+:\d+ [AP]M)', text)[1], '%m/%d/%Y %I:%M %p')
    p = english_period(match(r'CPI Inflation in (\w+ \d{4})', text)[1])
    return name, p, stamp.date(), stamp.strftime('%H:%M'), float(match(r'annual headline inflation to ([\d.]+)% \(yoy\)', text)[1])


poll, = load('idPoll')
latest = cpi('Indonesia_cpi_yoy')
assert 'Konsensus pasar yang dihimpun CNBC Indonesia' in poll and latest[1].strftime('%B %Y') in poll
published = datetime.strptime(match(r'CNBC Indonesia (\d+ \w+ \d{4} \d+:\d+)', poll)[1], '%d %B %Y %H:%M')
estimate = float(match(r'year on year/yoy\), inflasi diperkirakan mencapai ([\d,]+)%', poll)[1].replace(',', '.'))
add('Indonesia/cpi_yoy', 'Bank Indonesia / BPS', 'headline CPI', '% y/y', latest, cpi('idOct'),
    revised=float(match(r'than the ([\d.]+)% \(yoy\) recorded in the previous month', DOC[latest[0]])[1]),
    revision_status='restated', kind='BI posted', forecast=('idPoll', 'CNBC Indonesia poll', published.isoformat(timespec='minutes'), estimate))


def ppi(name):
    text, = load(name)
    day, month, year = match(r'(\d+) de (\w+) de (\d{4}) Página 1/', text).groups()
    release = date(int(year), {'noviembre': 11, 'diciembre': 12}[month], int(day))
    value, period, year = match(r'Aumentó ([\d.]+) % el INPP total en (\w+) de (\d{4}), a tasa anual', text).groups()
    assert 'INPP total, incluido petróleo' in text
    return name, end(int(year), {'octubre': 10, 'noviembre': 11}[period]), release, '06:00', float(value)


# SNIEG calendar default. The copy tabled in the Mexican Senate also prints the hour.
calendar, = load('MXcal')
schedule = (Path(sys.argv[1]) / 'exaMXschedule.txt').read_text()
assert 'Índice Nacional de Precios Productor. | Sí | Definitivas | Mensual' in calendar
assert '09/noviembre 09/diciembre' in calendar and 'información se difunde a las 06:00 a.m.' in schedule
add('Mexico/ppi', 'INEGI', 'total INPP including oil', '% y/y', ppi('MXrelease'), ppi('mxOct'),
    kind='usual', status='final', prior_status='final', time_link='MXcal', note='No revision in the notice')

writer = csv.DictWriter(sys.stdout, OUT[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(OUT)
