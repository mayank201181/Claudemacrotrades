"""Japanese buyback authorisations from a pinned public TDnet archive.

python indices_buybacks.py /tmp/c29-jp

The cache is outside the repository. Download only daily public lists, authorisations,
changes, completion notices and monthly reports. No underlying
equity data are needed. The output preserves the date of publication of each limit.
"""
import argparse
import calendar
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import time
import unicodedata
from urllib.parse import quote

import QuantLib as ql
import requests


OUT = Path(__file__).resolve().parent
FROM = date(2026, 12, 28)
THROUGH = date(2027, 2, 27)
BASE = 'https://raw.githubusercontent.com/yukizi1113/tdnet/dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea/'
TREE = 'https://api.github.com/repos/yukizi1113/tdnet/git/trees/b54e4700599aa3892023cbf072e47bb30d937a71'
CALENDAR_SOURCE = 'https://raw.githubusercontent.com/lballabio/QuantLib/v1.44/ql/time/calendars/japan.cpp'
REGIONAL = {
    '2902': 'Nagoya', '3775': 'Nagoya', '2928': 'Sapporo', '9085': 'Sapporo',
    '7441': 'Fukuoka', '8560': 'Fukuoka', '9388': 'Fukuoka',
}
COLUMNS = (
    'event_id family kind ccy sign date known_date knowledge label amount unit '
    'foreign_share usd_m scale_basis source known_source note asset_class market '
    'metric_known proxy_share proxy_known programme_start programme_end board_day '
    'realised_shares realised_cash filing issue_pct flow_status gross_limit amount_type '
    'revision_date revision_source'
).split()


def compact(s):
    # Keep item numbers and running page counters separate from adjacent caps.
    s = re.sub('[①-⑳]', lambda m: '(' + m[0] + ')', s)
    s = re.sub(r'(?m)^ *\d{1,2} *\n\f', '', s)
    return ''.join(unicodedata.normalize('NFKC', s).replace('\u200b', '').split())


def category(title):
    t = compact(title)
    if not re.search('自己株(?:式|券)?(?:の|に係る|等の)?(?:市場)?(?:取得|買付)|自己の株式の取得|'
                     '自己株式立会外買付|自社株式の取得状況|自己株式の消却および取得枠設定', t):
        return ''
    if re.search('公開買付|信託|株主総会|譲渡制限付|新株予約権|特定の株主|優先株式|分配可能額|中国子会社|'
                 '従業員|役員|補足説明|補足資料|子会社が保有|自己株式の無償', t):
        return ''
    if re.search('終了|中止|中断|完了|取消', t):
        return 'done'
    if re.search('取得状況|取得の状況|取得実績|進捗|取得結果|買付結果|取得経過|市場買付', t):
        return 'progress'
    if re.search('変更|訂正|拡大|増額|延長|追加', t):
        return 'change'
    if re.search('立会外|ToSTNeT|取得予定', t):
        return 'batch'
    return 'decision'


def fetch(url, file):
    if not file.is_file():
        file.parent.mkdir(exist_ok=True, parents=True)
        for attempt in range(3):
            try:
                r = requests.get(url, timeout=50, allow_redirects=False)
                r.raise_for_status()
                assert r.status_code == 200
                assert file.suffix != '.pdf' or r.content.startswith(b'%PDF')
                file.write_bytes(r.content)
                time.sleep(0.45)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(3 * (attempt + 1))
    return file


def lists(cache, complete=True):
    manifest = json.loads(fetch(TREE, cache / 'tekigikaizi.json').read_bytes())
    assert manifest['sha'] == TREE.split('/')[-1]
    paths = [x['path'] for x in manifest['tree'] if re.fullmatch(r'20\d{6}(?:_Part\d+)?', x['path'])]
    assert len(paths) == 250

    def daily(directory):
        file = f'tekigikaizi/{directory}/manifest.json'
        obj = json.loads(fetch(BASE + file, cache / file).read_bytes())
        assert obj['date'] == directory[:8]
        return [dict(r, day=date.fromisoformat(obj['date']), kind=k)
                for r in obj['items'] if (k := EXTRA.get(r['file_id'], category(r['title'])))
                and r['status'] == 'uploaded']

    with ThreadPoolExecutor(3) as pool:
        rows = sorted((r for group in pool.map(daily, paths) for r in group),
                      key=lambda r: (r['day'], r['time'], r['file_id']))
    assert len(rows) == len({r['file_id'] for r in rows})
    if complete:
        return rows
    latest = {r['ticker']: r for r in rows}
    return [r for r in rows if r['kind'] != 'progress' or latest[r['ticker']] == r]


def url(row):
    path = row['github_path']
    assert path.startswith('tekigikaizi/' + row['day'].strftime('%Y%m%d'))
    assert path.endswith('.pdf') and '..' not in path
    return BASE + quote(path)


def doc(row, documents):
    file = documents / (row['file_id'] + '.pdf')
    txt = file.with_suffix('.txt')
    if not txt.exists():
        fetch(url(row), file)
        text = subprocess.check_output(['pdftotext', '-layout', str(file), '-'], timeout=60)
        txt.write_bytes(text)
    return re.sub(r'(?<=\d),(?=[\d株])', '', compact(txt.read_text(encoding='utf-8')))


# All magnitudes below are counts or currency units, never prices.
YEAR = r'((?:20[0-3]\d|令和[0-9]{1,2})年)'
MONTH = r'(\d{1,2})月'
DAY = r'(\d{1,2}|末|末尾)日'
STAMP = YEAR + MONTH + DAY
RANGE = re.compile(
    STAMP + r'※?(?:\([月火水木金土日](?:曜日)?\))?(?:より|~|から|乃至|‐|-|ー|〜|–|−|至)'
    r'(?:、以下のいずれか早い方の日まで\(1\))?(?:同年)?' + YEAR + '?' + MONTH + DAY)
PERIOD = re.compile(
    r'取得(?:する|し得る|可能|の|予定|対象|できる|の予定)?(?:期間|時期|日程|日)|'
    r'買付(?:け)?(?:期間|予定期間|時期)|(?:\(\d\)|[1-9][.、])期間')
UNITS = {'': 1, '十': 10, '百': 100, '千': 1000, '万': 10000, '億': 100000000, '兆': 10**12}
NUMBER = r'([0-9]+(?:\.[0-9]+)?[0-9.百万十千億兆]*)'
SHARES = re.compile(NUMBER + '株(?!式)')
YEN = re.compile(NUMBER + '(?:日本)?円')


def numeric(s):
    # Group low-order multipliers before each Japanese large unit. For example,
    # 8千2百万 is (8,000 + 200) × 10,000, not 8,000 + 2,000,000.
    n = 0
    parts = re.findall(r'([0-9.十百千]+)([万億兆]?)', s)
    if ''.join(a + b for a, b in parts) != s:
        return None
    for part, scale in parts:
        pieces = re.findall(r'(\d+(?:\.\d+)?)([十百千]?)', part)
        if ''.join(a + b for a, b in pieces) != part:
            return None
        n += sum(Decimal(t) * UNITS[u] for t, u in pieces) * UNITS[scale]
    if n != int(n):
        return None
    return int(n)


def ymd(y, m, d):
    year = int(y[2:-1]) + 2018 if y.startswith('令和') else int(y[:-1])
    month = int(m)
    day = calendar.monthrange(year, month)[1] if d.startswith('末') else int(d)
    return date(year, month, day)


def board(text, published):
    """Many disclosures also discuss the preceding authorisation."""
    candidates = []
    suffix = r'\)?(?:付け?|開催|開催された|開催いたしました|開催の|付の|の|、)?(?:当社|当行|臨時)?取締役会'
    for g in re.finditer(STAMP + suffix, text):
        try:
            day = ymd(*g.groups())
        except ValueError:
            continue
        if day <= published:
            candidates.append(day)
    if re.search('本日' + suffix + '|(?:当社|当行)の取締役会は、本日', text):
        candidates.append(published)
    return max(candidates, default=None)


@dataclass(frozen=True)
class Claim:
    start: date
    end: date
    shares: int
    yen: int
    pct: str


def pair(text):
    """Recover the authorised caps in the table directly preceding a date range."""
    counts = list(SHARES.finditer(text))
    costs = list(YEN.finditer(text))
    if not counts or not costs:
        return None
    def nearest(matches):
        capped = [m for m in matches if re.match(r'(?:\(|を|:)?上限', text[m.end():])]
        return (capped or matches)[-1]
    count, cost = nearest(counts), nearest(costs)
    if abs(count.start() - cost.start()) > 200:
        return None
    qty, yen = numeric(count[1]), numeric(cost[1])
    if not qty or not yen or qty < 1000 or not 10 <= yen / qty <= 400000:
        return None
    pct = ''
    m = re.search(r'(\d+(?:\.\d+)?)%', text[count.end():count.end() + 80])
    if m and Decimal(m[1]) <= 100:
        pct = m[1]
    return qty, yen, pct


def claims(r, text):
    if r['file_id'] in TRANSCRIPT:
        return [TRANSCRIPT[r['file_id']]]
    if r['kind'] == 'change' or '普通株' not in text:
        return []
    out = []
    amounts = []
    for m in RANGE.finditer(text):
        try:
            start = ymd(*m.groups()[:3])
            end = ymd(m[4] or m[1], m[5], m[6])
        except ValueError:
            continue
        before = text[max(0, m.start() - 350):m.start()]
        after = text[m.end():m.end() + 28]
        if not (PERIOD.search(before[-60:]) or PERIOD.match(after)) or start >= end:
            continue
        if re.search('取得期間の内|取得期間中|既に決議', before[-20:]):
            continue
        caps = pair(before)
        if '上限' not in before and not (
                r['kind'] == 'decision' and re.search('取得し得る|取得する株式', before)):
            caps = None
        if caps:
            amounts.append(caps)
        # Secondary-offering price determination periods are not buyback windows.
        if '決定日' in before[-25:] or 'いずれか' in after:
            continue
        if r['kind'] == 'decision' and start < r['day']:
            continue
        if caps:
            out.append(Claim(start, end, *caps))
        elif r['kind'] == 'decision' and '確定' in before:
            out.append((start, end))
    if len(amounts) == 1:
        out = [w if isinstance(w, Claim) else Claim(*w, *amounts[0]) for w in out]
    return list(dict.fromkeys(w for w in out if isinstance(w, Claim)))


def cumulative(text):
    """Use only explicitly cumulative figures. A monthly subtotal is insufficient."""
    matches = []
    for g in re.finditer('累計|累積|累算', text):
        part = text[g.end():g.end() + 130]
        q, c = SHARES.search(part), YEN.search(part)
        if not (q and c and '取得' in part and abs(q.start() - c.start()) <= 70):
            continue
        if re.search('上限|取得し得る|決議の内容', part[:max(q.end(), c.end()) + 6]):
            continue
        matches.append((numeric(q[1]), numeric(c[1])))
    return matches[0] if len(matches) == 1 else None


# Scanned, damaged or multi-column decision and amendment tables. Recheck these
# lines at the linked TDnet file IDs, using the right-hand or revised column.
# Each line is filing ID, printed opening, printed deadline, ordinary shares,
# maximum yen consideration and the stated percentage (dash if not used).
# Filing IDs encode an internal preparation date. The programme's public
# timestamp is taken exclusively from the dated publication list.
TRANSCRIPT = {}
for line in """
140120251224525356 20260105 20260324 7088300 15000050000 0.2
140120251224525797 20251119 20260228 131000 100000000 2.02
140120260105528225 20250515 20260331 4000000 1500000000 3.00
140120260105528308 20251106 20260430 3000000 1800000000 3.55
140120260114534036 20250501 20260430 130000000 150000000000 -
140120260512524018 20260513 20270131 146000000 300000000000 3.83
140120260611568426 20260612 20261130 350000 500000000 1.5
140120251217521161 20251014 20260320 352000 300000000 -
140120260114533398 20251107 20261031 29400000 10000000000 7.11
140120260115534617 20250916 20260630 560000 468000000 4.12
140120260128540187 20260116 20260128 300000 700000000 3.90
140120260202544669 20251117 20260331 65000000 300000000000 2.6
140120260204546712 20251112 20260514 55000000 150000000000 0.92
140120260210553215 20260210 20270209 310000 700000000 5.86
140120260212556303 20250516 20260331 2000000 3400000000 2.4
140120260210553432 20250411 20260331 250000 200000000 1.57
140120260216562497 20251117 20260930 2000000 2600000000 6.84
140120260219565632 20251222 20261221 250000 100000000 9.44
140120260226569920 20251112 20260514 90000000 250000000000 1.51
140120260310579186 20251117 20260930 6000000 15000000000 2.11
140120260331593846 20260401 20261130 64000000 350000000000 4.58
140120260501516021 20260205 20270129 20000000 60000000000 1.2
140120260512524822 20260515 20260930 9000000 40000000000 1.9
140120260513531438 20251117 20270131 9000000 27000000000 3.16
140120260514535663 20260216 20270131 500000 700000000 7.45
140120260515536950 20260518 20261029 7500000 30000000000 3.14
140120260514534720 20260216 20261130 900000 200000000 5.04
140120260515539044 20260130 20261211 4100000 820000000 13.37
140120260521543300 20260216 20260630 220000 300000000 1.88
140120260525546753 20260305 20260930 200000 35000000 0.98
140120260605563794 20251208 20261130 1300000 5000000000 3.79
140120260616571498 20260213 20261231 600000 600000000 6.1
140120260626582487 20260608 20261207 400000 800000000 3.51
140120260630585011 20260701 20261231 1520000 7000000000 9.9
140120260721596796 20260701 20270331 6000000 7200000000 9.6
140120260723597918 20260601 20261231 4000000 2000000000 21.02
140120260724599287 20251201 20261130 300000 200000000 1.85
140120260724599483 20260518 20270319 660000 1200000000 5.2
140120260729502092 20260518 20260930 35000000 200000000000 1.4
140120260730503494 20260515 20270331 1000000 3000000000 3.33
140120260730503409 20260525 20270524 5500000 17000000000 13.91
140120260731504827 20260803 20260831 190000 1000000000 2.31
140120260803506676 20260804 20270129 190000000 300000000000 2.7
140120260821524659 20261001 20270331 7710400 771040000 1.52
140120260924539668 20260817 20261230 12000000 20000000000 1.77
140120261105565338 20260805 20270804 610000000 1300000000000 5.18
140120260806511606 20260213 20261230 2000000 4000000000 2.41
140120260806511505 20260810 20261230 2500000 2000000000 1.88
140120260812518587 20260209 20270208 36000000 30000000000 5.1
140120260813518886 20260810 20261230 6250000 5000000000 4.70
140120260810517262 20260817 20261030 300000 75000000 1.5
140120260818522509 20260210 20270209 460000 1100000000 9.12
140120260825525826 20260521 20261223 1950000000 200000000000 6.9
140120260820523609 20260518 20270331 4500000 3000000000 1.4
140120260925540234 20260305 20261231 200000 35000000 0.98
140120261002545249 20260518 20270331 12000000 50000000000 5.16
140120261014550155 20260401 20270331 64000000 350000000000 4.58
140120261029558892 20260728 20270630 1000000 1000000000 7.55
140120261102563319 20261102 20270129 900000 700000000 3.16
140120261105566541 20260513 20270331 3250000 13000000000 2.84
140120261106568232 20261110 20270310 2000000 5000000000 1.129
140120261026556146 20260807 20270331 1500000 3550000000 2.45
140120261111574561 20261113 20270515 150000 120000000 2.3
140120261112576097 20260515 20270331 2100000 4000000000 2.6
140120261113578746 20260609 20270226 2000000 2000000000 6.10
140120261109570130 20260515 20270430 4000000 14000000000 16.9
140120261120583975 20260502 20270430 33663761 55000000000 5.06
140120261125586109 20261125 20271124 1000000 400000000 3.42
140120261125585750 20260317 20270316 6000000 10000000000 6.03
140120261202590788 20260515 20270331 9000000 48000000000 5.77
140120261209593546 20261130 20270129 600000 4000000000 1.52
140120261215596532 20260803 20270331 1450000 4350000000 10.72
140120261211595105 20260915 20270731 458000 687000000 6.21
140120261217598746 20260805 20270318 80000000 300000000000 2.82
""".strip().splitlines():
    filing, start, end, count, ceiling, pct = line.split()
    TRANSCRIPT[filing] = Claim(date.fromisoformat(start), date.fromisoformat(end),
                               int(count), int(ceiling), '' if pct == '-' else pct)


# Mixed titles. 8001 and 7203 include both tender and market methods.
# 4078 refers to a completed bond conversion alongside a fresh buyback.
EXTRA = {
    '140120251224525356': 'decision',  # 7182 market-only residual
    '140120260114534036': 'change',    # 7259 mixed mandate deadline and limit increased
    '140120260512524018': 'decision',  # 9433 market phase follows tender
    '140120260611568426': 'decision',
    '140120261029559324': 'done',      # 7984 Q3, completed 8 September
    '140120261022554746': 'done',      # 4078 H1, full approved count purchased
    '140120261224502305': 'change',    # 6806, correction to issued-share percentage
    '140120260121536793': '',          # named bilateral seller, 2588
    '140120260515536950': 'decision',  # policy change alongside a fresh buyback
    '140120260630585011': 'decision',
    '140120260731504827': 'decision',
    '140120260803506676': 'decision',
    '140120260924539668': 'change',
    '140120261105565338': 'change',
}

# A single release may retire an old window and announce its replacement.
REPLACEMENTS = {
    '140120251225526353': '20251226',
    '140120260203546239': '20260204',
    '140120260225569133': '20260226',
    '140120260423508993': '20260430',
    '140120260512527249': '20260513',
    '140120260918538906': '20260924',
    '140120261013549598': '20261014',
    '140120261118583026': '20270104',
}

# Read the completion section directly in image-only documents and where
# the cap or the original range is omitted or reproduced with a typo.
ENDED = {
    '140120260227572242': '20251119',  # 5033
    '140120260331594959': '20250515',  # 8508
    '140120260430514945': '20251106',  # 6088
    '140120261126586442': '20261120',  # 1379
    '140120260713592201': '20260515',  # 1812
    '140120260130543846': '20260202',  # 1942
    '140120260806512948': '20260612',  # 3479
    '140120260925539945': '20260810',  # 4275
    '140120260515538001': '20260312',  # 5132
    '140120261023555558': '20260608',  # 5592
    '140120260316582267': '20260218',  # 6413
    '140120260618573788': '20260522',  # 6413
    '140120261216597767': '20261119',  # 6413
    '140120260407599805': '20260323',  # 7066
    '140120260106529264': '20260106',  # 7068
    '140120260226570702': '20260105',  # 7182
    '140120260824524789': '20260824',  # 7966
    '140120260219565774': '20250502',  # 8053
    '140120260310579180': '20260304',  # 8361
    '140120260217563526': '20260202',  # 9507
    '140120260918538941': '20260803',  # 9507
    '140120260205548594': '20251017',  # 6098
    '140120261029559324': '20260416',  # 7984
    '140120261022554746': '20260701',  # 4078
    '140120260730502910': '20260521',  # 4063
    '140120261105565663': '20260601',  # 9310
    '140120261002545541': '20260515',  # 4544
    '140120261210594793': '20261102',  # 4620 (same trading window)
    '140120261202590938': '20260615',  # 3221
    '140120261126587208': '20261116',  # 5137
    '140120261021553878': '20260817',  # 1716
    '140120261130588685': '20261110',  # 7380
    '140120261217598521': '20261112',  # 4751
}
BLOCK_ONLY = {
    '140120261109568481',  # 4912, a later progress report confirms the remainder
    '140120260610567724',  # 6875, resumed next day by explicit issuer statement
    '140120260210553168',  # 8560, off-auction purchases only
}
MANUAL_CUMULATIVE = {
    '140120260105528225': (131_300, 63_760_800),
    '140120260331594959': (990_500, 499_973_000),
    '140120260324588068': (318_397_611, 999_999_552_401),  # 8058 §2. The correction is to §3 only.
    '140120260713592201': (6_904_400, 39_999_721_000),
    '140120260219565774': (17_714_775, 79_999_446_100),
    '140120261029559324': (17_797_000, 14_999_000_000),  # reported in JPY millions
    '140120261022554746': (1_520_000, 6_067_000_000),  # reported in JPY millions
    '140120261130589231': (128_327_550, 253_473_816_350),
    '140120261201590073': (16_146_200, 51_463_077_579),
    '140120261203591201': (3_562_000, 8_634_241_200),
    '140120261207592338': (3_292_900, 5_629_090_400),
    '140120261209593546': (91_100, 562_519_997),
    '140120261202590390': (145_800, 80_832_100),
    '140120261130588685': (2_000_000, 4_316_135_379),
    '140120261217598521': (9_109_600, 11_999_975_100),
    '140120261126587208': (339_000, 99_981_100),
    '140120261130589146': (3_140_500, 2_640_908_700),
    '140120261130588279': (783_800, 838_848_500),
}
PROGRESS_ONLY = {
    '140120261202590376': '20260401',  # 6098, scanned
    '140120261130589146': '20260810',  # 8508, scanned
    '140120261130589231': '20260804',  # 8001, includes tender
    '140120261201590073': '20261116',  # 8306, totals shown on settlement basis
}
MANUAL_BOARD = {
    '140120260331593846', '140120260512524822', '140120260806511505',
    '140120260810517262', '140120261106568232', '140120261111574561',
}
# Where both the first and a subsequent resolution are given, use the first one.
ORIGINAL_BOARD = {
    '140120260105528225': '20250514', '140120260106529265': '20250806',
    '140120260109531297': '20250425',
}
# Direct reading of the board table. Some reports describe the authorised
# number of ordinary shares or consideration without repeating the suffix
# "maximum" after both numbers. 8058 also mentions a completed prior tender.
BOARD_TABLE = {
    '140120251224525396', '140120251224525797', '140120260105528225',
    '140120260105528308', '140120260106529265', '140120260106529341',
    '140120261022554479',
}
EXCHANGE = ql.Japan()


def executable(day, step):
    """Map a printed eligibility boundary to the next or previous TSE session."""
    assert step in (-1, 1)
    while not EXCHANGE.isBusinessDay(ql.Date(day.day, day.month, day.year)):
        day += timedelta(days=step)
    return day


def eligible(claim):
    start = claim.start
    # 8001 earmarked up to half the authorisation for the 4 Aug–1 Sep tender.
    # The market leg was eligible only after the tender period.
    if (claim.start, claim.end, claim.shares) == (date(2026, 8, 4), date(2027, 1, 29), 190_000_000):
        start = date(2026, 9, 2)
    # 9433 specifically announced 2 July as the first market purchase date.
    if (claim.start, claim.end, claim.shares) == (date(2026, 5, 13), date(2027, 1, 31), 146_000_000):
        start = date(2026, 7, 2)
    return executable(start, 1), executable(claim.end, -1)


def ordinary(decisions):
    """Yield reported dates independent of subsequent trading or performance."""
    for row, text, found in decisions:
        fid = row['file_id']
        category = row['kind']
        if category in ('decision', 'change', 'batch'):
            for claim in found:
                # Batch reports often reproduce the standing authorisation
                # alongside realised volumes. Require a prospective decision.
                if category in ('batch', 'decision') and claim.start < row['day']:
                    continue
                yield row, text, claim, 'exact' if category != 'batch' or (
                    '決定' in row['title'] or '取得枠' in row['title']) else 'by'
        elif fid in REPLACEMENTS:
            selected = [c for c in found if c.start == date.fromisoformat(REPLACEMENTS[fid])]
            assert len(selected) == 1, fid
            yield row, text, selected[0], 'exact'


@dataclass
class Schedule:
    row: dict
    claim: Claim
    knowledge: str
    board_day: date | None
    method: str
    revised: dict | None = None
    reason: str = ''
    update: tuple | None = None
    progress: tuple | None = None
    last_report: dict | None = None
    correction: dict | None = None

    @property
    def limit(self):
        return self.update or (self.row, self.claim)

    def retire(self, row, reason):
        if self.revised is None:
            self.revised, self.reason = row, reason


def route(row, text):
    if row['file_id'] in ('140120260803506676', '140120260512524018', '140120261105565338',
                         '140120251224525396', '140120260114534036', '140120260423508993'):
        return 'aggregate includes tender'
    if row['file_id'] == '140120260821524659':
        return 'market leg only'
    if re.search('立会外|ToSTNeT', text, flags=re.I):
        return 'block auction possible'
    if re.search('市場買付|市場での買付|市場内買付|市場での取得|立会市場|市場取引|市場における', text):
        return 'market'
    return 'unspecified'


def as_reported(row, text, claim, evidence):
    if row['file_id'] in ORIGINAL_BOARD:
        decided = date.fromisoformat(ORIGINAL_BOARD[row['file_id']])
    elif row['file_id'] in MANUAL_BOARD:
        decided = row['day']
    else:
        decided = board(text, row['day'])
    if decided and decided > claim.start:
        decided = None
    return Schedule(row, claim, evidence, decided, route(row, text))


def valid_reference(row, text, claim):
    """Supplement a missing decision only from a prospective explicit cap."""
    if not claim.start <= row['day'] < claim.end:
        return False
    if row['file_id'] in BOARD_TABLE:
        return True
    if row['ticker'] == '7296' and claim.start == date(2026, 5, 14):
        return False  # tender-only offer
    if '公開買付' in text and not re.search('市場買付|市場での買付', text):
        return False
    for pattern, n in [(SHARES, claim.shares), (YEN, claim.yen)]:
        if not any(numeric(m[1]) == n and '上限' in text[max(0, m.start() - 12):m.end() + 10]
                   for m in pattern.finditer(text)):
            return False
    return True


def compile_windows(records):
    # Separate disclosures of the same initial board resolution occasionally
    # cite weekend rather than session endpoints. Match by first executable day.
    windows = defaultdict(list)
    numbers = Counter()
    for r, t, found in records:
        fid, ticker, day = r['file_id'], r['ticker'], r['day']
        numbers[r['kind']] += 1
        for row, text, c, evidence in ordinary([(r, t, found)]):
            first, last = eligible(c)
            key = ticker, first
            if first > THROUGH or last < first or last < day:
                continue
            entries = windows[key]
            notice = as_reported(row, text, c, evidence)
            if not entries:
                if first < day:
                    notice.knowledge = 'by'
                entries.append(notice)
                continue
            current = entries[-1]
            if current.revised and last <= day:
                # A notice shortening an exhausted window to that same day's
                # date creates no new prospective deadline.
                continue
            if current.claim.end != c.end:
                # Deadlines before amendment remain in the dated ledger.
                if row['kind'] != 'change':
                    raise ValueError(f'Unclassified deadline revision in {fid}')
                current.retire(row, 'deadline revised')
                notice.board_day = current.board_day
                entries.append(notice)
            elif r['kind'] == 'change':
                if current.revised is not None:
                    # A fresh authorisation may reactivate a spent programme.
                    entries.append(notice)
                else:
                    current.update = (row, c)
                    if fid in MANUAL_CUMULATIVE:
                        current.progress = (row, *MANUAL_CUMULATIVE[fid])
            elif current.knowledge == 'by' and current.row['day'] == day and evidence == 'exact':
                entries[-1] = notice
        if fid == '140120261224502305':
            # The correction changes the percentage only. The count and cash
            # cap in the 23 December resolution remain the same.
            w = windows[(ticker, date(2027, 1, 12))][-1]
            assert w.claim.shares == 1_100_000 and '3.42%' in t
            w.correction = r
        if r['kind'] not in ('progress', 'done') or fid in BLOCK_ONLY:
            continue
        matches = {}
        for c in found:
            first, last = eligible(c)
            key = ticker, first
            if first > day or (fid in REPLACEMENTS and c.start == date.fromisoformat(REPLACEMENTS[fid])):
                continue
            if (key not in windows and r['kind'] == 'progress' and len(found) == 1
                    and valid_reference(r, t, c)):
                windows[key].append(as_reported(r, t, c, 'by'))
            if key in windows and eligible(windows[key][-1].claim)[1] == last:
                matches[key] = c
        if fid in ENDED or fid in PROGRESS_ONLY:
            printed = date.fromisoformat(ENDED.get(fid) or PROGRESS_ONLY[fid])
            # Two issuers disclosed a tender period ahead of market purchases.
            key = next((k for k, entries in windows.items() if k[0] == ticker and
                        entries[-1].claim.start == printed), None)
            if key:
                matches[key] = windows[key][-1].limit[1]
        if not matches:
            continue
        for key, reference in matches.items():
            active = windows[key][-1]
            if active.revised:
                continue
            active.last_report = r
            limit = active.limit[1]
            if (r['kind'] == 'progress' and len(found) == 1 and valid_reference(r, t, reference)
                    and reference.shares >= limit.shares and reference.yen >= limit.yen
                    and (reference.shares, reference.yen) != (limit.shares, limit.yen)):
                # The monthly report can document a split or a larger cap even
                # where the archive lacks the original change notice.
                active.update = r, reference
                limit = reference
            if len(matches) == 1:
                total = MANUAL_CUMULATIVE.get(fid, cumulative(t))
                if (total and all(v is not None for v in total) and
                        0 <= total[0] <= limit.shares and 0 <= total[1] <= limit.yen and
                        (total == (0, 0) or min(total) > 0)):
                    if not active.progress or total[1] >= active.progress[2]:
                        active.progress = (r, *total)
            if r['kind'] == 'done' and day < eligible(active.claim)[1]:
                active.retire(r, 'early completion or withdrawal')
    return windows, numbers


def latest_notice(w):
    return max([r for r in (w.row, w.last_report, w.limit[0]) if r],
               key=lambda r: (r['day'], r['time'], r['file_id']))


def stale(w):
    # A status check for the forward calendar only, never an ex-post
    # restriction on historical dates. The archive has gaps in September.
    return (not w.revised and eligible(w.claim)[1] >= FROM and
            latest_notice(w)['day'] < date(2026, 11, 1))


def event_rows(windows):
    for (ticker, opening), entries in sorted(windows.items()):
        for i, w in enumerate(entries):
            r, c = w.row, w.claim
            _, deadline = eligible(c)
            periods = [('end', deadline)]
            if i == 0 and r['day'] <= opening:
                periods.append(('start', opening))
            for which, trading_day in periods:
                if trading_day > THROUGH:
                    continue
                is_end = which == 'end'
                revision = w.revised if is_end else None
                status = 'cancelled' if revision else 'scheduled'
                if is_end and stale(w):
                    status = 'unconfirmed'
                metric, limits = (w.limit if is_end and trading_day >= FROM and not revision
                                  else (r, c))
                note = [
                    f"TDnet {r['time']} JST.",
                    'Authorisation ceiling. Timing and execution discretionary.',
                    f'Channel {w.method}.',
                ]
                if ticker in REGIONAL:
                    note.append(f'{REGIONAL[ticker]} venue. No Tokyo ticker assigned.')
                if c.start != opening or c.end != deadline:
                    note.append('Adjusted to available Japanese exchange sessions.')
                if r['file_id'] == '140120260803506676':
                    note.append('Market leg after tender through 1 Sep. Aggregate cap includes tender.')
                if r['file_id'] == '140120260512524018':
                    note.append('Market leg starts 2 Jul after tender settlement.')
                if r['file_id'] == '140120260821524659':
                    note.append('Excludes private sale. Pre-consolidation units.')
                if w.correction:
                    note.append('Issued-share percentage corrected on 24 Dec. Limits unchanged.')
                if status == 'unconfirmed':
                    note.append('No matching report since October. May already be spent.')
                if revision:
                    note.append(f"Retired on {revision['day']} following {w.reason}.")
                yield {
                    'event_id': f"jp_buyback_{which}_{ticker}_{r['file_id']}",
                    'family': 'equity', 'kind': f'buyback_{which}', 'ccy': 'JPY',
                    'sign': 0 if revision else (-1 if is_end else 1),
                    'date': trading_day, 'known_date': r['day'], 'knowledge': w.knowledge,
                    'label': f"{r['company']} | {ticker}" +
                             (f' | {REGIONAL[ticker]}' if ticker in REGIONAL else ''),
                    'amount': limits.shares, 'unit': 'shares', 'scale_basis': 'gross',
                    'source': url(metric) + '|' + CALENDAR_SOURCE +
                              ('|' + url(w.correction) if w.correction else ''),
                    'known_source': ((url(r) + '|') if r != metric else '') +
                                    BASE + r['github_path'].rsplit('/', 1)[0] + '/manifest.json',
                    'note': ' '.join(note), 'asset_class': 'equity', 'market': '' if ticker in REGIONAL else ticker + '.T',
                    'metric_known': metric['day'], 'programme_start': c.start, 'programme_end': c.end,
                    'board_day': w.board_day, 'filing': r['file_id'],
                    'issue_pct': '3.42' if w.correction else limits.pct,
                    'flow_status': status, 'gross_limit': limits.yen,
                    'amount_type': 'shares authorised',
                    'revision_date': revision['day'] if revision else '',
                    'revision_source': url(revision) if revision else '',
                }


def window_rows(windows):
    """Audit table. Later status figures never enter the historical event ledger."""
    for (ticker, opening), entries in sorted(windows.items()):
        for w in entries:
            r, c = w.row, w.claim
            report, qty, cash = w.progress or (None, '', '')
            last, now = w.limit
            end = eligible(c)[1]
            yield {
                'market': '' if ticker in REGIONAL else ticker + '.T', 'code': ticker,
                'regional_venue': REGIONAL.get(ticker, ''), 'company': r['company'],
                'filing': r['file_id'],
                'known_date': r['day'], 'jst': r['time'], 'knowledge': w.knowledge,
                'source': url(r), 'board_day': w.board_day,
                'programme_start': c.start, 'programme_end': c.end,
                'first_session': opening, 'last_session': end, 'method': w.method,
                'shares_at_notice': c.shares, 'yen_at_notice': c.yen,
                'latest_shares': now.shares, 'latest_yen': now.yen,
                'limit_known': last['day'], 'limit_source': url(last) if last != r else '',
                'last_notice': latest_notice(w)['day'],
                'last_filing': latest_notice(w)['file_id'],
                'realised_shares': qty, 'realised_cash': cash,
                'progress_disclosed': report['day'] if report else '',
                'progress_source': url(report) if report else '',
                'cash_precision_jpy': (1_000_000 if report and report['file_id'] in
                                       ('140120261022554746', '140120261029559324') else ''),
                'status': w.reason or ('expired' if end < FROM else
                                       'unconfirmed' if stale(w) else 'no early close identified'),
                'revision_date': w.revised['day'] if w.revised else '',
                'revision_source': url(w.revised) if w.revised else '',
            }


def write(path, rows, columns):
    with path.open('w', newline='', encoding='utf-8') as fp:
        writer = csv.DictWriter(fp, columns, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cache', type=Path)
    ap.add_argument('--documents', type=Path)
    args = ap.parse_args()
    docs = args.documents or args.cache / 'japan'
    manifest = lists(args.cache, complete=True)
    assert set(TRANSCRIPT) <= {r['file_id'] for r in manifest}

    def read(r):
        t = doc(r, docs)
        return r, t, claims(r, t)

    with ThreadPoolExecutor(3) as pool:
        windows, numbers = compile_windows(pool.map(read, manifest))
    events = sorted(event_rows(windows), key=lambda e: (e['date'], e['event_id']))
    ledger = list(window_rows(windows))
    assert len({e['event_id'] for e in events}) == len(events)
    assert all(e['known_date'] <= e['date'] and e['metric_known'] <= e['date'] for e in events)
    write(OUT / 'indices_buybacks.csv', events, COLUMNS)
    write(OUT / 'indices_buybacks_windows.csv', ledger, list(ledger[0]))
    print('TDnet releases examined', numbers)
    print('Distinct authorisations and deadlines', len(windows), len(ledger))
    print('Scheduled sessions', Counter((e['kind'], e['flow_status']) for e in events))
    print('Upcoming', Counter((e['kind'], e['flow_status']) for e in events if e['date'] >= FROM))


if __name__ == '__main__':
    main()
