"""A single copy of the public, versioned headline archive for the D15 event screens. Adapted from D11 e714cc7.

Read article identifiers and dated metadata only. Do not follow links in the archive.
"""
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import file_digest
from io import BytesIO
import json
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from common import D, END

# Adapted from research/d12/code/news.py @ 4cda3f50f4bffda443337e70f429acc256d8f292
CACHE = D / ".cache/wires"

URL = 'https://github.com/signalharbor27/historical-bbg-data/releases/download/v7/historical-bbg-data-v7.zip'
PIN = '287c5d83ae6276e9d5c22305d9e577acab5c141a98597b868c8e7ebf5cc7e5fb'


@lru_cache(maxsize=1)
def wires():
    """Verify the receipt before opening. Only GitHub's HTTPS release redirect is valid."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / 'wires.zip'
    receipt = CACHE / 'wires.zip.meta'
    if not path.exists():
        url = URL
        for host in ('github.com', 'release-assets.githubusercontent.com'):
            assert urlsplit(url).scheme == 'https' and urlsplit(url).hostname == host
            with requests.get(url, timeout=240, stream=True, allow_redirects=False,
                              headers={'User-Agent': 'D12-public-research/1.0'}) as reply:
                if reply.is_redirect and host == 'github.com':
                    url = reply.headers['Location']
                    continue
                if reply.status_code != 200:
                    raise ValueError(f'{host} archive HTTP {reply.status_code}')
                part = path.with_suffix('.zip.part')
                with part.open('wb') as f:
                    for block in reply.iter_content(2**20):
                        f.write(block)
                with part.open('rb') as f:
                    assert file_digest(f, 'sha256').hexdigest() == PIN
                receipt.write_text(json.dumps(dict(file=path.name, url=URL, sha256=PIN,
                    fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
                part.replace(path)
                break
    with path.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == PIN
    return path


def headlines(pattern, start='1990-01-01', end=END):
    """RE2 expression. Inclusive publication-day bounds, no inferred intraday timing."""
    start, end = pd.Timestamp(start), min(END, pd.Timestamp(end))
    fields = ['article_id', 'provider', 'headline_semantics', 'publication_day', 'headline']
    result = []
    with ZipFile(wires()) as z:
        for name in sorted(z.namelist()):
            if '/headlines/' not in name or not name.endswith('.parquet'):
                continue
            year = int(re.search(r'publication_year=(\d+)', name)[1])
            if not start.year <= year <= end.year:
                continue
            with BytesIO(z.read(name)) as stream:
                for t in pq.ParquetFile(stream).iter_batches(columns=fields, batch_size=32768,
                                                           use_threads=False):
                    d = t.column('publication_day')
                    keep = pc.and_(pc.greater_equal(d, start.date()), pc.less_equal(d, end.date()))
                    keep = pc.and_(keep, pc.match_substring_regex(t.column('headline'), pattern))
                    if pc.any(keep).as_py():
                        result.append(t.filter(keep).to_pandas())
    return pd.concat(result, ignore_index=True) if result else pd.DataFrame(columns=fields)


if __name__ == '__main__':
    print(wires())
    meta = json.loads((CACHE/"wires.zip.meta").read_text())
    pd.DataFrame([meta]).to_csv(D/"wire_source.csv", index=False)
