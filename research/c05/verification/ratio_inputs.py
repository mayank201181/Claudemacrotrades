"""Capture or verify only the four additional non-German E4 responses.

The already-declined German URL is excluded. Working storage is external.
Live mode writes only to fresh files and stops on a refusal. A historical
vintage is not recoverable by passing an old date to a live service.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from scripts.trendlabels import ratio_rows as rr

URLS = {
    "mof_history": rr.MOF_ROOT + "historical/jgbcme_all.csv",
    "mof_latest": rr.MOF_ROOT + "jgbcme.csv",
    "yahoo_uten": rr.YAHOO_ROOT + "UTEN?range=5y&interval=1d&events=div%2Csplits",
    "yahoo_sptr": rr.YAHOO_ROOT + "%5ESP500TR?range=5y&interval=1d",
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    root = args.cache / "ratios"
    if root.resolve().is_relative_to(Path.cwd().resolve()):
        p.error("Keep native data outside the checkout.")
    records = {}
    for key, url in URLS.items():
        path = root / (key + ".bin")
        meta = path.with_suffix(".json")
        if args.live:
            if path.exists() or meta.exists():
                p.error("Do not mix live captures or overwrite the private archive.")
            root.mkdir(parents=True, exist_ok=True)
            body = rr._download(url)
            if not body:
                raise ValueError("Empty public response")
            path.write_bytes(body)
            meta.write_text(json.dumps(dict(url=url, finished=dt.datetime.now(dt.UTC).isoformat())))
        stamp = json.loads(meta.read_bytes())
        assert stamp["url"] == url
        records[key] = dict(url=url, received=stamp["finished"], sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
