#!/usr/bin/env python3
"""Validate the Astra A1 forward calendar against primary schedule pages and write the 2027 load for dash.event_cal.

  python3 -I scripts/event_library/build_cal_2027.py --csv calendar_2027.csv --src DIR --out DIR
                                                     [--from 2026-12-10] [--checked 2026-12-09]

--csv   calendar_2027.csv from astra_A1_calendar_2027.zip (untrusted data: read only, never executed)
--src   a folder of primary pages fetched by hand with curl (file names in SOURCES below); a missing file
        only means that type is reported "unverified", nothing is typed from memory
--out   receives 032_event_cal_2027.sql and validation_report.csv
--existing  event_ids already in the live table (read-only select); those rows are reported and left out

Rules: a row is "verified" when the date (and the time, where the page prints one) is on the primary page;
"corrected" when the primary page disagrees (the primary date is loaded); "added" when the primary page lists a
date the CSV lacks; "unverified" when no primary page could be parsed (kept, and said so in notes);
rule-derived rows keep is_proxy = true. Types that are not in dash.event_type (the election types) and second
preliminary Japan GDP rows are reported and not loaded. No date in this file is typed in: every one is read
from --csv or parsed from --src.
"""
import argparse, csv, datetime as dt, html, json, os, re, subprocess, sys, zipfile
from zoneinfo import ZoneInfo

RUN_ID = 'cal2027_032'
TYPES = set('''AU_CPI AU_EMPLOYMENT AU_RBA CA_BOC CA_LFS CH_SNB CN_CPI CN_GDP CN_LPR CN_PMI_NBS CN_TRADE EZ_ECB EZ_HICP_FLASH
ID_BI IN_RBI JP_BOJ JP_CPI JP_GDP JP_TANKAN KR_BOK KR_CPI KR_GDP MY_BNM NO_NORGES NZ_RBNZ OPEC_MEETING PH_BSP SE_RIKSBANK
SG_MAS TH_BOT TW_CBC TW_CPI TW_GDP UK_BOE UK_CPI US_CPI US_EIA_CRUDE US_FOMC_DECISION US_FOMC_MINUTES US_GDP_ADV US_ISM_MFG
US_JOLTS US_NFP US_PCE US_PPI US_REFUNDING_FINANCING US_REFUNDING_STATEMENT US_RETAIL_SALES'''.split())
MONTHS = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}
MON3 = {k[:3]: v for k, v in MONTHS.items()}

SOURCES = {  # type -> (file in --src, URL the file was fetched from)
    'US_FOMC_DECISION': ('fed.html', 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'),
    'EZ_ECB': ('ecb.html', 'https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html'),
    'JP_BOJ': ('boj.html', 'https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm'),
    'UK_BOE': ('boe.html', 'https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates'),
    'AU_RBA': ('rba.html', 'https://www.rba.gov.au/schedules-events/board-meeting-schedules.html'),
    'US_NFP': ('bls_empsit.html', 'https://www.bls.gov/schedule/news_release/empsit.htm'),
    'US_CPI': ('bls_cpi.html', 'https://www.bls.gov/schedule/news_release/cpi.htm'),
    'US_PPI': ('bls_ppi.html', 'https://www.bls.gov/schedule/news_release/ppi.htm'),
    'US_JOLTS': ('bls_jolts.html', 'https://www.bls.gov/schedule/news_release/jolts.htm'),
    'CA_BOC': ('boc.html', 'https://www.bankofcanada.ca/2026/07/bank-canada-publishes-2027-schedule-policy-interest-rate-announcements-other-major-publications/'),
    'CH_SNB': ('snb.html', 'https://www.snb.ch/en/services-events/digital-services/event-schedule'),
    'NO_NORGES': ('norges.html', 'https://www.norges-bank.no/en/news-events/calendar/?selectedFacets%5BType%5D=145879'),
    'SE_RIKSBANK': ('riks.html', 'https://www.riksbank.se/en-gb/press-and-published/calendar/calendar-2027/'),
    'NZ_RBNZ': ('rbnz_exa.md', 'https://www.rbnz.govt.nz/news-and-events/how-we-release-information/ocr-decision-dates-and-financial-stability-report-dates-to-feb-2028'),
    'MY_BNM': ('bnm.html', 'https://www.bnm.gov.my/-/monetary-policy-statement-05112026'),
    'TH_BOT': ('bot.html', 'https://www.bot.or.th/en/our-roles/monetary-policy/mpc-meeting.html'),
    'KR_BOK': ('bok.pdf', 'https://www.bok.or.kr/fileSrc/eng/62fdd6164da24b79b80ac0579a767f4a/2/4940ab9c94de45a8948fe38c67923ae9.pdf'),
    'IN_RBI': ('rbi.html', 'https://www.rbi.org.in/Scripts/FS_PressRelease.aspx?prid=62422'),
    'US_EIA_CRUDE': ('eia.json', 'https://www.eia.gov/petroleum/supply/weekly/includes/wpsr-calendar.json'),
    'US_PCE': ('bea.html', 'https://www.bea.gov/news/schedule/next-year'),
    'US_GDP_ADV': ('bea.html', 'https://www.bea.gov/news/schedule/next-year'),
    'US_RETAIL_SALES': ('census.html', 'https://www.census.gov/retail/release_schedule.html'),
    'US_REFUNDING_FINANCING': ('tsy.html', 'https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents'),
    'US_REFUNDING_STATEMENT': ('tsy.html', 'https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents'),
    'EZ_HICP_FLASH': ('eurostat.json', 'https://ec.europa.eu/eurostat/o/calendars/eventsJson?theme=0&category=0&keywords=Inflation&isEuroindicator=true&start=2026-12-01T00%3A00%3A00%2B01%3A00&end=2028-01-01T00%3A00%3A00%2B01%3A00&timeZone=Europe%2FLuxembourg'),
    'UK_CPI': ('ons_*.html', 'https://www.ons.gov.uk/releases/'),  # one release page per month; the row's own URL is cited
    'TW_CPI': ('dgbas_cpi.html', 'https://eng.stat.gov.tw/News_NoticeCalendar_EN.aspx?n=4011&year=2027&month=1&Dept=4527&_Query=Consumer%20Price%20Indices'),
    'TW_GDP': ('dgbas_gdp.html', 'https://eng.stat.gov.tw/News_NoticeCalendar_EN.aspx?n=4011&year=2027&month=1&Dept=4527&_Query=GDP%20Estimates'),
    'AU_CPI': ('abs_cpi.html', 'https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia'),
    'AU_EMPLOYMENT': ('abs_lf.html', 'https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia'),
    'JP_CPI': ('estat.html', 'https://www.e-stat.go.jp/release-calendar/statistics/00200573'),
    'JP_GDP': ('esri.html', 'https://www.esri.cao.go.jp/en/sna/kouhyou/kouhyou_top.html'),
    'JP_TANKAN': ('tankan.xlsx', 'https://www.boj.or.jp/en/statistics/outline/tkohyos.xlsx'),
    'CN_LPR': ('govcn.html', 'https://www.gov.cn/zhengce/content/202611/content_7085101.htm'),
}
ADD_DEFAULT = {'SE_RIKSBANK': ('09:30', 'Europe/Stockholm', 'exact')}  # for dates the page lists and the CSV lacks


def text(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    s = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', s)
    s = re.sub(r'(?i)<(br|/p|/div|/tr|/li|/h\d|/td|/th)[^>]*>', '\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s))
    s = re.sub(r'[ \t\xa0]+', ' ', s)
    return [l.strip() for l in s.split('\n') if l.strip()]


def d(y, m, day):
    return dt.date(int(y), int(m), int(day)).isoformat()


def hm(s):  # '8:30 AM', '2.30 pm', '09:30', '7:00am' -> 'HH:MM'
    m = re.search(r'(\d{1,2})[:.](\d\d)\s*([ap])?\.?m?', s.strip(), flags=re.I)
    if not m: return None
    h = int(m.group(1)); ap = (m.group(3) or '').lower()
    if ap == 'p' and h < 12: h += 12
    if ap == 'a' and h == 12: h = 0
    return f'{h:02d}:{m.group(2)}'


# Each parser returns {iso date: local 'HH:MM' or None}; "flags" collects things a person must read.
def p_fed(p, flags):
    s = open(p, encoding='utf-8').read()
    i = s.index('2027 FOMC Meetings'); blk = s[i:s.index('Last Update', i)]
    out = {}
    for row in re.split(r'<div class="[^"]*row fomc-meeting"', blk)[1:]:
        mon = re.search(r'fomc-meeting__month[^>]*><strong>([^<]+)<', row).group(1)
        days = re.search(r'fomc-meeting__date[^>]*>([^<]+)<', row).group(1).strip()
        note = ' '.join(re.sub(r'<[^>]+>', ' ', '<' + row.split('fomc-meeting__minutes')[1]).split()) if 'fomc-meeting__minutes' in row else ''
        last = re.findall(r'\d+', days)[-1]
        day = d(2027, MONTHS[mon.split('/')[-1].strip().lower()], last)
        if 'Strategy' in note:
            flags.append(('US_FOMC_DECISION', day, f'the Fed page lists {mon} {days} 2027 with the label "{note}"; the CSV treats it as no decision and it is NOT loaded'))
            continue
        out[day] = None
    return out

def p_ecb(p, flags):
    L = text(p); out = {}
    for i, l in enumerate(L):
        m = re.fullmatch(r'(\d\d)/(\d\d)/(\d{4})', l)
        if m and i + 1 < len(L) and 'monetary policy meeting' in L[i + 1] and '(Day 2)' in L[i + 1] and 'non-monetary' not in L[i + 1]:
            out[d(m.group(3), m.group(2), m.group(1))] = None
    return out

def p_boj(p, flags):
    s = open(p, encoding='utf-8').read()
    i = s.index('Table : 2027'); tb = s[i:s.index('</table>', i)]
    out = {}
    for row in re.findall(r'<tr>\s*<td>(.*?)</td>', tb, flags=re.S):
        row = ' '.join(re.sub(r'<[^>]+>', ' ', row).split())
        m = re.match(r'([A-Z][a-z]+)\.? (\d+) \(\w+\.?\), (\d+) \(', row)
        out[d(2027, MON3[m.group(1)[:3].lower()], m.group(3))] = None
    return out

def p_boe(p, flags):
    L = text(p); out = {}; year = None
    for l in L:
        m = re.fullmatch(r'(20\d\d) confirmed dates', l)
        if m: year = int(m.group(1)); continue
        m = re.fullmatch(r'(?:Mon|Tues|Wednes|Thurs|Fri)day (\d{1,2}) ([A-Z][a-z]+)', l)
        if m and year: out[d(year, MONTHS[m.group(2).lower()], m.group(1))] = None
        elif year and not re.search(r'MPC Summary', l): year = None if l.startswith('Monetary Policy Committee Reports') else year
    return out

def p_rba(p, flags):
    L = text(p); out = {}; year = None
    for l in L:
        m = re.fullmatch(r'Board meeting schedule (20\d\d)', l)
        if m: year = int(m.group(1)); continue
        m = re.fullmatch(r'(\d{1,2})\s*[–-]\s*(\d{1,2}) ([A-Z][a-z]+)', l)  # two-day Monetary Policy Board meetings only
        if m and year: out[d(year, MONTHS[m.group(3).lower()], m.group(2))] = None
    return out

def p_bls(p, flags):
    L = text(p); out = {}
    for i, l in enumerate(L):
        m = re.fullmatch(r'([A-Z][a-z]{2})\.? (\d\d), (20\d\d)', l)
        if m and i + 1 < len(L) and hm(L[i + 1]): out[d(m.group(3), MON3[m.group(1).lower()], m.group(2))] = hm(L[i + 1])
    return out

def p_boc(p, flags):
    L = text(p); out = {}; on = False; t = None
    for l in L:
        if 'interest rate announcements for 2027 are as follows' in l: on = True; continue
        m = re.fullmatch(r'Wednesday, ([A-Z][a-z]+) (\d{1,2})', l)
        if on and m: out[d(2027, MONTHS[m.group(1).lower()], m.group(2))] = None
        elif on and out: on = False
        if 'All interest rate announcements will take place at' in l: t = hm(l)
    return {k: t for k in out}

def p_snb(p, flags):
    out = {}
    for l in text(p):
        m = re.search(r'Monetary policy assessment of (\d{1,2}) ([A-Z][a-z]+) (20\d\d) \(press release\)', l)
        if m: out[d(m.group(3), MONTHS[m.group(2).lower()], m.group(1))] = None
    return out

def p_norges(p, flags):
    out = {}
    for l in text(p):
        m = re.fullmatch(r'(\d{1,2}) ([A-Z][a-z]{2}) (20\d\d) \w+ (\d\d:\d\d)', l)
        if m: out[d(m.group(3), MON3[m.group(2).lower()], m.group(1))] = m.group(4)
    return out

def p_riks(p, flags):
    L = text(p); out = {}
    for i, l in enumerate(L):
        if l.startswith('Publication of monetary policy decision') and i >= 2:
            m = re.fullmatch(r'([A-Z][a-z]{2})[a-z]* (20\d\d)', L[i - 1])
            if m and L[i - 2].isdigit(): out[d(m.group(2), MON3[m.group(1).lower()], L[i - 2])] = hm(L[i + 1])
    return out

def p_rbnz(p, flags):
    out = {}; year = None
    for l in open(p, encoding='utf-8'):
        m = re.match(r'\| (20\d\d) \|', l)
        if m: year = int(m.group(1)); continue
        m = re.match(r'\| (\d{1,2}) ([A-Z][a-z]+) \| (Monetary Policy (?:Review|Statement) and OCR)', l)
        if m and year: out[d(year, MONTHS[m.group(2).lower()], m.group(1))] = None
    return out

def p_bnm(p, flags):
    L = text(p); out = {}; on = False
    for l in L:
        if 'Schedule of Monetary Policy Decisions and Statements for 2027' in l: on = True; continue
        m = re.fullmatch(r'(\d{1,2}) ([A-Z][a-z]+) (2027) \(\w+\)', l)
        if on and m: out[d(2027, MONTHS[m.group(2).lower()], m.group(1))] = None
    return out

def p_bot(p, flags):
    s = html.unescape(html.unescape(open(p, encoding='utf-8').read())).replace('\\r', ' ').replace('\\n', ' ').replace('\\"', '"').replace('\xa0', ' ')
    out = {}
    for sec in re.findall(r'Schedule 2027</h3>(.*?)id="table2027"', s, flags=re.S)[:1]:
        for row in re.findall(r'<tr>\s*<td style="text-align: center;">\d.*?</td>\s*<td>(.*?)</td>', sec, flags=re.S):
            m = re.search(r'(\d{1,2}) ([A-Z][a-z]{2})\.? (20\d\d)', re.sub(r'\s+', ' ', row))
            out[d(m.group(3), MON3[m.group(2).lower()], m.group(1))] = None
    return out

def p_bok(p, flags):
    t = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True).stdout
    if 'meeting dates for 2027' not in ' '.join(t.split()): return {}
    return {d(2027, MONTHS[m.group(1).lower()], m.group(2)): None
            for m in re.finditer(r'(January|February|April|May|July|August|October|November)\s+(?:Thursday|Friday)\s+(\d{1,2})', t)}

def p_rbi(p, flags):
    out = {}
    for l in text(p):
        m = re.fullmatch(r'([A-Z][a-z]+) \d{1,2}, \d{1,2} and (\d{1,2}), (20\d\d)', l)
        if m: out[d(m.group(3), MONTHS[m.group(1).lower()], m.group(2))] = None
    return out

def p_eia(p, flags):
    return {x['release_date']: x['release_time'] for x in json.load(open(p))}

def p_bea(kind):
    def f(p, flags):
        L = text(p); out = {}; date = None; t = None
        for l in L[L.index('Year 2027'):]:
            m = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2})', l)
            if m and m.group(1).lower() in MONTHS: date = d(2027, MONTHS[m.group(1).lower()], m.group(2)); continue
            if re.match(r'\d{1,2}:\d\d [AP]M', l): t = hm(l); continue
            if l.startswith(kind) and date: out[date] = t
        return out
    return f

def p_census(p, flags):
    L = text(p); out = {}
    i = L.index('Advance Monthly Retail Trade Report'); t = hm(L[i + 2]) if 'Release Date at' in L[i + 2] else None
    for l in L[i + 3:]:
        m = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2}), (20\d\d)', l)
        if m: out[d(m.group(3), MONTHS[m.group(1).lower()], m.group(2))] = t
        elif not re.fullmatch(r'[A-Z][a-z]+ 20\d\d', l): break
    return out

def p_tsy(which):
    def f(p, flags):
        L = text(p); out = {}; cur = None
        for l in L:
            m = re.match(r'DOCUMENTS RELEASED at (\d{1,2}:\d\d [AP]M)', l)
            if m: cur = hm(m.group(1)); continue
            m = re.search(r'next release is scheduled for ([A-Z][a-z]+) (\d{1,2}) ?, (20\d\d)', l)
            if m and cur == which: out[d(m.group(3), MONTHS[m.group(1).lower()], m.group(2))] = cur; cur = None
        return out
    return f

def p_eurostat(p, flags):
    return {x['start'][:10]: None for x in json.load(open(p)) if x.get('title') == 'Flash estimate inflation euro area'}

def p_ons(p, flags):
    out = {}; folder = os.path.dirname(p)
    for fn in sorted(os.listdir(folder)):
        if not re.fullmatch(r'ons_\d{4}-\d\d-\d\d\.html', fn): continue
        L = text(os.path.join(folder, fn))
        if not any('Consumer price inflation, UK' in l for l in L[:40]): continue
        for i, l in enumerate(L):
            if l.startswith('Release date'):
                m = re.search(r'(\d{1,2}) ([A-Z][a-z]+) (20\d\d) (\d{1,2}:\d\d[ap]m)', ' '.join(L[i:i + 3]))
                if m: out[d(m.group(3), MONTHS[m.group(2).lower()], m.group(1))] = hm(m.group(4))
                break
    return out

def p_dgbas(name):
    def f(p, flags):
        s = open(p, encoding='utf-8', errors='replace').read()
        i = s.index('var VueData = '); obj, _ = json.JSONDecoder().raw_decode(s[i + len('var VueData = '):])
        out = {}
        for it in obj['list']:
            y = re.search(r'year=(20\d\d)', it['ContentUrl'])
            if it['name'] != name or not y: continue
            for mi, cell in enumerate(it['timedatas']):
                for c in cell: out[d(y.group(1), mi + 1, c['date'])] = c['time']
        return out
    return f

def p_abs(p, flags):
    out = {}
    for l in text(p):
        m = re.search(r'Release date (\d\d)/(\d\d)/(20\d\d) (\d{1,2}:\d\d[ap]m)', l)
        if m: out[d(m.group(3), m.group(2), m.group(1))] = hm(m.group(4))
    return out

def p_estat(p, flags):
    L = text(p); out = {}
    for i, l in enumerate(L):
        if '東京都区部' in l: break   # Tokyo-area preliminary figures follow; national CPI comes first
        if re.fullmatch(r'20\d\d-\d\d-\d\d', l) and i + 1 < len(L) and re.fullmatch(r'\d\d:\d\d', L[i + 1]): out[l] = L[i + 1]
    return out

def p_esri(p, flags):
    L = text(p); out = {}
    for i, l in enumerate(L):
        if l == '(The First Preliminary)' and i + 1 < len(L):
            m = re.fullmatch(r'\w+, ([A-Z][a-z]+) (\d{1,2}), (20\d\d)', L[i + 1])
            if m: out[d(m.group(3), MONTHS[m.group(1).lower()], m.group(2))] = None
    return out

def p_tankan(p, flags):
    z = zipfile.ZipFile(p)
    S = [html.unescape(re.sub(r'<[^>]+>', '', x)) for x in re.findall(r'<si>(.*?)</si>', z.read('xl/sharedStrings.xml').decode(), flags=re.S)]
    out = {}
    for n in z.namelist():
        if not n.startswith('xl/worksheets/sheet'): continue
        prev = []
        for row in re.findall(r'<row[^>]*>(.*?)</row>', z.read(n).decode(), flags=re.S):
            cells = [S[int(v)] if 't="s"' in a else v for a, v in re.findall(r'<c ([^>]*)>(?:<f>.*?</f>)?<v>(.*?)</v>', row, flags=re.S)]
            if any('Summary and Outline' in c for c in cells) and any(c == '(Quarterly)' for c in cells):
                t = next((hm(c) for c in prev if re.fullmatch(r'\d{1,2}:\d\d [ap]\.m\.', c)), None)
                for c in cells:
                    if re.fullmatch(r'4[5-7]\d{3}', c): out[(dt.date(1899, 12, 30) + dt.timedelta(days=int(c))).isoformat()] = t
            prev = cells
    return out

def p_lpr(p, flags):
    """20th of each month, moved to the next working day; working days from the State Council 2027 notice."""
    L = [l for l in text(p) if re.match(r'[一二三四五六七]、', l)]
    if len(L) < 7: return {}
    off, work = set(), set()
    for l in L:
        m = re.search(r'(\d{1,2})月(\d{1,2})日[^至放]*?至(?:(\d{1,2})月)?(\d{1,2})日', l)
        if m:
            a = dt.date(2027, int(m.group(1)), int(m.group(2))); b = dt.date(2027, int(m.group(3) or m.group(1)), int(m.group(4)))
            while a <= b: off.add(a); a += dt.timedelta(days=1)
        else:
            m = re.search(r'(\d{1,2})月(\d{1,2})日（[^）]*）放假', l)
            if m: off.add(dt.date(2027, int(m.group(1)), int(m.group(2))))
        tail = l.split('天。', 1)[1] if '天。' in l else ''
        for mm, dd in re.findall(r'(\d{1,2})月(\d{1,2})日（周[六日]）', tail): work.add(dt.date(2027, int(mm), int(dd)))
    out = {}
    for mth in range(1, 13):
        x = dt.date(2027, mth, 20)
        while x in off or (x.weekday() >= 5 and x not in work): x += dt.timedelta(days=1)
        out[x.isoformat()] = None
    return out

PARSERS = {'US_FOMC_DECISION': p_fed, 'EZ_ECB': p_ecb, 'JP_BOJ': p_boj, 'UK_BOE': p_boe, 'AU_RBA': p_rba, 'US_NFP': p_bls, 'US_CPI': p_bls,
           'US_PPI': p_bls, 'US_JOLTS': p_bls, 'CA_BOC': p_boc, 'CH_SNB': p_snb, 'NO_NORGES': p_norges, 'SE_RIKSBANK': p_riks, 'NZ_RBNZ': p_rbnz,
           'MY_BNM': p_bnm, 'TH_BOT': p_bot, 'KR_BOK': p_bok, 'IN_RBI': p_rbi, 'US_EIA_CRUDE': p_eia, 'US_PCE': p_bea('Personal Income and Outlays'),
           'US_GDP_ADV': p_bea('GDP (Advance Estimate)'), 'US_RETAIL_SALES': p_census, 'US_REFUNDING_FINANCING': p_tsy('15:00'),
           'US_REFUNDING_STATEMENT': p_tsy('08:30'), 'EZ_HICP_FLASH': p_eurostat, 'UK_CPI': p_ons, 'TW_CPI': p_dgbas('Consumer Price Indices'),
           'TW_GDP': p_dgbas('Advance GDP Estimates'), 'AU_CPI': p_abs, 'AU_EMPLOYMENT': p_abs, 'JP_CPI': p_estat, 'JP_GDP': p_esri,
           'JP_TANKAN': p_tankan, 'CN_LPR': p_lpr}
# A type listed here is complete on its page for the whole of 2027, so a primary date the CSV lacks is added
# and a CSV date the page lacks is a disagreement. For the others the page is only checked row by row.
FULL_YEAR = {'US_FOMC_DECISION', 'EZ_ECB', 'JP_BOJ', 'UK_BOE', 'AU_RBA', 'CA_BOC', 'CH_SNB', 'NO_NORGES', 'SE_RIKSBANK', 'NZ_RBNZ', 'MY_BNM',
             'TH_BOT', 'KR_BOK', 'US_NFP', 'US_CPI', 'US_PPI', 'US_JOLTS', 'US_EIA_CRUDE', 'US_PCE', 'US_GDP_ADV', 'US_RETAIL_SALES',
             'EZ_HICP_FLASH', 'TW_CPI', 'TW_GDP', 'CN_LPR'}


def q(s):
    return 'null' if s is None else "'" + str(s).replace("'", "''") + "'"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', required=True); ap.add_argument('--src', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--from', dest='since', default='2026-12-10'); ap.add_argument('--checked', default=dt.date.today().isoformat())
    ap.add_argument('--existing', help='text file of event_ids already in dash.event_cal (comma or newline separated), from a read-only select')
    a = ap.parse_args()
    existing = set(re.split(r'[,\s]+', open(a.existing).read().strip())) if a.existing else set()
    os.makedirs(a.out, exist_ok=True)
    rows = list(csv.DictReader(open(a.csv, newline='', encoding='utf-8')))
    astra_run = rows[0]['run_id']
    flags, primary, perr = [], {}, {}
    for t, fn in PARSERS.items():
        path = os.path.join(a.src, SOURCES[t][0].replace('ons_*.html', 'ons_urls.txt'))
        if not os.path.exists(path): perr[t] = 'source file not fetched'; continue
        try:
            primary[t] = fn(path, flags)
            if not primary[t]: perr[t] = 'no dates parsed from the page'; del primary[t]
        except Exception as e:  # a page that changed shape is "unverified", never a guess
            perr[t] = f'parse failed: {type(e).__name__}: {e}'
    out, rep = [], []

    def emit(t, date, hhmm, tz, quality, proxy, status, url, note, how):
        # a rule-derived date carries no time, like the proxy rows already in the table
        if quality == 'date_only' or not hhmm or proxy: ts, quality = None, 'date_only'
        else:
            loc = dt.datetime.fromisoformat(f'{date} {hhmm}').replace(tzinfo=ZoneInfo(tz))
            ts = loc.astimezone(dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S+00')
        eid = f"{t}_{date.replace('-', '')}"
        out.append((eid, t, date, ts, quality, proxy, note))
        rep.append([eid, t, date, ts or '', quality, 'true' if proxy else 'false', status, url, how, 'loaded'])

    seen = {}
    for r in rows:
        t, date = r['event_type'], r['local_date']; eid = r['event_id']
        skip = None
        if t not in TYPES: skip = 'not loaded: type is not in dash.event_type (foreign key); elections are out of the library'
        elif date < a.since: skip = f'not loaded: before {a.since} (already past or already in the table)'
        elif eid in existing: skip = 'not loaded: this event_id is already in dash.event_cal and is left untouched'
        elif t == 'JP_GDP' and 'Second preliminary' in r['notes']: skip = 'not loaded: the live JP_GDP rows are first preliminary only'
        if skip:
            rep.append([eid, t, date, r['ts_utc'], r['ts_quality'], r['is_proxy'].lower(), 'not_checked', r['source'], '', skip]); continue
        hhmm, tz, quality, proxy = r['ts_local'][11:16], r['tz'], r['ts_quality'], r['is_proxy'] == 'True'
        want = dt.datetime.fromisoformat(r['ts_local']).replace(tzinfo=ZoneInfo(tz)).astimezone(dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S+00:00')
        assert want == r['ts_utc'], (eid, want, r['ts_utc'])
        seen.setdefault(t, set()).add(date)
        url = r['source'] if t == 'UK_CPI' else SOURCES.get(t, (None, r['source']))[1]
        if t in primary:
            P = primary[t]
            if date in P:
                tnote = ''
                if P[date] and quality != 'date_only' and P[date] != hhmm:
                    tnote = f'; time corrected {hhmm} -> {P[date]}'; hhmm = P[date]
                status = 'corrected' if tnote else 'verified'
                how = ('date and time on the page' if P[date] else 'date on the page; time is the usual published time from the CSV') + tnote
                if t == 'CN_LPR': how = 'rule (20th, next working day) recomputed from the State Council 2027 holiday notice; no published schedule'
                note = f'{status} {a.checked} vs {url}' + tnote
                if t == 'CN_LPR': note = f'rule-derived (20th or next working day), recomputed {a.checked} from {url}'
                extra = r['notes'] if t in ('AU_CPI', 'NZ_RBNZ', 'JP_GDP') or (t == 'US_EIA_CRUDE' and r['notes']) else ''
                emit(t, date, hhmm, tz, quality, proxy, status, url, note + ('; ' + extra if extra else ''), how)
            else:
                near = sorted(P, key=lambda x: abs((dt.date.fromisoformat(x) - dt.date.fromisoformat(date)).days))[0]
                gap = abs((dt.date.fromisoformat(near) - dt.date.fromisoformat(date)).days)
                if t in FULL_YEAR and gap <= 10 and near not in {x['local_date'] for x in rows if x['event_type'] == t}:
                    seen[t].add(near)
                    emit(t, near, P[near] or hhmm, tz, quality, proxy, 'corrected', url, f'corrected {a.checked} vs {url}: Astra A1 had {date}',
                         f'CSV date {date} is not on the page; nearest primary date {near} loaded instead')
                else:
                    rep.append([eid, t, date, r['ts_utc'], quality, str(proxy).lower(), 'disagrees', url, f'date not on the primary page (nearest {near})',
                                'not loaded: primary page does not list this date'])
        else:
            why = perr.get(t, 'no primary page fetched for this type')
            if r['source'].startswith('rule:'):
                note = f"rule-derived, not a published date ({r['source'][5:]}); Astra A1 {astra_run}"
                emit(t, date, hhmm, tz, quality, True, 'unverified', r['source'], note, 'rule-derived proxy; the issuer has not published the date')
            else:
                note = f"unverified {a.checked} ({why}); date from Astra A1 snapshot of {r['source']}"
                emit(t, date, hhmm, tz, quality, proxy, 'unverified', r['source'], note, why)
    for t in sorted(primary):
        if t not in FULL_YEAR: continue
        tmpl = next((r for r in rows if r['event_type'] == t), None)
        for date in sorted(primary[t]):
            if date < max(a.since, '2027-01-01') or date > '2027-12-31' or date in seen.get(t, set()): continue
            if f"{t}_{date.replace('-', '')}" in existing: continue
            if tmpl: hhmm, tz, quality = tmpl['ts_local'][11:16], tmpl['tz'], tmpl['ts_quality']
            else: hhmm, tz, quality = ADD_DEFAULT[t]
            url = SOURCES[t][1]
            emit(t, date, primary[t][date] or hhmm, tz, quality, t == 'CN_LPR', 'added', url, f'added {a.checked} from {url} (not in Astra A1)',
                 'on the primary page, absent from the CSV')
    for t, day, msg in flags: rep.append([f"{t}_{day.replace('-', '')}", t, day, '', '', '', 'flagged', SOURCES[t][1], msg, 'not loaded: needs a decision'])

    out.sort(key=lambda x: (x[2], x[0])); ids = [x[0] for x in out]
    assert len(ids) == len(set(ids)), 'duplicate event_id'
    assert all(x[1] in TYPES for x in out)
    with open(os.path.join(a.out, 'validation_report.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['event_id', 'event_type', 'local_date', 'ts_utc', 'ts_quality', 'is_proxy', 'status', 'source_url', 'check', 'action'])
        w.writerows(sorted(rep, key=lambda x: (x[2], x[0])))
    n = {}
    for x in rep:
        if x[9] == 'loaded': n[x[6]] = n.get(x[6], 0) + 1
    with open(os.path.join(a.out, '032_event_cal_2027.sql'), 'w', encoding='utf-8') as fh:
        fh.write(f"""-- 032: forward event calendar for 2027 (dash.event_cal ended on 2027-01-08).
--
-- {len(out)} rows, {out[0][2]} to {out[-1][2]}: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))}.
-- Built by scripts/event_library/build_cal_2027.py from the Astra A1 deliverable (run {astra_run}),
-- each row checked on {a.checked} against the issuer's own schedule page; the page and the result are in the notes
-- column and in validation_report.csv. is_proxy = true marks a rule-derived date (no published schedule).
-- ts_utc is null for date_only rows and for rule-derived rows, as in the rows already loaded.
--
-- Safe to run more than once: a row that is already in the table under another run_id (everything loaded
-- before, through 2027-01-08) is never touched; rows of this run are rewritten to the values below.
-- Nothing is deleted.
begin;

insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, scheduled, is_proxy, notes, run_id)
select v.event_id, v.event_type, v.local_date::date, v.ts_utc::timestamptz, v.ts_quality, true, v.is_proxy, v.notes, '{RUN_ID}'
from (values
""")
        fh.write(',\n'.join(f"  ({q(e)}, {q(t)}, {q(dd)}, {q(ts)}, {q(ql)}, {'true' if px else 'false'}, {q(nt)})" for e, t, dd, ts, ql, px, nt in out))
        fh.write(f"""
) as v(event_id, event_type, local_date, ts_utc, ts_quality, is_proxy, notes)
on conflict (event_id) do update set event_type = excluded.event_type, local_date = excluded.local_date, ts_utc = excluded.ts_utc,
  ts_quality = excluded.ts_quality, scheduled = excluded.scheduled, is_proxy = excluded.is_proxy, notes = excluded.notes
  where dash.event_cal.run_id = '{RUN_ID}';

commit;

-- Read-back: rows by month from December 2026, then the totals ({len(out)} rows carry run_id '{RUN_ID}').
select to_char(local_date, 'YYYY-MM') as month, count(*) as n_rows, count(*) filter (where run_id = '{RUN_ID}') as n_this_load,
  count(*) filter (where is_proxy) as n_proxy
from dash.event_cal where local_date >= date '2026-12-01' group by 1 order by 1;
select count(*) as n_cal, max(local_date) as max_date, count(*) filter (where run_id = '{RUN_ID}') as n_this_load from dash.event_cal;
""")
    print(json.dumps({'rows': len(out), 'first': out[0][2], 'last': out[-1][2], 'loaded_by_status': n,
                      'report_by_status': {s: sum(1 for x in rep if x[6] == s) for s in sorted({x[6] for x in rep})},
                      'parsed': {t: len(v) for t, v in sorted(primary.items())}, 'not_parsed': perr, 'flags': flags}, indent=1))


if __name__ == '__main__':
    main()
