"""Reproduce seven linked, definition-specific public notices. See README for inputs."""
from calendar import monthrange
import csv
from datetime import date, datetime, timezone
from pathlib import Path
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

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


def posted(name, country):
    # Search receipt includes the ISO timestamp. The article identifies the event.
    stamp = datetime.fromisoformat(match(r'Published: (\S+Z) ', DOC[name])[1])
    return stamp.astimezone(ZoneInfo(TZ[country])).replace(tzinfo=None).isoformat(timespec='seconds')


def add(key, issuer, measure, unit, current, old, *, revised=None, status='release', prior_status='release',
        revision=None, revision_status='revised', kind='released', time_link=None, note='', forecast=None, also=None):
    src, period, day, clock, value = current
    before, previous, prior_day, _, prior = old
    last, rev_day = revision if revision else (src, day)
    assert previous < period < day and previous < prior_day <= rev_day <= day
    source, site, cutoff, estimate = forecast or ('', '', '', None)
    if forecast:
        assert cutoff < day.isoformat()+'T'+clock and source in LINK
    # Keep alternative units in separate columns. A growth forecast is not a dollar forecast.
    basis, actual = also or ('', None)
    OUT.append(dict(key=key, issuer=issuer, measure=measure, unit=unit, period=period, released=day, clock=clock,
                    tz=TZ[key.split('/')[0]], kind=kind, value=value, status=status, previous=previous, prior=prior,
                    prior_date=prior_day, prior_status=prior_status, revised=revised, revision_status=revision_status,
                    revision_date=rev_day if revised is not None else '', link=LINK[src], prior_link=LINK[before],
                    revision_link=LINK[last] if revised is not None else '', time_source=LINK[time_link or src],
                    note=note, forecast=estimate if not also else None, forecast_source=site, cutoff=cutoff,
                    forecast_link=LINK.get(source, ''), other_actual=actual, other_unit=basis,
                    other_forecast=estimate if also else None))


def wage(name):
    text, = load(name)
    day = date(*map(int, match(r'(\d{4})\(令和\d+\)年(\d+)月(\d+)日', text).groups()))
    y, m, stage = match(r'毎月勤労統計調査 (\d{4})\(令和\d+\)年(\d+)月分結果(速報|確報)', text).groups()
    assert (stage == '確報') == (name == 'jpTiming') and '前年同月比を示す' in text
    value, sign = match(r'名目賃金\(一人平均\).{1,70}?\(1\) 就業形態計 ・現金給与総額〔規模5人以上〕 [\d,]+円\(([\d.]+)%([増減])\)', text).groups()
    return name, end(int(y), int(m)), day, '08:30', float(value)*(1 if sign == '増' else -1)


first, final, latest = map(wage, ['jpp', 'jpTiming', 'jp'])
assert first[1] == final[1] and first[2] < final[2] and '速報、確報共、原則8時30分' in DOC['jpTiming']
preview, = load('jpPoll')
assert latest[2].strftime('%A, %-d %B %Y') in preview
focus = re.escape(latest[1].strftime('JN Labor Cash Earnings YoY (%b)'))
expected, prev = match(focus+r': consensus ([\d.]+)%, previous ([\d.]+)%', preview).groups()
assert float(prev) == first[-1] and 'nominal pay to rise '+expected+'% y/y after a revised '+str(final[-1])+'%' in preview
add('Japan/wages', 'MHLW', 'nominal cash earnings, all workers, 5+', '% y/y', latest, first,
    status='preliminary', prior_status='preliminary', revision_status='final', revised=final[-1],
    revision=(final[0], final[2]), kind='usual', time_link=final[0],
    forecast=('jpPoll', 'GGMA consensus', posted('jpPoll', 'Japan'), float(expected)))


def sa(name, quarter, pattern):
    text, = load(name)
    assert 'The current account transactions are all seasonally adjusted and annualised' in text
    d, t = match(r'Release date: (\d+ \w+ \d{4}) embargo at (\d+:\d+)', text).groups()
    day = datetime.strptime(d, '%d %B %Y').date()
    assert ('Third' if quarter == 3 else 'Second') + ' quarter ' + str(day.year) in text
    return name, end(day.year, quarter*3), day, t, -float(match(pattern, text)[1])


latest = sa('za', 3, r'narrowed markedly to R([\d.]+) billion in the third quarter')
old = sa('zas', 2, r'to a deficit of R([\d.]+) billion in the second quarter')
preview, = load('zaPoll')
assert 'third-quarter current account' in preview
stamp = posted('zaPoll', 'South Africa')
wire = match(r'(\w+ \d+, \d{4}, \d+:\d+ [AP]M) UTC', preview)[1]
local = datetime.strptime(wire, '%b %d, %Y, %I:%M %p').replace(tzinfo=timezone.utc).astimezone(ZoneInfo(TZ['South Africa']))
assert local.date() == latest[2] and local.strftime('%Y-%m-%dT%H:%M') == stamp[:16]
expected = -float(match(r'polled by Reuters forecast a current account deficit of ([\d.]+)% of GDP', preview)[1])
ratio = float(match(r'current account as a percentage of GDP was (-?[\d.]+)% in the third quarter', DOC['za'])[1])
add('South Africa/current_account', 'SARB', 'current account', 'ZAR bn SAAR', latest, old, kind='embargo',
    revised=-float(match(r'from a revised R([\d.]+) billion in the second quarter', DOC['za'])[1]),
    forecast=('zaPoll', 'Reuters poll via IUX24 (GDP vintage unverified)', stamp, expected), also=('% GDP', ratio))


def local_balance(text, period):
    table = text.split('Quarter | Current account balance | Goods balance')[1]
    return int(match(period.strftime(r'%b-%y')+r' \| (-?\d+) \|', table)[1])/1e9


def nz(name):
    text, = load(name)
    p, d, t = match(r'(?:in|for) the (\w+ \d{4}) quarter (\d+ \w+ \d{4}), (\d+:\d+)am New Zealand’s seasonally adjusted', text).groups()
    period = english_period(p)
    return name, period, datetime.strptime(d, '%d %B %Y').date(), t, local_balance(text, period)


old, latest = nz('nzJun'), nz('nzn')
preview, = load('nzPreview')
assert '| Prev Q2 | Q3 Exp |' in preview and '| ANZ | RBNZ |' in preview and latest[1].month == 9
label = match(r'Preview: NZ GDP and BoP – Q3 '+str(latest[1].year)+r' (\d+ \w+ \d{4})', preview)[1]
prior, forecast = match(r'Current account \(\$m, sa\) \| (-?[\d,]+) \| (-?[\d,]+) \|', preview).groups()
assert int(prior.replace(',', ''))/1000 == old[-1]
add('New Zealand/current_account', 'Stats NZ', 'current account', 'NZD bn SA', latest, old,
    revised=local_balance(DOC['nzn'], old[1]), note='Separate basis from the USD row',
    forecast=('nzPreview', 'ANZ forecast', datetime.strptime(label,'%d %B %Y').date().isoformat(),
              int(forecast.replace(',', ''))/1000))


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
preview, = load('caPreview')
label = match(r'Published: (\d{4}-\d\d-\d\d)', preview)[1]
assert label[:4] == str(latest[1].year) and latest[2].strftime('%B %d,') in preview
expected = float(match('Canada / Building permits, '+latest[1].strftime('%B')+r' \(m/m\) / .{1,55}?forecast: ([-\d.]+)%', preview)[1])
change = float(match(r'total value of building permits issued in Canada increased [^(]+\(\+([\d.]+)%\)', DOC[latest[0]])[1])
assert change == round(100 * (latest[-1] / prior - 1), 1)
add('Canada/building_permits', 'Statistics Canada', 'building permit value', 'CAD mn SA', latest, old,
    revised=prior, status='preliminary', prior_status='preliminary', note='Separate basis from OECD dwelling counts',
    forecast=('caPreview','FX.co calendar forecast',label,expected), also=('% m/m SA',change))


def construction(name):
    text, = load(name)
    day = date.fromisoformat(match(r'Published: ([\d-]+)', text)[1])
    value, period = match(r'Monthly construction output is estimated to have grown by ([\d.]+)% in (\w+ \d{4})', text).groups()
    return name, english_period(period), day, '07:00', float(value)


latest, old = construction('United_Kingdom_construction_output'), construction('ukSept')
assert latest[2].strftime('Released: %d %B %Y 7:00am') in load('onsTime')[0]
pattern = r'revised increase of ([\d.]+)% in '+old[1].strftime('%B %Y')
preview, = load('ukPreview')
assert latest[2].strftime('%A %d %B %Y') in preview and '07:00 UTC' in preview
expected, prev = match(r'Construction Output m/m \(Low\): forecast (-?[\d.]+)%, previous (-?[\d.]+)%', preview).groups()
assert float(prev) == old[-1]
add('United Kingdom/construction_output', 'ONS', 'GB construction volume', '% m/m SA', latest, old,
    revised=float(match(pattern, DOC[latest[0]])[1]), time_link='onsTime', note='Separate basis from OECD y/y',
    forecast=('ukPreview','FXNX calendar forecast',posted('ukPreview', 'United Kingdom'),float(expected)))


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
