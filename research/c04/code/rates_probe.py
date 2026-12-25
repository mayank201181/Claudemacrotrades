"""Import already archived, published BoE IUDMNPY windows from source discovery.

Optional one-time offline migration for the original snapshot. New archives
capture directly through rates_source.py. No other discovery feed is imported.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from rates_source import Archive, BOE


def migrate(raw, cutoff):
    store = Archive(raw, cutoff, False)
    for key in ["boe_1980", "boe_1995"]:
        base = raw / "probe" / key
        item = json.loads(base.with_suffix(".json").read_text())
        body = base.read_bytes()
        assert item["status"] == 200 and item["sha256"] == sha256(body).hexdigest()
        assert item["url"].startswith(BOE) and "SeriesCodes=IUDMNPY" in item["url"]
        path = store.root / "files" / sha256(item["url"].encode()).hexdigest()
        entry = dict(url=item["url"], sha256=item["sha256"], fetched_utc=item["tested_utc"],
                     path=str(path.relative_to(raw)))
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            path.with_suffix(".json").write_text(json.dumps(entry, sort_keys=True) + "\n")
        assert store.get(item["url"]) == body


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    migrate(**vars(p.parse_args()))
