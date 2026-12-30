"""Rebuild the public MSCI Taiwan fixes and benchmark phase ledger.

Run with Python 3.11+, requests, holidays, QuantLib 1.44 and pdftotext. Pass an empty
directory outside the repository to cache issuer documents and trading calendars.
Only dated event metadata, never underlying bars, are written in this directory.
"""
import argparse
import csv
from datetime import date, datetime, timedelta
import html
import json
from pathlib import Path
import re
import subprocess
import time
import unicodedata

import QuantLib as ql
import requests

OUT = Path(__file__).resolve().parent
COLUMNS = (
    'event_id,family,kind,ccy,sign,date,known_date,knowledge,label,amount,unit,'
    'foreign_share,usd_m,scale_basis,source,known_source,note'
).split(',')
TWSE = 'https://www.twse.com.tw'
TW_NEWS = TWSE + '/rwd/zh/news/newsList?startDate=20000101&endDate=20261226&tag=MSCI&response=json'
TW_BAR = TWSE + '/rwd/en/TAIEX/MI_5MINS_HIST?date={}01&response=json'
GIT = 'https://raw.githubusercontent.com/'
KOREA = GIT + 'fullsack73/wgbi-external-debt-illusion/d91eb3e8318d4cf74fb6c6ff087852ae1d53a34e/events/'
INDIA = GIT + 'p20240440-cpu/em-fx-hedging/f236df9390e44290d6244132ad39a608ef0fb6ef/scripts/'
GRAVITY = GIT + 'Nabz28/gravity-capital-flows/84054cd200d4c4a9b81aad1e627dbbdc19bac29b/'
PHP = (GIT + 'Nabz28/gravity-capital-flows/df1d4c112609d5622b7adb5f515db5c57358b3ed/'
       'brain/Literature/Btr%202026%20Gbiem%20Inclusion.md')
RBA = ('https://www.rba.gov.au/publications/bulletin/2019/sep/pdf/'
       'liberalisation-of-chinas-portfolio-flows-and-the-renminbi.pdf')
RBA_FOI = 'https://www.rba.gov.au/information/foi/disclosure-log/pdf/252611.pdf'
BRONER = 'https://www.nber.org/system/files/working_papers/w27772/w27772.pdf'

# Manual transcription of the same-basis-date pre vs post adjustment to the
# *EM* country weight in each named TWSE release, in 0.01 percentage point units.
# Keys identify Feb, May, Aug and Nov in that order. Missing effective dates
# are excluded. Zero is an observed unchanged allocation, never a missing value.
CHANGE = {
    2012: (None, None, 1, None),
    2014: (None, -15, -7, -10),
    2015: (-1, -15, -4, -43),
    2016: (-1, -25, -7, -8),
    2017: (0, -5, 2, 8),
    2018: (-1, -21, -8, -10),
    2019: (3, -51, -27, -37),
    2020: (-7, -33, -9, -33),
    2021: (-10, -26, -9, -8),
    2022: (-2, -11, -7, -2),
    2023: (0, -17, -12, -3),
    2024: (1, -2, -32, 0),
    2025: (14, -8, -5, 0),
    2026: (-3, 30, 25, 15),
}


def write(name, data, fields=None):
    with (OUT / name).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(data[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)


def get(url, path):
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        response = requests.get(url, timeout=45)
        response.raise_for_status()
        path.write_bytes(response.content)
        time.sleep(0.5)
    return path.read_bytes()


def index_row(key, ccy, sign, day, known, label, source, note, knowledge='exact',
              known_source='', kind='index_equity'):
    return dict(event_id='idx_' + key, family='index', kind=kind, ccy=ccy,
                sign=sign, date=day, known_date=known, knowledge=knowledge,
                label=label, source=source, known_source=known_source, scale_basis='none',
                note=note)


def twse_text(cache, press_day, code):
    url = TWSE + '/rwd/zh/news/newsDetail?id=' + code + '&response=json'
    path = cache / 'twse' / press_day.strftime('%Y%m%d')
    doc = json.loads(get(url, path.with_suffix('.json')))
    assert doc['date'][:8] == path.name
    tab = doc['tables'][0]
    data = dict(zip(tab['fields'], tab['data']))
    if data['pdf']:
        url = TWSE + '/staticFiles' + data['pdf']
        pdf = path.with_suffix('.pdf')
        get(url, pdf)
        text = subprocess.check_output(['pdftotext', '-layout', str(pdf), '-']).decode()
    else:
        text = html.unescape(re.sub('<[^>]+>', ' ', data['text'] + data['html']))
    return url, ''.join(unicodedata.normalize('NFKC', text).split())


def taiwan(cache):
    news = json.loads(get(TW_NEWS, cache / 'twse_msci_zh.json'))
    calendar, events, prior = [], [], {}
    for _, title, stamp, code, _ in reversed(news['data']):
        if '權重調整' not in title and 'MSCI調整2012年第三季指數台灣權重' not in title:
            continue
        release = date(int(stamp[:3]) + 1911, int(stamp[4:6]), int(stamp[7:9]))
        y, m = release.year, release.month
        delta = CHANGE.get(y, [None] * 4)[(m - 2) // 3]
        if delta is None:
            continue
        src, body = twse_text(cache, release, code)
        # Read the current result, not a preliminary schedule for a later review.
        effect = re.search(r'(\d{1,2})月(\d{1,2})日(?:開盤)?生效', body)
        assert effect, src
        effective = date(y, *map(int, effect.groups()))
        available = release if y != 2012 else date(2012, 8, 16)
        assert f'{available.day}日上午' in body or f'{available.day:02}日上午' in body, src
        if y >= 2014:
            europe = available - timedelta(days=1)
            assert f'{europe.month}月{europe.day}日' in body, src
        else:
            europe = ''
        month = release.strftime('%Y%m')
        tape = json.loads(get(TW_BAR.format(month), cache / 'twdate' / (month + '.json')))
        dates = [datetime.strptime(r[0], '%Y/%m/%d').date() for r in tape['data']]
        auction = max(day for day in dates if day < effective)
        assert available < auction < effective and (effective - auction).days <= 6
        # For newer PDF files the same-quarter before/after numbers can be checked
        # independently of the prose. The first column is the prior quarter.
        if release >= date(2021, 11, 1):
            weights = re.search(r'MSCIEM(\d{2}\.\d\d)(\d{2}\.\d\d)(\d{2}\.\d\d)', body)
            assert weights and round(100 * (float(weights[3]) - float(weights[2]))) == delta, src
        by, by_url = prior.get(effective, (available, src))
        if '生效日期' in body:
            listed = re.findall(r'(\d{1,2})月(\d{1,2})日', body.split('生效日期', 1)[1][:84])
            if len(listed) >= 4:
                mm, dd = map(int, listed[3])
                prior[date(y + int(mm < m), mm, dd)] = (release, src)
        calendar.append(dict(auction=auction, effective_open=effective, scheduled_by_taipei=by,
                             announcement_europe=europe, signed_in_taipei=available,
                             twse_release=release, delta_em_pp=f'{delta / 100:.2f}',
                             announcement=src, schedule=by_url, calendar=TW_BAR.format(month)))
        events.append(index_row('msci_tw_' + month, 'TWD', (delta > 0) - (delta < 0),
                                auction, available, 'MSCI EM Taiwan review', src,
                                f'Effective {effective} open. Last TWSE close. EM adjustment '
                                f'{delta / 100:+.2f} pp, an index demand proxy. No cash estimate.'))
    assert len(calendar) == sum(v is not None for year in CHANGE.values() for v in year)
    return events, calendar


def ftse_taiwan(cache):
    """TWSE/FTSE domestic reviews change constituents, with no country FX sign."""
    feed = TW_NEWS.replace('MSCI', '富時')
    records = json.loads(get(feed, cache / 'twse富時.json'))['data']
    events = []
    for _, title, stamp, code, _ in records:
        if not re.search(r'定期審核結果|成分股(?:年度|季度)審核結果', title):
            continue
        release = date(int(stamp[:3]) + 1911, int(stamp[4:6]), int(stamp[7:9]))
        src, body = twse_text(cache / 'ftse', release, code)
        found = re.search(r'成分股調整將自(\d+)年(\d{1,2})月(\d{1,2})日?\(星期.\)起生效', body)
        assert found, src
        effective = date(1911 + int(found[1]), int(found[2]), int(found[3]))
        month = release.strftime('%Y%m')
        tape = json.loads(get(TW_BAR.format(month), cache / 'twdate' / (month + '.json')))
        dates = [datetime.strptime(r[0], '%Y/%m/%d').date() for r in tape['data']]
        auction = max(day for day in dates if day < effective)
        assert release < auction < effective and (effective - auction).days <= 6
        events.append(index_row('ftse_tw_' + month, 'TWD', 0, auction, release,
                                'FTSE TWSE Taiwan Index Series', src + '|' + TW_BAR.format(month),
                                f'Effective {effective}. Last TWSE close. Within-country constituent '
                                'review, no net currency direction stated.', 'by'))
    assert len(events) == 36
    return events


def month(year, number):
    return year + (number - 1) // 12, (number - 1) % 12 + 1


def local_end(ccy, year, number):
    """Operational month-end proxy. The issuer's profile month may start next day."""
    y, m = month(year, number)
    calendars = {'INR': ql.India(ql.India.NSE), 'KRW': ql.SouthKorea(ql.SouthKorea.KRX),
                 'CNH': ql.China(ql.China.SSE), 'MXN': ql.Mexico(), 'ZAR': ql.SouthAfrica(),
                 'RON': ql.Romania(), 'CZK': ql.CzechRepublic()}
    if ccy in calendars:
        return date.fromisoformat(calendars[ccy].endOfMonth(ql.Date(1, m, y)).ISO())
    import holidays
    closed = holidays.country_holidays({'NGN': 'NG', 'COP': 'CO'}[ccy], years=y)
    d = date(*month(y, m + 1), 1) - timedelta(days=1)
    while d.weekday() > 4 or d in closed:
        d -= timedelta(days=1)
    return d


def bonds(cache):
    out = []
    lee = 'https://www.bis.org/speeches/20191129-keynote-speech-asifma-9th-china-capital-markets-conference.pdf'
    yue = 'https://www.bis.org/speeches/20190117-how-hong-kong-prepared-macro-economic-challenges-horizon-2019.pdf'
    bis = 'https://www.bis.org/publications/qr-202612/foreign-participation-renminbi-bond-market'
    old = 'https://www.bis.org/publications/search-yield-sustains-buoyant-markets'
    for i in range(10):
        day = local_end('CNH', 2020, i + 2)
        row = index_row(f'jpm_cn_{i + 1}', 'CNH', 1, day, '2019-11-29',
                        'JPM GBI-EM China', lee,
                        f'Phase {i + 1}/10, local month-end proxy. September plan. '
                        'HKMA para 12 quotes about USD 3bn per month in onshore inflows. '
                        'CNH proxies CNY. Spot conversion unobserved.',
                        'by', kind='index_bond')
        row.update(amount=3000000000, unit='USD', usd_m=3000, scale_basis='estimate')
        out.append(row)
    # Profile month != month-end pricing. First month of November 2021 means
    # the first operational rebalance close is in October 2021.
    for i in range(36):
        day = local_end('CNH', 2021, i + 10)
        out.append(index_row(f'wgbi_cn_{i + 1}', 'CNH', 1, day, '2026-12-07',
                             'FTSE WGBI China', bis + '|' + old,
                             f'Phase {i + 1}/36. Local month-end before profile. BIS fn 7. '
                             'The 2020-09-24 plan said 12 months. Revision day not verified. '
                             'Retrospective only, CNH proxies CNY.', 'post', kind='index_bond'))
    for i in range(20):
        day = local_end('CNH', 2019, i + 3)
        out.append(index_row(f'bbg_cn_{i + 1}', 'CNH', 1, day, '2019-01-16' if i == 0 else '2019-11-29',
                             'Bloomberg Global Aggregate China', yue + '|' + lee,
                             f'Phase {i + 1}/20. Local month-end before profile. HKMA cites '
                             'USD 120bn over programme, no monthly allocation. CNH proxies CNY.',
                             'post' if i > 0 and day < date(2019, 11, 29) else 'by', kind='index_bond'))
    for i in range(10):
        day = local_end('INR', 2024, i + 6)
        out.append(index_row(f'jpm_in_{i + 1}', 'INR', 1, day, '2023-09-21',
                             'JPM GBI-EM India', INDIA + 'gbiem_audit.py',
                             f'Phase {i + 1}/10. +1 pp. Local month-end proxy. '
                             'Final profile dated 31 March, last local session 28 March. '
                             'USD 20–25bn full programme estimate only.',
                             'rule', INDIA + 'multi_index_audit.py|' + GRAVITY +
                             'research/countries/08_IND_India.md', kind='index_bond'))
    file = KOREA + 'wgbi_phase_in_schedule.csv'
    tranches = csv.DictReader(get(file, cache / 'kr_wgbi.csv').decode().splitlines())
    for r in tranches:
        day = local_end('KRW', 2026, int(r['tranche_number']) + 2)
        assert date.fromisoformat(r['profile_fixing_date']) < day < date.fromisoformat(r['profile_effective_start_date'])
        out.append(index_row('wgbi_kr_' + r['tranche_number'], 'KRW', 1, day, '2025-04-08',
                             'FTSE WGBI Korea', file,
                             f"Phase {r['tranche_number']}/8. Local close before {r['profile_effective_start_date']} "
                             f"profile. Basket fixed {r['profile_fixing_date']}. Original decision "
                             '2024-10-08 rescheduled. USD 40–55bn whole programme estimate.',
                             'rule', KOREA + 'wgbi_event_dates.csv|' + GRAVITY +
                             'research/countries/09_KOR_South_Korea.md', kind='index_bond'))
    out.append(index_row('jpm_ph', 'PHP', 1, date(2027, 1, 29), '2026-06-27',
                         'JPM GBI-EM Philippines', PHP,
                         'Inclusion starts. Joint DOF/BTr/BSP release summarised in public archive. '
                         'Commit bounds public date. Eligible principal is not a projected flow.',
                         'by', kind='index_bond'))
    for ccy, public, year, start, count, appendix, remark in [
        ('NGN', '2012-08-15', 2012, 10, 3, '4', 'Provider memo on 14 Aug, press 15 Aug.'),
        ('RON', '2013-01-16', 2013, 3, 3, '5', 'Local sovereign bonds added.'),
        ('COP', '2014-03-19', 2014, 5, 5, '1', 'Reweighting, five additional TES.'),
        ('CZK', '2017-02-22', 2017, 4, 3, '2', 'USD 3–6bn expected over whole transition.'),
    ]:
        for i in range(count):
            out.append(index_row(f'jpm_{ccy.lower()}_{i + 1}', ccy, 1,
                                 local_end(ccy, year, start + i), public, f'JPM GBI-EM {ccy}',
                                 BRONER, f'Phase {i + 1}/{count}. Appendix A.2.{appendix}. '
                                 f'Last local business day of stated implementation month. {remark}',
                                 'rule', kind='index_bond'))
    out.append(index_row('wgbi_mx', 'MXN', 1, local_end('MXN', 2010, 9), '2010-03-31',
                         'Citi WGBI Mexico', BRONER,
                         'Conditional eligibility announced. Last local close before the confirmed '
                         'October profile, Appendix A.2.3.', 'rule', kind='index_bond'))
    return out


def cross_border_equities(calendar):
    events = []
    for r in calendar:
        a = r['auction']
        if (a.year, a.month) in [(2018, 5), (2018, 8)]:
            assert a == local_end('CNH', a.year, a.month)
            events.append(index_row('msci_cn_' + a.strftime('%Y%m'), 'CNH', 1,
                                    a, r['signed_in_taipei'], 'MSCI EM China A entry',
                                    r['announcement'] + '|' + RBA_FOI,
                                    f"Effective {r['effective_open']} open. Last SSE close. "
                                    'A inclusion factor up 2.5 pp. RBA USD 17bn over two stages '
                                    'in a memo released only in 2025. CNH proxies CNY.'))
    vnm = (GIT + 'phanngoc/vn-stock-market-agent/26bb31f69fe3251f9ee65c169fcf55114b606c8d/'
           'docs/02-cau-truc-quy-dinh.md')
    events.append(index_row('ftse_vn_202609', 'VND', 1, date(2026, 9, 18), '2025-10-07',
                            'FTSE GEIS Vietnam', vnm + '|' + GRAVITY + 'research/countries/05_VNM_Vietnam.md',
                            'First stage. Friday before 21 Sep effective open. Conditional on March '
                            'review. Archive cites USD 1–1.5bn over programme, no stage amount.',
                            'rule'))
    return events


def build(cache):
    if __package__:
        from .indices_nikkei import nikkei
    else:
        from indices_nikkei import nikkei
    japan, components = nikkei(cache, index_row, get)
    events, calendar = taiwan(cache)
    events += ftse_taiwan(cache) + bonds(cache) + cross_border_equities(calendar) + japan
    events.sort(key=lambda row: (row['date'], row['event_id']))
    assert len({r['event_id'] for r in events}) == len(events)
    assert all((str(r['date']) < str(r['known_date'])) == (r['knowledge'] == 'post') for r in events)
    write('indices_schedule.csv', calendar)
    write('indices.csv', events, COLUMNS)
    write('indices_components.csv', components)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    build(parser.parse_args().cache)
