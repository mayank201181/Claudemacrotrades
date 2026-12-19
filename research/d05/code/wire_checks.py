"""Check every dated headline against the public archives and both price ledgers.

The headline and status columns are a manually coded reading of published titles.
Only the archive URLs in the source manifests are downloaded. Individual wire
permalinks are retained solely as metadata for identifying the original story.
"""
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from pypdf import PdfReader
import requests

from wire_inputs import ROOT


def supplements():
    """Check each non-wire corroboration by source, text and NY date where applicable."""
    files = {}
    for r in pd.read_csv('code/wire_checks.csv').itertuples():
        path = ROOT / r.file
        url = urlparse(r.url)
        assert url.scheme == 'https' and url.hostname in {'raw.githubusercontent.com', 'www.eia.gov'}
        if not path.exists():
            reply = requests.get(r.url, allow_redirects=False, timeout=60)
            if reply.status_code != 200:
                raise ValueError(f'{r.file}: HTTP {reply.status_code}')
            path.write_bytes(reply.content)
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == r.sha256
        if r.file.endswith('.pdf'):
            text = ' '.join(PdfReader(BytesIO(raw)).pages[0].extract_text().split())
            if '05' in r.file:
                assert all(k in text for k in ['Nigeria', 'Iraq', 'final days', 'pipeline'])
            else:
                assert all(k in text for k in ['Atlantic Basin', 'Christmas', 'ample crude', 'mild weather'])
        elif r.file.endswith('.csv'):
            # Exact date, row and headline checks below.
            pass
        elif r.file.endswith('.md'):
            text = raw.decode()
            ts = pd.Timestamp(re.search(r'^date: (.*)$', text, re.M)[1])
            day = ts.tz_convert('America/New_York').date()
            assert r.file.startswith(str(day))
            assert 'rthk' in text and ('日圓' if 'USDJPY' in r.file else '布蘭特') in text
            if str(day) == '2023-12-21':
                assert all(k in text for k in ['增長率', '減息', '上調', '日本政府'])
            if str(day) == '2023-12-29':
                assert '0.14%' in text
        else:
            text = raw.decode()
            needles = {
                'news20251226.txt': ['和平曙光重挫油价', '20251227024755435800'],
                '2025-12-26-wallstreetcn-quick.txt': ['2.57%', '60.64'],
                '2025-12-29-jin10.txt': ['瑞穗', '不会达成停火协议'],
                '2025-12-29-fastbull.txt': ['61.94', '2.14%'],
                '2025-12-31-fastbull-express.txt': ['60.85', '0.78%'],
                '2025-12-31-wallstreetcn-quick.txt': ['0.48', '0.78%'],
            }
            assert all(k in text for k in needles[r.file]), r.file
        files[r.file] = r
    return files


def settlements():
    """Compare ALL year-end-print Brent hits in 2018–25 to reported changes.

    Match the current price before inferring a comparable prior from the
    reported dollar change. This does not infer the expiry or back-adjust +5.
    """
    quotes = [
        # NY day, provider, local archive, level, change in USD, source tokens
        ('2018-12-31', 'Reuters', 'uk_reuters_news_2018_12_31.csv', 53.80, .59,
         ['Brent settled up 59 cents', '$53.80']),
        ('2019-12-31', 'Reuters', 'reuters2019.csv', 66.00, -.67, ['fell 67 cents', '$66.00']),
        ('2021-12-31', 'RTHK', '2021-12-31-Brent.md', 77.78, -1.75, ['77.78', '跌1.75']),
        ('2022-12-30', 'RTHK', '2022-12-30-Brent.md', 85.91, 2.45, ['85.91', '升2.45']),
        ('2023-12-29', 'RTHK', '2023-12-29-Brent.md', 77.04, -.11, ['77.04', '跌11美仙']),
        ('2025-12-31', 'FastBull', '2025-12-31-fastbull-express.txt', 60.85, -.48,
         ['60.85', '下跌48美分']),
    ]
    e = pd.read_csv('code/gaps_events.csv')
    h = e[e.asset.eq('Brent') & e.year_end_print & (e.season >= 2018)].set_index('date')
    assert list(h.index) == [v[0] for v in quotes]
    rows = []
    for date, provider, archive, settle, change, terms in quotes:
        item = h.loc[date]
        raw = (ROOT / archive).read_text()
        assert all(v in raw for v in terms), archive
        assert abs(item.shock_mark - settle) < .001
        comp = 100 * change / (settle - change)
        rows.append(dict(date=date, pre=item.pre, source=provider, archive_file=archive,
                         usd_close=settle, usd_change=change, implied_prior=settle - change,
                         chain_prior=item.prior_mark, chain_pct=item.gap_pct,
                         reported_basis_pct=comp, cleared_one_pct=abs(comp) >= 1,
                         chain_end=item.end, chain_post5_pct=item.post5_pct))
    df = pd.DataFrame(rows)
    assert sum(df.cleared_one_pct) == 4
    df.to_csv('code/gaps_settlements.csv', index=False, float_format='%.10g')


def verify():
    notes = supplements()
    stories = pd.concat([pd.read_csv(ROOT / f'{k}.csv', dtype=str)
                         for k in ['early', 'recent']], ignore_index=True)
    w = pd.read_csv('code/wires.csv', dtype=str, keep_default_na=False)
    s = pd.read_csv('code/wire_supplement.csv', dtype=str, keep_default_na=False)
    e = pd.read_csv('code/gaps_events.csv')
    alt = pd.read_csv('code/gaps_brent_comparison.csv')
    alt = alt[~alt.hit & alt.alt_hit]
    for a, b, keys, cols in [
            (w, e, ['asset', 'date', 'pre', 'end'], ['gap_pct', 'post5_pct']),
            (s, alt, ['date', 'pre', 'end'], ['alt_gap_pct', 'alt_post5_pct'])]:
        assert a[keys].reset_index(drop=True).equals(b[keys].reset_index(drop=True))
        assert np.allclose(a[cols].astype(float), b[cols], atol=1e-8, rtol=0)
    sel = pd.concat([w, s], ignore_index=True).fillna('')
    rows = stories.loc[stories.article_id.isin(sel.source_id)]
    sources = pd.read_csv('code/wire_sources.csv').set_index('file')
    check_files = set()
    for r in sel.itertuples():
        for name in filter(None, r.support_file.split('|')):
            assert name in notes
            check_files.add(name)
        assert r.cause.strip()
        if r.status == 'no daily wire':
            assert not r.headline and not r.wire_date and r.date < '2007'
            assert notes[r.archive_file].sha256 == r.source_id
            assert notes[r.archive_file].url == r.url
            check_files.add(r.archive_file)
            # Newspaper context has no verified wire byline. Keep it distinct.
            loc = int(re.search(r' (\d{4,6})(?: |$)', r.press_locator)[1])
            with (ROOT / r.support_file).open(encoding='utf8', errors='replace') as f:
                if r.support_file == 'irish.csv':
                    line = next(line for i, line in enumerate(f, 1) if i == loc)
                    assert line.startswith(r.press_date.replace('-', '')) and r.press_headline in line
                else:
                    assert r.support_file == 'nyt2005.csv'
                    item = next(row for i, row in enumerate(csv.DictReader(f), 2) if i == loc)
                    assert item['pub_date'].startswith(r.press_date)
                    assert r.press_headline in ' '.join(item.values())
            continue
        assert r.wire_date == r.date and r.headline.strip()
        if r.archive_file == 'reuters2019.csv':
            check_files.add(r.archive_file)
            with (ROOT / r.archive_file).open() as f:
                item = next(v for j, v in enumerate(csv.DictReader(f), 1) if f'row-{j}' == r.source_id)
            assert pd.Timestamp(item['timestamp']).date().isoformat() == r.date
            assert item['title'] == r.headline and '(Reuters)' in item['body']
            if r.date == '2019-12-31':
                assert 'fell 67 cents, or 1%, to settle at $66.00' in item['body']
            continue
        if r.archive_file.startswith('uk_reuters_news_'):
            check_files.add(r.archive_file)
            df = pd.read_csv(ROOT / r.archive_file)
            item = df.iloc[int(r.metadata.split()[-1]) - 1]
            assert item.publish_datetime[:10] == r.date and item.title == r.headline
            assert item.href == r.url and sha256(item.href.encode()).hexdigest() == r.source_id
            assert '(Reuters)' in item.content
            continue
        subset = rows[rows.article_id.eq(r.source_id) & rows.publication_day.eq(r.archive_day)]
        assert len(subset) and subset.headline.str.strip().eq(r.headline).all(), r.source_id
        assert subset.provider.str.title().eq(r.source).all()
        assert subset.normalized_url.eq(r.url).all()
        assert subset.headline_semantics.eq(r.metadata).all()
        if r.archive_day != r.wire_date:
            assert pd.Timestamp(r.archive_day) == pd.Timestamp(r.wire_date) + pd.Timedelta(days=1)
            assert r.url.endswith(r.date.replace('-', '')) and r.archive_file.endswith('.pkl')
        if r.archive_file.endswith('.pkl'):
            assert r.archive_file == r.archive_day.replace('-', '') + '.pkl'
        else:
            assert r.archive_file == 'headlines.zip'
        assert r.archive_file in sources.index
    assert check_files == set(notes)
    settlements()
    assert len(w) == 89 and w.date.nunique() == 79 and len(s) == 1
    print('Primary matches:', sum(w.headline != ''), 'of', len(w), 'plus alternate:', len(s))
    print(w.status.value_counts().to_string())


if __name__ == '__main__':
    verify()
