"""Checks and public-archive search behind the D07 yuan event labels.

The hand review lives in t01_review.csv. All paths and counts can be rebuilt
without following story links. Only the scratch directory holds source material.
"""
import csv
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import io
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile
import zlib

import numpy as np
import pandas as pd
import requests

from news import headlines, wires
from sources import CODE, END, WORK, verify

ROOT = WORK / 't01'
REVIEW = CODE / 't01_review.csv'
ALLOWED = {'raw.githubusercontent.com', 'www.bis.org', 'home.treasury.gov', 'codeload.github.com'}
EN = (r'(?i)\b(yuan|renminbi|cny|cnh|rmb|pboc)\b|chin(a|ese).{0,40}(exchange.rate|currenc)'
      r'|(exchange.rate|currenc).{0,40}chin(a|ese)')
TV = re.compile('人民币汇率|汇率.*人民币|人民币.*升值|人民币.*贬值|人民币.*走强|汇率.*升值|升值.*人民币|有序升值')
BIS = re.compile(r'People.s bank of china|People.s bank of the People|bank of china \(PBO?C'
                 r'|Xiaochuan|Yi Gang|Gang Yi|Hu Xiao|Yi, Gang|Guo Shuqing|Pan Gongsheng'
                 r'|Zhou Xiao|Chen Yulu|PBOC|Liu Mingkang|Liu Shiyu|SAFE[ ,]', re.I)


def receipts():
    verify()
    paths = {}
    ROOT.mkdir(parents=True, exist_ok=True)
    for row in pd.read_csv(CODE / 't01_sources.csv').itertuples():
        key, url = row.archive, row.url
        assert Path(row.file).name == row.file and key not in paths
        if key == 'v7':
            paths[key] = wires()
            meta = json.loads(paths[key].with_suffix('.zip.meta').read_text())
            assert meta['sha256'] == row.sha256 and meta['url'] == url
            continue
        host = urlsplit(url)
        assert host.hostname in ALLOWED and host.scheme == 'https'
        out = paths[key] = ROOT / row.file
        if not out.exists():
            temp = out.with_suffix(out.suffix + '.part')
            with requests.get(url, stream=True, timeout=480, allow_redirects=False,
                              headers={'User-Agent': 'D07-public-research/1.0'}) as reply:
                if reply.status_code != 200:
                    raise ValueError(f'{row.file} HTTP {reply.status_code}')
                with temp.open('wb') as stream:
                    for chunk in reply.iter_content(2**20):
                        stream.write(chunk)
            with temp.open('rb') as f:
                actual = file_digest(f, 'sha256').hexdigest()
            if key != 'bis' and actual != row.sha256:
                raise ValueError(f'Changed archive {row.file}')
            meta = dict(file=row.file, url=url, sha256=actual,
                        fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
            out.with_suffix(out.suffix + '.meta').write_text(json.dumps(meta))
            temp.replace(out)
        with out.open('rb') as f:
            digest = file_digest(f, 'sha256').hexdigest()
        # The BIS updates the speeches collection in place. Check every cited
        # speech's normalized text even when the container has changed.
        if key == 'bis' and digest != row.sha256:
            print('BIS collection updated. Verifying individual speech pins.')
        else:
            assert digest == row.sha256, row.file
    return paths


def old_reuters(path, keep):
    """Read literal strings only. Never unpickle downloaded data."""
    expr = re.compile(EN.lower().replace('(?i)', '').encode())
    hints = (b'yuan', b'renminbi', b'cny', b'cnh', b'rmb', b'pboc', b'china', b'chinese')
    count = 0
    days = []
    with ZipFile(path) as z:
        for k in sorted(z.namelist()):
            if not k.endswith('.pkl'):
                continue
            day = k[-12:-4]
            lines = z.read(k).splitlines()
            days.append(day)
            for i, line in enumerate(lines):
                if not line.startswith((b"S'", b'S"')) or b'http' in line[:22]:
                    continue
                lower = line[2:-1].lower()
                if not any(h in lower for h in hints) or not expr.search(lower):
                    continue
                count += 1
                identifier = lines[i-6][2:-1].decode(errors='replace').split('idUS')[-1]
                if identifier in keep:
                    assert lines[i-3][2:-1].startswith(day.encode())
                    if identifier == 'TOE6BS07P20101229':
                        assert b'6:50PM UTC' in lines[i-3] and b'appreciation good' in line
                    keep[identifier].add(day)
    return f'{len(days):,} daily files, {days[0]}–{days[-1]}', f'{count:,} headline hits'


def television(path, keep):
    n, dates = 0, []
    with ZipFile(path) as z:
        for k in sorted(z.namelist()):
            day = re.search(r'新闻联播_(\d{8})\.md$', k)
            if day is None or day[1] < '20050101':
                continue
            dates.append(day[1])
            text = z.read(k).decode()
            n += sum(bool(TV.search(s)) for s in re.split('[。？！\n]+', text))
            for key in keep:
                if key in text:
                    keep[key].add(day[1])
    return (f'{len(dates):,} daily transcripts, {min(dates)}–{max(dates)}',
            f'{n:,} sentences or headings on the RMB rate')


def speeches(path, wanted):
    csv.field_size_limit(2**25)
    latest = ''
    with ZipFile(path) as z:
        data = csv.DictReader(io.TextIOWrapper(z.open('speeches.csv'), encoding='utf8', newline=''))
        for doc in data:
            day = doc['date'][:10]
            if not '2005-01-01' <= day <= '2026-09-28':
                continue
            latest = max(latest, day)
            if not BIS.search(f"{doc['description']} {doc['title']} {doc['author']}"):
                continue
            key = doc['url'].split('/')[-1]
            if key in wanted:
                pin, stamp = wanted.pop(key)
                assert pin == sha256(' '.join(doc['text'].split()).encode()).hexdigest()
                assert stamp == day
    assert not wanted and latest == '2026-09-28'
    return 'BIS speeches from 2005 through 28 Sep 2026', 'Individual text hashes for cited speeches'


def radar(path, keep):
    dates, seen = [], set()
    with ZipFile(path) as z:
        for k in sorted(z.namelist()):
            stamp = re.search(r'/output/(\d+)年(\d+)月(\d+)日/txt/(\d+)时(\d+)分.txt$', k)
            if stamp is None:
                continue
            t = datetime(*map(int, stamp.groups()))
            if t > datetime(2026, 12, 19, 6):   # UTC+8
                continue
            dates.append(t)
            provider = ''
            for line in z.read(k).decode().splitlines():
                if ' | ' in line and re.match(r'^[\w-]+ \|', line):
                    provider = line.split(' | ')[0]
                if not re.search('人民币|货币升值|汇率|有序升值', line):
                    continue
                title = re.sub(r'^\d+\. ', '', line.split(' [URL:')[0])
                if title in seen:
                    continue
                seen.add(title)
                for key in keep:
                    clock, name, token = key.split(' ')
                    if t.strftime('%H%M') == clock and name == provider and token in title:
                        keep[key].add(t.strftime('%Y%m%d'))
    return (f'{len(dates):,} TrendRadar snapshots, {min(dates):%Y%m%d}–{max(dates):%Y%m%d}',
            f'{len(seen):,} distinct RMB or exchange rate mentions')


def financialjuice(path, keep):
    days, n = set(), 0
    with ZipFile(path) as z:
        for k in z.namelist():
            if '/data/archive/' not in k or not k.endswith('.json'):
                continue
            for item in json.loads(z.read(k)):
                timestamp = item['published_at']
                if timestamp > '2026-12-19T06:00:00+08:00':
                    continue
                days.add(timestamp[:10])
                if re.search(EN, item['headline']):
                    n += 1
                    clock = timestamp[11:19]
                    if clock in keep:
                        keep[clock].add(timestamp[:10].replace('-', ''))
    return f'FinancialJuice, {min(days)}–{max(days)} SGT', f'{n:,} headline hits'


def archived_reports(keep):
    frame = headlines(EN, start='2005-01-01', end=END)
    for r in frame.loc[frame.article_id.isin(keep)].itertuples():
        keep[r.article_id].add(r.publication_day.strftime('%Y%m%d'))
    span = f'{frame.publication_day.min()}–{frame.publication_day.max()}'
    return f'Version 7 Reuters and Bloomberg, {span}', f'{len(frame):,} metadata hits'


def scan(paths):
    """The date, source identifier and rationale for each manual decision are versioned."""
    rows = pd.read_csv(REVIEW, dtype=str, keep_default_na=False)
    assert not rows.duplicated(['archive', 'source_day', 'locator']).any()
    counts = []
    for key, data in rows.groupby('archive'):
        matched = {name: set() for name in data.locator}
        if key.startswith('us'):
            # These static US Treasury PDFs were read manually using the
            # printed page and paragraph in the review. File hashes checked above.
            assert paths[key].read_bytes().startswith(b'%PDF')
            continue
        if key == 'bis':
            pins = {r.locator: (r.speech_sha256, r.source_day) for r in data.itertuples()}
            counts.append(speeches(paths[key], pins))
            continue
        if key == 'v7':
            counts.append(archived_reports(matched))
        elif key in ('rss', 'cn'):
            for item in json.loads(paths[key].read_text())['items']:
                if item['id'] not in matched:
                    continue
                if key == 'rss':
                    assert item['published'] == '2026-12-20T05:00:38Z'
                    assert 'orderly yuan appreciation' in item['summary'] and 'Han Wenxiu' in item['summary']
                    stamp = item['published']
                else:
                    stamp = item['time']
                    assert '中央财办分管日常工作的副主任' in item['content'] and '韩文秀' in item['content']
                matched[item['id']].add(stamp[:10].replace('-', ''))
        else:
            method = {'old': old_reuters, 'tv': television, 'tr': radar, 'fj': financialjuice}[key]
            counts.append(method(paths[key], matched))
        for r in data.itertuples():
            assert r.source_day.replace('-', '') in matched[r.locator], (key, r.locator, r.source_day)
    return rows, counts


def check_cnh_chart(path, offshore):
    """Validate the 2010 instrument label against BIS WP 446, p6, Graph 1.

    The quote file uses a misleading generic key. Two consecutive five-mark
    sequences in its offshore-labelled series reproduce the CNH path. No prices
    or horizon dates are interpolated from the figure.
    """
    anchor = '1 0 0 1 272.482 242.44 cm 0 0 m\n'
    for part in re.finditer(rb'\bstream\r?\n(.*?)\r?\nendstream', path.read_bytes(), re.S):
        try:
            drawing = zlib.decompress(part[1]).decode('latin1')
        except zlib.error:
            continue
        if anchor not in drawing:
            continue
        curve = drawing.split(anchor)[1].split('S ')[0].split('\nS\n')[0]
        dy = [0.] + [float(s.split()[-2]) for s in curve.splitlines() if s.endswith((' l', ' c'))]
        # PDF coordinates. Axis 6.05 at y=237.366, each 0.15 spans 21.489 points.
        level = 6.05 + (np.array(dy)[::-1] + 242.44 - 237.366) * .15 / 21.489
        assert len(level) == 832
        gaps = []
        for first, pos in [('2010-10-08', 29), ('2010-12-27', 85)]:
            q = offshore.loc[first:].iloc[:5].to_numpy()
            gaps.append(np.max(np.abs(q - level[pos:pos + 5])) * 1e4)
        assert max(gaps) < 5
        return max(gaps)
    raise ValueError('BIS WP 446 CNH vector missing')


def quotes(paths):
    raw = json.loads(paths['offshore'].read_text())
    assert raw['name'] == '离岸人民币' and raw['period'] == '1d' and '东方财富' in raw['source']
    bars = pd.DataFrame(raw['bars'], columns=['date', 'open', 'close', 'high', 'low', 'volume'])
    bars['date'] = pd.to_datetime(bars.date)
    offshore = bars.set_index('date').close.loc[:'2013']
    assert offshore.index[0] == pd.Timestamp('2010-08-23')
    on = pd.read_excel(paths['onshore'], index_col='日期').dropna(subset=['收盘价(元)']).sort_index()
    assert on['代码'].eq('USDCNY.IB').all() and on['名称'].str.contains('CFETS').all()
    onshore = on['收盘价(元)'].loc['2002':'2013']
    for px in (onshore, offshore):
        assert px.index.is_unique and px.index.is_monotonic_increasing and (px.index.weekday < 5).all()
    return onshore, offshore, check_cnh_chart(paths['check'], offshore)


if __name__ == '__main__':
    files = receipts()
    print(quotes(files)[-1], flush=True)
    print(scan(files)[1])
