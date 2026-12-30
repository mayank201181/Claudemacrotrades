"""Recover public headline metadata only for comparing D05 dates.

Read early ASCII lines strictly as text. Never unpickle a third-party file.
The release asset is checked against the GitHub release digest before use.
"""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlparse
from zipfile import ZipFile

import pandas as pd
import pyarrow.parquet as pq
import requests

from inputs import verify_receipts

ROOT = Path('work/sources')
EARLY = ('https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/'
         'f364f74ff3ac1652f16ac9127405684d000230b7/data/')
ARCHIVE = ('https://github.com/signalharbor27/historical-bbg-data/'
           'releases/download/v7/historical-bbg-data-v7.zip')
PIN = '287c5d83ae6276e9d5c22305d9e577acab5c141a98597b868c8e7ebf5cc7e5fb'


def read_early(payload, day):
    # Python 2 quoted byte strings are separated by protocol-0 memo markers.
    def clean(raw):
        assert len(raw) < 20000
        text = re.sub(rb'\\x([0-9a-fA-F]{2})', lambda m: bytes.fromhex(m[1].decode()), raw)
        return text.replace(b"\\'", b"'").replace(b'\\"', b'"').decode('utf8', 'replace')
    lines = [clean(s[2:-1]) for s in payload.splitlines()
             if s.startswith((b"S'", b'S"')) and s[1] == s[-1]]
    count = 0
    for url, ts, title in zip(lines, lines[1:], lines[2:]):
        if not url.startswith(('https://www.reuters.com/', 'http://www.reuters.com/')):
            continue
        if not ts.startswith(day) or title.startswith('http'):
            continue
        count += 1
        yield dict(publication_day=pd.Timestamp(day).date(), provider='reuters', headline=title,
                   normalized_url=url, article_id=sha256(url.encode()).hexdigest(),
                   headline_semantics='daily Reuters archive', stamp=ts)
    assert count > 20, (day, count)


def download(url, path):
    for _ in range(3):
        assert urlparse(url).hostname in {'github.com', 'release-assets.githubusercontent.com',
                                         'raw.githubusercontent.com'}
        assert urlparse(url).scheme == 'https'
        with requests.get(url, stream=True, timeout=150, allow_redirects=False) as r:
            if r.is_redirect:
                url = r.headers['Location']
                continue
            if r.status_code != 200:
                raise ValueError(f'{path.name} HTTP {r.status_code}')
            with path.open('wb') as f:
                for piece in r.iter_content(1024*1024):
                    f.write(piece)
            return
    raise RuntimeError('Too many redirects')


def fetch(url, name, records):
    dest = ROOT / name
    if not dest.is_file():
        download(url, dest)
    data = dest.read_bytes()
    records.append(dict(file=name, url=url, sha256=sha256(data).hexdigest(),
                        fetched_utc=datetime.fromtimestamp(dest.stat().st_mtime, timezone.utc)
                        .isoformat(timespec='seconds')))
    return data


def recent(records):
    doc = fetch(ARCHIVE, 'headlines.zip', records)
    assert sha256(doc).hexdigest() == PIN
    with ZipFile(BytesIO(doc)) as z:
        for f in z.namelist():
            if '/headlines/' not in f or not f.endswith('.parquet'):
                continue
            yield pq.read_table(BytesIO(z.read(f)),
                columns=['publication_day', 'provider', 'headline', 'normalized_url', 'article_id',
                         'headline_semantics']).to_pandas()


def extract():
    ROOT.mkdir(exist_ok=True, parents=True)
    records = []
    roster = pd.read_csv('work/gaps/hits.csv', parse_dates=['date'])
    use = roster.date.between('2007-01-01', '2015-12-31')
    days = set(roster.date[use].dt.strftime('%Y%m%d'))
    # Some 2014-15 files display the next archive day. Retain the source URL date.
    days.update((d + pd.Timedelta(days=1)).strftime('%Y%m%d')
                for d in roster.loc[use & (roster.date >= '2014-12-01'), 'date'])
    days.discard('20151231')  # missing from the old collection; 2016-01-01 contains 31 Dec URLs
    daily = []
    for day in sorted(days):
        name = f'{day}.pkl'
        doc = fetch(EARLY + name, name, records)
        daily.extend(read_early(doc, day))
    pd.DataFrame(daily).to_csv(ROOT/'early.csv', index=False)
    keep, bot = [], []
    for data in recent(records):
        data['publication_day'] = pd.to_datetime(data.publication_day)
        day = data.publication_day
        keep.append(data.loc[((day.dt.month == 12) & (day.dt.day >= 19)) |
                             ((day.dt.month == 1) & (day.dt.day <= 5))])
        bot.append(data.loc[data.headline.str.contains(
            r'\bthai(?:land)?\b|\bthailand.s\b|BoT\b|baht|\bBangkok\b', case=False)])
    pd.concat(keep, ignore_index=True).to_csv(ROOT/'recent.csv', index=False)
    pd.concat(bot, ignore_index=True).sort_values('publication_day').to_csv(ROOT/'bot.csv', index=False)
    verify_receipts(records, 'wire_sources.csv')


if __name__ == '__main__':
    extract()
