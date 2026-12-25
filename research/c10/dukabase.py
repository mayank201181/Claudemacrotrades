"""Retrieve and inspect the public Dukascopy hourly archive. Read-only, no DB extensions."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
from urllib.request import Request, urlopen
import json
import shutil
import sqlite3
import time
import zipfile

import fetch

RELEASE = 'https://api.github.com/repos/dalakrue/fx-data/releases/tags/fxdata-10y-backup'
ZIP = 'FXDATA_10Y_3TF.zip'
DB = 'fx_data_10y_3tf.db'
PIN = 'sha256:fc1366b11a0f8be2adcbb045b408622b30114afeec5f7498bd339fe123316bdd'


def acquire():
    # Reuse the large verified archive if a previous source check already fetched it.
    scratch = Path(fetch.ROOT) / 'work/literature/feed'
    cache = scratch if (scratch / ZIP).exists() else fetch.CACHE
    local = cache / 'dalakrue_release.json'
    meta = json.loads(local.read_bytes() if local.exists() else fetch.fetch(local.name, RELEASE))
    asset = next(a for a in meta['assets'] if a['name'] == ZIP)
    assert asset['digest'] == PIN
    path = cache / ZIP
    size = asset['size']
    url = asset['browser_download_url']
    assert url == 'https://github.com/dalakrue/fx-data/releases/download/fxdata-10y-backup/FXDATA_10Y_3TF.zip'
    if not path.exists() or path.stat().st_size != size:
        segment = 8 * 1024 * 1024
        temp = path.with_suffix('.partial')
        with temp.open('wb') as fp:
            fp.truncate(size)
        def read_at(start):
            end = min(start + segment, size) - 1
            request = Request(url, headers={'Range': f'bytes={start}-{end}'})
            for k in range(3):
                try:
                    with urlopen(request, timeout=45) as response:
                        assert response.status == 206
                        assert response.headers.get('Content-Range') == f'bytes {start}-{end}/{size}'
                        buf = response.read()
                        assert len(buf) == end - start + 1
                    with temp.open('r+b') as fp:
                        fp.seek(start)
                        fp.write(buf)
                    return
                except (OSError, AssertionError):
                    if k == 2:
                        raise
                    time.sleep(1 + k)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(read_at, range(0, size, segment)))
        temp.replace(path)
    with path.open('rb') as fp:
        digest = file_digest(fp, 'sha256').hexdigest()
    assert f'sha256:{digest}' == PIN
    with zipfile.ZipFile(path) as archive:
        member = archive.getinfo(DB)
        assert member.file_size < 2 * 1024**3
        database = cache / DB
        if not database.exists() or member.file_size != database.stat().st_size:
            with archive.open(DB) as src, database.open('wb') as out:
                shutil.copyfileobj(src, out)
    return database, url, digest


def connect(path):
    db = sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA query_only=ON')
    return db


if __name__ == '__main__':
    path, source, digest = acquire()
    print(source, digest, path.stat().st_size)
    with connect(path) as db:
        print(db.execute("SELECT MIN(Datetime),MAX(Datetime),COUNT(*) FROM ohlc_h1 WHERE Symbol='USDJPY'").fetchone())
