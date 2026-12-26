"""Independent raw intraday archives. Only source and timestamp checks here."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import time
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from acquire import C24, WORK, git_file

C21 = '7c2d526b037382f7bd6031206dfe3449eb6b4f6c'
MINS = WORK / 'minute'
ARCHIVE = WORK / 'intraday_raw'


def pin_map():
    urls = pd.read_csv(BytesIO(git_file(C24, 'research/c24/market_receipts.csv'))).url
    pins = dict(re.findall(r'githubusercontent.com/bunqii/OANDA_([A-Z]{6})_\w+/(\w+)/D/', '\n'.join(urls)))
    assert len(pins) == 14
    return pins


def retrieve(name, url, expected=None):
    ARCHIVE.mkdir(exist_ok=True)
    file = ARCHIVE / name
    meta = file.with_suffix(file.suffix + '.json')
    if file.exists() and meta.exists():
        receipt = json.loads(meta.read_text())
        if (receipt['url'] != url or receipt['sha256'] != hashlib.sha256(file.read_bytes()).hexdigest()
                or (expected is not None and receipt['sha256'] != expected)):
            raise ValueError('Changed public source ' + name)
        return file
    for attempt in range(3):
        try:
            with requests.get(url, stream=True, timeout=180) as r:
                r.raise_for_status()
                digest = hashlib.sha256()
                tmp = file.with_suffix('.part')
                with tmp.open('wb') as stream:
                    for b in r.iter_content(1024 * 1024):
                        digest.update(b)
                        stream.write(b)
                if expected and expected != digest.hexdigest():
                    raise ValueError('Wrong upstream checksum ' + name)
                tmp.replace(file)
                entry = dict(url=url, retrieved_utc=datetime.now(timezone.utc).isoformat(),
                             sha256=digest.hexdigest(), bytes=file.stat().st_size)
                meta.write_text(json.dumps(entry))
                return file
        except requests.RequestException as error:
            if attempt == 2 or (error.response is not None and error.response.status_code < 500):
                raise
            time.sleep(2 ** (attempt + 1))


def minutes(t):
    symbol, pin = t
    f = retrieve(symbol + '.zip', f'https://codeload.github.com/bunqii/OANDA_{symbol}_{symbol}/zip/{pin}')
    with ZipFile(f) as z:
        if z.testzip() is not None:
            raise ValueError(symbol)
        records = []
        for name in sorted(z.namelist()):
            if not name.endswith('.parquet') or '/1/' not in name:
                continue
            frame = pd.read_parquet(BytesIO(z.read(name)))
            if len(frame) < 1000:  # pre-minute daily placeholders
                continue
            valid = (frame.volume.gt(0) & frame.low.gt(0) & frame.close.between(frame.low, frame.high)
                     & frame.open.between(frame.low, frame.high) & (frame.time % 60 == 0))
            records.append(frame.loc[valid, ['time', 'close']])
        if not records:
            raise ValueError('No active OANDA minutes ' + symbol)
    df = pd.concat(records).sort_values('time')
    if df.time.duplicated().any():
        raise ValueError('Overlapping minute bars ' + symbol)
    # Unix seconds refer to opening stamps. Keep only completed observations.
    df['minute'] = df.time.astype('int64') // 60 + 1
    df = df.loc[df.minute.between(int(pd.Timestamp('2005-01-01T00:00Z').timestamp() // 60), int(pd.Timestamp('2026-12-24T22:00Z').timestamp() // 60))]
    df[['minute', 'close']].to_parquet(MINS / (symbol + '.parquet'), index=False)
    print(symbol, len(df), *pd.to_datetime(df.minute.iloc[[0, -1]], unit='m', utc=True).to_list(), flush=True)


def cash_archive():
    panel = pd.read_csv(BytesIO(git_file(C21, 'research/c21/tables/market_sources.csv')))
    for row in panel.itertuples():
        if row.file not in ('SPX_1min.csv', 'TU-5minHLV.csv', 'TY-5minHLV.csv', 'ES.csv',
                            't8_intraday.csv') and not row.file.startswith('t8_historical'):
            continue
        url = re.sub(r'https://api.github.com/repos/([^/]+/[^/]+)/contents/([^?]+)\?ref=([0-9a-f]+)',
                     r'https://raw.githubusercontent.com/\1/\3/\2', row.url)
        retrieve(row.file, url, row.sha256)
        print('Verified', row.file, flush=True)


if __name__ == '__main__':
    MINS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(minutes, t) for t in sorted(pin_map().items())]
        tasks.append(pool.submit(cash_archive))
        for task in tasks:
            task.result()
