"""Regenerate the reviewed statement pairs. See README for the public-text input format."""
import csv
from datetime import datetime, timedelta
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'countries'))
from decisions import FED, BOE, RBA, fed_rate, verify_move

# Anchor the clause to the steering instrument. The other facilities, dissents,
# forecasts and other percentages in a decision are not policy observations.
RULES = {
    RBA: ('Cash rate target', r'cash rate target (?:unchanged at|by \d+ basis points to) @ per cent'),
    'Brazil': ('Selic target', r'maintains the Selic rate at @%'),
    'Canada': ('Overnight target', r'target for the overnight rate by \d+ basis points to @%'),
    'Euro area': ('ECB deposit facility', r'interest rates on the deposit facility.{1,120}?(?:unchanged at|increased to) @%'),
    'Indonesia': ('BI-Rate', r'BI-Rate Raised \d+ bps to @%'),
    'Japan': ('Uncollateralised overnight call target ≈', r'overnight call rate to remain at around @ percent'),
    'Malaysia': ('Overnight policy rate', r'Overnight Policy Rate \(OPR\) at @%'),
    'Mexico': ('Overnight interbank target', r'overnight interbank interest rate (?:by \d+ basis points to|at) @%'),
    'New Zealand': ('Official Cash Rate', r'(?:Official Cash Rate \(OCR\) by \d+ basis points to|hold the OCR at) @ percent'),
    'Philippines': ('Target reverse repo', r'Target Reverse Repurchase \(RRP\) Rate by \d+ basis points to @ percent'),
    'South Africa': ('SARB policy rate', r'policy rate (?:unchanged, at|by \d+ basis points, to) @%'),
    'South Korea': ('Base Rate', r'Base Rate (?:by \d+ basis points from [\d.]+% to|unchanged at) @%'),
    'Switzerland': ('SNB policy rate', r'SNB policy rate unchanged at @%'),
    'Taiwan': ('Discount rate', r'discount rate,.{1,105}?temporary accommodations unchanged at @%'),
    'Thailand': ('Policy rate', r'maintain the policy rate at @ percent'),
    BOE: ('Bank Rate', r'Bank rate (?:increased to|maintained at) @%'),
    FED: ('Fed funds target midpoint', None),
}
SHORT = {FED: 'US', BOE: 'UK', 'Euro area': 'Euro', 'New Zealand': 'NZ'}
US_DATE = r'([A-Z][a-z]+ \d+, \d{4})'
YMD = r'(\d{4}-\d\d-\d\d)'


def source(name):
    path = Path(sys.argv[1]) / ('exa' + name.replace(' ', '_') + '.txt')
    url, body = path.read_text().split('\n', 1)
    assert url.startswith('URL: https://')
    return url[5:], ' '.join(body.split())


def get(pattern, statement):
    m = re.search(pattern, statement, re.I)
    if not m:
        raise ValueError(pattern + ' missing from ' + statement[:100])
    return m[1]


def parse(c, old=False):
    name = SHORT.get(c, c.replace(' ', ''))+'Prior' if old else ('CAmeeting' if c == 'Canada' else c)
    if c == 'Philippines':
        name = c
    url, text = source(name)
    if c == 'Philippines':
        text = re.split(r'(?=\| \d{4}-\d\d-\d\d \| The Monetary Board)', text)[1+int(old)]
        d = get(YMD, text)
    elif c == 'Brazil':
        d = get(r'(?:Published |Publication date: )(\d+/\d+/\d{4})', text)
    elif c in ('Japan', 'Mexico'):
        d = get(US_DATE, text)
    elif c == 'South Africa' or old and c == BOE:
        d = get(r'(?:DELIVERY ## |Published on )(\d+ [A-Za-z]+ \d{4})', text)
    else:
        d = get('Published: '+YMD, text)
    pattern = RULES[c][1]
    rate = fed_rate(text)[0] if c == FED else float(get(pattern.replace('@', r'([\d.]+)'), text))
    return url, text, day(d), rate


def day(value):
    fmt = '%m/%d/%Y' if '/' in value else '%B %d, %Y' if ',' in value else (
        '%Y-%m-%d' if '-' in value else '%d %B %Y')
    return datetime.strptime(value, fmt).date()


def pair(c):
    url, text, d, rate = parse(c)
    old, before, prior, v = parse(c, True)
    assert prior < d
    bp = round((rate-v)*100, 4)
    tz = schedule[c]['tz']
    effective, evidence, clock, kind, clock_link = None, '', '', '', ''
    evidence_after = ''
    if c == FED:
        verify_move(c, text, rate, v)
        evidence, note = source('USimpl')
        effective = day(get('Effective '+US_DATE+', the Federal Open Market Committee directs', note))
        assert 'target range of '+fed_rate(text)[1]+' percent' in note and 'For release at 2:00 p.m.' in text
        clock, kind, clock_link = '14:00', 'release', url
    elif c == BOE:
        verify_move(c, text, rate, v)
        evidence, table = source('UKhistory')
        assert float(get(d.strftime(r'%d %b %y')+r' \| ([\d.]+)', table)) == rate
        effective, clock, kind, clock_link = d, '12:00', 'usual', checked('GBtime', '12 noon')
    elif c == RBA:
        evidence, table = source('RBAhistory')
        effective = d + timedelta(days=1)
        assert float(get(effective.strftime('%-d %b %Y')+r' \| [\d.]+ \| ([\d.]+)', table)) == rate
        clock, kind, clock_link = '14:30', 'usual', checked('RBAhistory', '2.30 pm')
    elif c == 'Canada':
        evidence = checked('CAhistory', 'a change takes effect the day after its announcement')
        effective = d + timedelta(days=1)
        clock, kind, clock_link = '09:45', 'scheduled', checked('CanadaNow', '09:45 (ET)')
    elif c == 'Brazil':
        evidence, table = source('BRstatus')
        effective = day(get(d.strftime('%m/%d/%Y')+r' \| n/a \| ([\d/]+) - \|', table))
        clock, kind, clock_link = '18:30', 'earliest', checked('BRtime', 'a partir das 18h30')
    elif c == 'Euro area':
        effective, evidence = day(get(r'with effect from (\d+ \w+ \d{4})', before)), old
        clock, kind, clock_link = '14:15', 'usual', checked('EAclock', '14:15 CET')
    elif c == 'Japan':
        effective, evidence = day(get('effective from '+US_DATE, before)), old
        clock = get('Release dates and times: Statement on Monetary Policy -- ' +
                    d.strftime('%A, %B %-d') + r' at (\d{1,2}:\d\d)', text).zfill(5)
        kind, clock_link = 'release', url
    elif c == 'Indonesia':
        clock = datetime.strptime(get(d.strftime('%m/%d/%Y')+r' (\d+:\d+ [AP]M)', text), '%I:%M %p').strftime('%H:%M')
        kind, clock_link = 'posted', url
        checked('IDdefinition', 'operationalisation still referring to Bank Indonesia reverse repo transactions with a tenor of 7 (seven) days')
        evidence, auction = source('IDsettle')
        _, earlier = source('IDpriorsettle')
        for report, expected in ((auction, rate), (earlier, v)):
            assert 'Lelang Reverse Repo SBN' in report and 'Jangka Waktu | 7 Hari' in report
            assert float(get(r'Rate yang dimenangkan \(%\) \| ([\d,]+)', report).replace(',', '.')) == expected
        effective = day(get(r'Published: '+YMD, auction))
        label = effective.strftime('%-d Desember %Y')
        assert effective == d and 'Tanggal Transaksi | '+label in auction
        assert 'Tanggal Setelmen | '+label+' (sameday settlement)' in auction
        assert 'Tanggal Jatuh Waktu | '+label in earlier
        printed = get(r'(\d+/\d+/\d{4} \d+:\d+ [AP]M)', auction)
        at = datetime.strptime(printed, '%m/%d/%Y %I:%M %p').replace(tzinfo=ZoneInfo(tz))
        assert at.date() == effective
        evidence_after = at.isoformat()
    elif c == 'South Africa':
        effective, evidence = day(get(r'effective from (\d+ \w+)', before)+prior.strftime(' %Y')), old
        clock, kind, clock_link = '15:00', 'webcast', checked('ZAclock', d.strftime('%Y/%m/%d - 15:00'))
    elif c == 'Mexico':
        effective, evidence = day(get('effective '+US_DATE, text)), url
        clock, kind, clock_link = '13:00', 'scheduled', checked('MXtime', '13:00')
    elif c == 'New Zealand':
        clock, kind, clock_link = '14:00', 'scheduled', checked('NZeffective', 'At 2pm NZT')
        evidence, table = source('NZb2')
        _, note = source('NZimplementation')
        effective = day(get(r'pricing is as follows \(effective (\d+ \w+ \d{4})\)', note))
        assert 'Date | Official Cash Rate (OCR) |' in table and effective == d + timedelta(days=1)
        for session, expected in ((d, v), (effective, rate)):
            assert float(get(session.strftime(r'%d %b %Y')+r' \| ([\d.]+)', table)) == expected
        # The OCR column settles identity. No inference from an overnight deposit quote.
        issue = day(get(r'Released: (\d+ \w+ \d{4})', table))
        evidence_after = datetime.combine(issue + timedelta(days=1), datetime.min.time(), ZoneInfo(tz)).isoformat()
    elif c == 'Malaysia':
        assert 'before 1500' in text
        clock, kind, clock_link = '15:00', 'embargo', url
    elif c == 'South Korea':
        evidence, table = source('KReffective')
        assert float(get(d.strftime('%Y%m%d')+r' StatisticSearch.row\[\d+\].DATA_VALUE: ([\d.]+)', table)) == rate
        effective = d
    elif c == 'Philippines':
        evidence, table = source('PHpolicy')
        effective = day(get(r'MB-approved interest rates effective (\d+ \w+ \d{4})', table))
    elif c == 'Switzerland':
        clock, kind, clock_link = schedule[c]['decision_time_local'], 'scheduled', schedule[c]['source_url']
    elif c == 'Thailand':
        clock, kind, clock_link = '14:00', 'usual', checked('THtime', '14.00 (GMT+7)')
    # An explicit statement move is displayable without knowing its implementation date.
    # Never infer one from two levels when that date is unknown.
    quoted = bool((not effective or evidence_after) and bp)
    if quoted:
        assert int(get(r'(?:Raised |increased by )(\d+) (?:bps|basis points)', text)) == bp
    if effective:
        assert (prior if bp == 0 else d) <= effective <= d + timedelta(days=7)
    # An independently timestamped public report is a bound, never the bank's release clock.
    wires = {'South Korea': ('KRnews', r'기준금리 연 ([\d.]+)%로'),
             'Taiwan': ('TWnews', r'分別維持年息([\d.]+)%'),
             'Philippines': ('PHnews', r'to ([\d.]+) per cent on Thursday')}
    news_utc, news_link, reference, reference_kind, reference_url = ('',)*5
    if c in wires and not clock:
        name, pattern = wires[c]
        news_link, news = source(name)
        assert float(get(pattern, news)) == rate
        evidence_time = datetime.fromisoformat(get(r'Published: (\d{4}-\d\d-\d\dT[\d:.]+Z)', news))
        assert evidence_time.astimezone(ZoneInfo(tz)).date() == d
        news_utc = evidence_time.isoformat()
        # These sources describe the event, independently of when the wire
        # carried the result. None proves the time of the bank's posting.
        if c == 'Philippines':
            reference_url, report = source('PHschedule')
            assert 'Published: 2025-08-27' in report and 'Author: Reuters' in report
            hhmm = get(r'stance statement will be published at (\d+:\d+) p.m. Manila time \(0630 GMT\)', report)
            reference, reference_kind = datetime.strptime(hhmm+' PM', '%I:%M %p').strftime('%H:%M'), 'statement schedule'
        if c == 'South Korea':
            reference_url, report = source('KRschedule')
            assert '입력 '+str(d)+' 05:00' in report and '오전 9시' in report
            hhmm = get(r'통상 (\d+시 \d+분)을 전후해 회의 결과가 공개된다', report)
            reference, reference_kind = datetime.strptime(hhmm, '%H시 %M분').strftime('%H:%M'), 'usual release ≈'
        if c == 'Taiwan':
            reference_url, report = source('TWbriefing')
            assert 'Published: '+str(d) in report and str(d)+' 17:09' in report
            hour = get(r'下午(\d+)點央行總裁楊金龍正式開記者會，宣布利率維持不變', report)
            reference, reference_kind = datetime.strptime(hour+' PM', '%I %p').strftime('%H:%M'), 'reported briefing'
        assert reference and reference <= evidence_time.astimezone(ZoneInfo(tz)).strftime('%H:%M')
    return dict(country=c, instrument=RULES[c][0], date=d, rate=rate, previous=prior, prior=v,
                bp=bp, quoted='yes' if quoted else '', effective=effective, clock=clock, kind=kind, tz=tz, link=url, prior_link=old,
                evidence=evidence, time_source=clock_link, news_utc=news_utc, news_link=news_link,
                evidence_after=evidence_after, reference=reference, reference_kind=reference_kind, reference_url=reference_url)


def checked(name, token):
    url, text = source(name)
    assert token in text
    return url


with (ROOT / 'countries/cb_meetings.csv').open() as file:
    schedule = {r['country']: r for r in csv.DictReader(file) if r['event_type'] == 'policy decision'}
rows = [pair(c) for c in RULES]
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
