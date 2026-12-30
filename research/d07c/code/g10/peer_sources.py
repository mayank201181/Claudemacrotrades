"""Replay exactly the dated peer-calendar and OANDA inputs from the manifest."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import requests

from peer_dates import LOCAL, OUT, SHARED, WORK


def fetch(row):
    url = urlsplit(row.url)
    assert url.scheme == "https" and url.hostname in {"raw.githubusercontent.com", "sdmx.oecd.org"}
    assert row.file == Path(row.file).name and row.cache in {"i01", "g10"}
    dest = (SHARED if row.cache == "i01" else LOCAL) / row.file
    if not dest.exists():
        response = requests.get(row.url, timeout=120, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{row.file} HTTP {response.status_code}")
        if sha256(response.content).hexdigest() != row.sha256:
            raise ValueError(f"{row.file} changed. Restore the original dated input.")
        dest.write_bytes(response.content)
    assert dest.stat().st_size == row.bytes and sha256(dest.read_bytes()).hexdigest() == row.sha256


def ensure():
    assert not WORK.is_relative_to(OUT.parents[2])
    for base in (LOCAL, SHARED):
        base.mkdir(parents=True, exist_ok=True)
    sources = pd.read_csv(OUT / "sources.csv.gz")
    assert sources.file.is_unique
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fetch, sources.itertuples()))


if __name__ == "__main__":
    ensure()
