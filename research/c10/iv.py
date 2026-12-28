"""Public USD/JPY option indications for context. Never a feature or target.

python iv.py             validate frozen article observations and build coverage
python iv.py --extract   re-extract from public Exa search/fetch exports
python iv.py --verify-source    verify frozen rows against HTML where reachable

The daily dates returned by ranked search are not a census. Each frozen row
carries its own source URL. Reproduction uses those URLs because search ranks
change. The initial search used Exa web_search_exa (monthly 2017-26, up to
35 through 2021, up to 50 thereafter, plus 60-result year searches in 2022,
2024 and 2026). The query is SEARCH below, with unpadded month. The search
objective requested dated volatility tables with 東京時間, excluding RR-only
articles. Archive links were fetched with web_fetch_exa, including links
for dates with incomplete search highlights. Exports work/iv/verify-*.json
are JSON strings of batches of 12 fetched pages, starting each with
"# title" then "URL: <url>". latest.json is the final full article text.
No full articles are distributed. Missing dates remain missing.
"""
import argparse
import csv
import json
import re
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
CACHE = BASE / 'work' / 'iv'
SEARCH = 'site:fx.minkabu.jp/news "通貨オプション" "ボラティリティー" "USD/JPY" "1WK" "1MO" {year}年{month}月'
LIMIT_JST = datetime.fromisoformat('2026-12-17T09:54:02') + timedelta(hours=9)
FIELDS = ['date', 'quoted_jst', 'published_jst', 'usdjpy_1wk_pct', 'usdjpy_1mo_pct',
          'usdjpy_3mo_pct', 'post_bar', 'url']
ARTICLE = re.compile(r'https://fx\.minkabu\.jp/news/\d+')
PUB = re.compile(r'為替 (\d{4}/\d{2}/\d{2})\(([月火水木金土日])\) (\d{1,2}:\d{2})')
QUOTED = re.compile(r'東京時間\s*(\d{1,2}:\d{2})\s*現在')
# Require all four currency pairs, the exact tenor order and twelve
# adjacent numbers. Never pick up GBP/JPY in the second panel.
TABLE = re.compile(r'USD/JPY EUR/USD EUR/JPY GBP/USD' + ''.join(
    rf' {tenor} (\d+\.\d{{2}})(?: \d+\.\d{{2}}){{3}}' for tenor in ('1WK', '1MO', '3MO')
) + r'(?= |$)')


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split())


def parse(url, text):
    text = normalize(text)
    if '通貨オプション' not in text or 'ボラティリティ' not in text or 'MINKABU PRESS' not in text:
        return None
    stamp = PUB.search(text)
    tables, times = TABLE.findall(text), QUOTED.findall(text)
    if not stamp or len(set(tables)) != 1 or len(set(times)) != 1:
        return None
    day, weekday, tm = stamp.groups()
    published = datetime.strptime(day + ' ' + tm, '%Y/%m/%d %H:%M')
    if published > LIMIT_JST or '月火水木金土日'[published.weekday()] != weekday:
        return None
    quoted = datetime.strptime(day + ' ' + times[0], '%Y/%m/%d %H:%M')
    if not timedelta(0) <= published - quoted <= timedelta(hours=4):
        return None
    return (published.date().isoformat(), quoted.strftime('%H:%M'), published.strftime('%H:%M'),
            *tables[0], str(int(published.date() == LIMIT_JST.date())), url)


def extract():
    chosen, seen = {}, {}
    for p in sorted(CACHE.glob('verify-*.json')):
        for raw in re.split(r'\n(?=# [^\n]+\nURL: )', json.loads(p.read_text())):
            urls = re.findall(r'^URL: (https://fx\.minkabu\.jp/news/\d+)\s*$', raw, re.M)
            if len(urls) != 1:
                continue
            row = parse(urls[0], raw)
            if not row:
                continue
            assert seen.setdefault(row[-1], row) == row, row
            # Last qualifying quote retrieved, with publication time breaking ties.
            chosen[row[0]] = max(chosen.get(row[0], row), row)
    rows = sorted(chosen.values())
    last = normalize(json.loads((CACHE / 'latest.json').read_text()))
    assert rows[-1] == parse(ARTICLE.search(last).group(), last)
    rr = re.search(r'1カ月リスクリバーサル\(25デルタ\)は、([+-]?\d+\.\d+).*?(円コール・オーバー)', last)
    if rr:
        print('Final source article, 1M 25d RR context only', rr.groups())
    return rows


def verify_source(rows):
    from lxml import html
    from urllib.request import urlopen
    from time import sleep
    for row in rows:
        with urlopen(row[-1], timeout=15) as response:
            doc = html.fromstring(response.read().decode('utf-8'))
        content = ' '.join(doc.xpath('//body//text()[not(ancestor::script or ancestor::style)]'))
        assert parse(row[-1], content) == row, row[-1]
        sleep(0.5)


def write(path, fields, rows):
    with (BASE / path).open('w', encoding='utf-8', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(fields)
        out.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extract', action='store_true')
    parser.add_argument('--verify-source', action='store_true')
    args = parser.parse_args()
    if args.extract:
        rows = extract()
    else:
        with (BASE / 'iv.csv').open(encoding='utf-8') as f:
            reader = csv.reader(f)
            assert next(reader) == FIELDS
            rows = list(map(tuple, reader))
    assert rows and [r[0] for r in rows] == sorted({r[0] for r in rows})
    for row in rows:
        quote, pub = (datetime.fromisoformat(row[0] + 'T' + t) for t in row[1:3])
        assert quote <= pub <= LIMIT_JST and pub - quote <= timedelta(hours=4)
        assert int(row[6]) == int(pub.date() == LIMIT_JST.date())
        assert ARTICLE.fullmatch(row[-1]) and all(0 < float(v) < 100 for v in row[3:6])
    if args.verify_source:
        verify_source(rows)
    if args.extract:
        write('iv.csv', FIELDS, rows)
    past = [r for r in rows if r[6] == '0']
    now = [r for r in rows if r[6] == '1']
    assert len(now) == 1
    write('iv_coverage.csv', ['source', 'url', 'start', 'end', 'rows', 'notes'], [
        ['MINKABU PRESS USD/JPY option indications', 'https://fx.minkabu.jp/news/',
         past[0][0], past[-1][0], len(past),
         f'Irregular public snapshots via Exa, {sum(r[0] < "2025" for r in past)} before 2025. '
         'Last retrieved qualifying Tokyo quote per day. '
         '1W, 1M, 3M in vol points. Article URLs and quote and publication times in iv.csv. '
         'No assumed strike, delta or daily close. No gap filling. Context only.'],
        ['MINKABU PRESS USD/JPY post-bar snapshot', now[0][-1], now[0][0], now[0][0], 1,
         f'Tokyo reference {now[0][1]} JST, published {now[0][2]} JST. After the last completed '
         'spot bar and before the research cut. Excluded from estimation and scenarios.'],
    ])
    print(len(rows), rows[0], rows[-2:])


if __name__ == '__main__':
    main()
