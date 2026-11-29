"""Merge a checked offline historical backfill strictly before the current live release."""
from functools import lru_cache
import gzip
import json
from pathlib import Path

@lru_cache(maxsize=1)
def history():
    path=Path(__file__).with_name('national_history.json.gz')
    if not path.is_file():
        return {}
    return json.loads(gzip.decompress(path.read_bytes()))

def merge(row,live):
    if not live:
        return []
    start=min(d for d,v in live)
    archived=history().get(row['country']+'/'+row['indicator'],{})
    return sorted((d,v) for d,v in archived.items() if d<start)+list(live)
