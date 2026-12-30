"""Japan. Read public MoF releases and the published BoJ Board presentation.

Run from research/d12 after sourcing code/env.sh. Historic FY labels refer to
April–March. The event date uses the full initial issuance plan, NOT the
sometimes earlier by-maturity release. D10 carries explicit Cabinet sources.
"""
import html
import json
import re
import subprocess
import unicodedata as ud
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pandas as pd
import requests
from hashlib import sha256
from datetime import datetime, timezone

from sources import CACHE, END, TABLES, fetch, read_git, verify
from news import headlines, URL as WIRE_URL

MOF = 'https://www.mof.go.jp/'
INTEREST = 'english/policy/jgbs/reference/interest_rate/'
HISTORY = 'jgbs/issuance_plan/history.htm'
PLAN = 'english/policy/jgbs/debt_management/plan/'
FY27 = 'policy/budget/budger_workflow/budget/fy2027/index.html'
D10 = 'b02281d02cef6b4d55212afa5a958dc34f024bd7'
KOEDA = 'https://www.bis.org/speeches/20261020-economic-activity-prices-and-monetary-policy-japan.pdf'


def clean(s):
    return ' '.join(ud.normalize('NFKC', html.unescape(re.sub('<[^>]+>', ' ', s))).split())


def pdf_text(path):
    return ud.normalize('NFKC', subprocess.check_output(
        ['pdftotext', '-layout', str(path), '-'], stderr=subprocess.DEVNULL
    ).decode('utf-8'))


def japanese_date(txt):
    era, year, month, day = re.findall(r'(平成|令和)(元|\d+)年(\d+)月(\d+)日', clean(txt))[-1]
    return pd.Timestamp((1988 if era == '平成' else 2018) + int(year.replace('元', '1')),
                        int(month), int(day))


def history():
    """Read dates from the visible MoF row. Filenames can misstate the month."""
    path = fetch('t2_archive.html', MOF + HISTORY)
    dates = {}
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', path.read_text(), re.S | re.I):
        cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S | re.I)
        if len(cells) < 2 or 'fy20' not in row:
            continue
        items = []
        for cell in cells[:2]:
            first = [li for li in re.findall(r'<li[^>]*>(.*?)</li>', cell, re.S | re.I)
                     if '当初' in clean(li) and '変更' not in clean(li)]
            if not first:
                break
            x, = first
            href = re.search('href="([^"]+)"', x)[1]
            if int(re.search(r"fy(20[0-9]+)",href)[1]) < 2006:
                break
            items.append((japanese_date(x), 'jgbs/issuance_plan/' + href.removeprefix('./')))
        if len(items) < 2:
            continue
        (date, full), (caldate, calendar) = items
        fy = int(re.search(r'fy(20\d+)', full)[1])
        if 2006 <= fy <= 2025:
            assert f'fy{fy}' in calendar
            dates[fy] = date, caldate, calendar
    assert sorted(dates) == list(range(2006, 2026))
    return dates


def calendar_total(item):
    """Prior initial vs current initial. Columns shift with supplementaries."""
    fy, (date, caldate, calendar) = item
    path = fetch(f't2_fy{fy}.pdf', MOF + calendar)
    text = pdf_text(path)
    totals = [re.findall(r'\d{3}\.\d', line) for line in text.splitlines()
              if '計' in line and re.search(r'\d{3}\.\d', line)]
    prior, *other = totals[0]
    return fy, date, caldate, float(prior), float(other[-1]), MOF + calendar


def budgets():
    verified = pd.read_csv(BytesIO(read_git(D10, 'research/d10/code/t08_announcements.csv')),
                           parse_dates=['date']).query("type == 'Cabinet'").set_index('date')
    ref = {}
    for fy in range(2021, 2027):
        chapter = '2-2' if fy == 2026 else '1-2'
        ref[fy] = (MOF + f'english/policy/jgbs/publication/debt_management_report/{fy}/'
                   f'esaimu{fy}-{chapter}.pdf')
        doc = clean(pdf_text(fetch(f't2_mof{fy}.pdf', ref[fy]))).replace('December,', 'December')
        stamp = verified.index[verified.index.year == fy-1].item().strftime('%B %-d, %Y')
        assert (f'On {stamp}, the Japanese government publicly announced the JGB Issuance Plan '
                f'for FY{fy} in line with a Cabinet decision on the draft FY{fy} government budget') in doc
    direct = headlines('Japan cabinet approves', '2019-12-20', '2019-12-20')
    assert verified.loc['2019-12-20', 'locator'].split()[-1] in set(direct.article_id)
    with ThreadPoolExecutor(3) as pool:
        rows = sorted(pool.map(calendar_total, history().items()))
    # Same row for FY26, reported in bn in the English summary.
    ref26 = PLAN + 'issuanceplan251226.pdf'
    t26 = clean(pdf_text(fetch('t2_fy2026.pdf', MOF + ref26)))
    assert '172,300.0 178,700.0 168,500.0' in t26
    dec26 = verified.index[verified.index.year == 2025].item()
    rows.append((2026, dec26, dec26, 172.3, 168.5, MOF + ref26))
    page = clean(fetch('t2_budget.html', MOF + FY27).read_text())
    dec27 = japanese_date(re.search('政府案閣議決定.{0,22}', page)[0])
    assert dec27 == END
    landing = fetch('t2_plan.html', MOF + PLAN + '20261225.html').read_text()
    assert 'December 25, 2026' in clean(landing)
    for doc in ('calendar', 'issuanceplan'):
        assert doc + '261225.pdf' in landing
        file = fetch('t2_' + doc + '.pdf', MOF + PLAN + doc + '261225.pdf')
        txt = clean(pdf_text(file))
        if doc == 'calendar':
            assert 'Total 168.5 166.6 168.5' in txt
            assert 'TBs 40.8 40.2 44.8' in txt
        else:
            assert '180,692.0 181,948.3 189,027.0' in txt
            assert '168,500.0 166,600.0 168,500.0' in txt
    rows.append((2027, dec27, dec27, 168.5, 168.5, MOF + PLAN + 'calendar261225.pdf'))

    out = []
    for fy, date, caldate, previous, current, url in rows:
        if date in verified.index:
            source = ref.get(fy, verified.loc[date, 'url'])
            evidence = ('Cabinet | Debt Management Report ch. 2' if fy in ref
                        else 'Cabinet | D10 ' + verified.loc[date, 'locator'])
        elif fy == 2018:
            assert date == pd.Timestamp('2017-12-22')
            article = '6c880c588640fdc2db7f259f167a3f3389180eccc21aef1a769dbe69af56251a'
            hit = headlines('Japan cabinet approves.*FY2018/19', date, date)
            assert article in set(hit.article_id)
            source = WIRE_URL
            evidence = 'Cabinet | Reuters ' + article
        elif date == dec27:
            source = MOF + FY27
            evidence = 'Cabinet | 政府案閣議決定'
        else:
            source = MOF + HISTORY
            evidence = 'MoF full initial plan date | Cabinet date unconfirmed'
        if out:
            assert previous == out[-1]['initial_tn'], fy
        out.append(dict(fiscal_year=fy, date=date, calendar_publication=caldate, previous_initial_tn=previous,
                        initial_tn=current, change_tn=round(current - previous, 1),
                        direction='up' if current > previous else 'down' if current < previous else 'flat',
                        include_december=date.month == 12, date_evidence=evidence,
                        date_url=source, calendar_url=url))
    result = pd.DataFrame(out)
    assert len(result) == 22 and result.include_december.sum() == 20
    result.to_csv(TABLES / 't2_calendar.csv', index=False)
    return result


def fy27():
    """Transcribed from the detailed calendar and financing tables, ¥tn."""
    rows = [
        ('40y', 1.8, 1.8, 1.8), ('30y', 7.2, 7.2, 7.2), ('20y', 8.4, 8.4, 8.4),
        ('10y', 31.2, 31.2, 31.2), ('5y', 30, 30, 30), ('2y', 33.6, 33.2, 31.2),
        ('Treasury bills', 40.8, 40.2, 44.8), ('10y inflation-indexed', 1, 1, 1),
        ('Climate 5y', .5, .5, .6), ('Climate 10y', .5, .5, .6),
        ('Liquidity enhancement', 13.5, 12.6, 11.7),
        ('Calendar base', 168.5, 166.6, 168.5), ('Non-price II', 5.049, 4.4195, 4.392),
        ('Inter-year adjustment', 1.243, .3406, .635), ('Households', 5.9, 10.5882, 15.5),
        ('Total', 180.692, 181.9483, 189.027),
    ]
    f = pd.DataFrame(rows, columns=['category', 'FY26_initial', 'FY26_second_supp', 'FY27_initial']).set_index('category')
    assert f.iloc[:11].sum().round(4).eq(f.loc['Calendar base']).all()
    assert f.iloc[11:15].sum().round(4).eq(f.loc['Total']).all()
    f['change_vs_initial'] = (f.FY27_initial - f.FY26_initial).round(4)
    f['change_vs_supp'] = (f.FY27_initial - f.FY26_second_supp).round(4)
    f['url'] = [MOF + PLAN + 'calendar261225.pdf'] * 11 + [MOF + PLAN + 'issuanceplan261225.pdf'] * 5
    f.to_csv(TABLES / 't2_fy27.csv')


def boj():
    """Public BoJ board member speech at BIS. Chart 19 is an image, read directly."""
    path = CACHE / 't2_koeda.pdf'
    if not path.exists():
        r = requests.get(KOEDA, timeout=60, allow_redirects=False)
        assert r.status_code == 200 and r.content.startswith(b'%PDF')
        path.write_bytes(r.content)
        path.with_suffix('.pdf.meta').write_text(json.dumps(dict(
            file=path.name, url=KOEDA, sha256=sha256(r.content).hexdigest(),
            fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
    receipt = json.loads(path.with_suffix('.pdf.meta').read_text())
    assert receipt['url'] == KOEDA and sha256(path.read_bytes()).hexdigest() == receipt['sha256']
    txt = clean(pdf_text(path))
    assert 'Until January-March 2027' in txt and '200 billion yen each calendar quarter' in txt
    assert 'Chart 19' in txt
    path_tn = {'2024 Jul': 5.7, '2024 Aug–Sep': 5.3, '2024 Q4': 4.9,
               '2025 Q1': 4.5, '2025 Q2': 4.1, '2025 Q3': 3.7, '2025 Q4': 3.3,
               '2026 Q1': 2.9, '2026 Q2': 2.7, '2026 Q3': 2.5, '2026 Q4': 2.3, '2027 Q1': 2.1}
    table = pd.Series(path_tn, name='approx_monthly_JPY_tn').to_frame()
    table['change_tn'] = table.approx_monthly_JPY_tn.diff().round(1)
    table['source'] = KOEDA + ' (Chart 19)'
    table.to_csv(TABLES / 't2_boj_path.csv', index_label='purchase_period_not_announcement')


def rates():
    """MoF curve, after D10 t08.jgbs. Keep holes explicit."""
    qa = fetch('t2_qa.htm', MOF + INTEREST + 'qa.htm')
    assert '9:30 a.m. on the next business day' in clean(qa.read_text())
    tab = []
    for nm, suffix in [('all', 'historical/jgbcme_all.csv'), ('dec', 'jgbcme.csv')]:
        f = fetch('t2_' + nm + '.csv', MOF + INTEREST + suffix)
        x = pd.read_csv(f, encoding='cp932', skiprows=1, na_values='-')
        x.index = pd.to_datetime(x.Date, format='%Y/%m/%d', errors='coerce')
        tab.append(x.loc[x.index.notna(), ['2Y', '10Y', '30Y']])
    x = pd.concat(tab).sort_index(kind='stable')
    x = x.loc[~x.index.duplicated(keep='last')].loc['2003':'2026-12-24']
    assert x.index.max() == pd.Timestamp('2026-12-24') and x.notna().all().all()
    x['10s30s'] = (x['30Y'] - x['10Y']).round(3)
    tail = x.reindex(pd.date_range('2026-12-22', END))
    assert tail.iloc[:3].notna().all().all() and tail.iloc[3].isna().all()
    tail.to_csv(TABLES / 't2_marks.csv', index_label='Tokyo_date', na_rep='unknown')
    return x


if __name__ == '__main__':
    verify()
    print(rates().tail())
    print(budgets().iloc[:, :7].to_string())
    fy27()
    boj()
