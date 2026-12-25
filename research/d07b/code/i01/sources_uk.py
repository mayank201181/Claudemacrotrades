"""Public source download and validation for UK GDP. Use only the frozen D07 proxy."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import time
from urllib.parse import urlparse

from inputs_d07 import d07, verify

import pandas as pd
import requests

WORK = Path(os.environ["D07_WORK"]).resolve()
FOLDER = WORK / "i01"
OUT = Path("i01")
END = pd.Timestamp("2026-12-18")
RAW = "https://raw.githubusercontent.com/"
if FOLDER.is_relative_to(Path("../..").resolve()):
    raise ValueError("Set D07_WORK outside the checkout")
FOLDER.mkdir(exist_ok=True, parents=True)


def scan(name):
    return pd.read_csv(BytesIO(d07(f"t12_{name}.csv")))


def fetch(job):
    name, url, pin = job
    assert url.startswith((RAW, "https://sdmx.oecd.org/")) and Path(name).name == name
    raw = FOLDER / "inputs"
    raw.mkdir(parents=True, exist_ok=True)
    p = raw / name
    meta = raw / (name + ".meta")
    if not meta.exists():
        for wait in (0, 2, 8):
            if wait:
                time.sleep(wait)
            r = requests.get(url, allow_redirects=False, timeout=90)
            if r.status_code in (500, 502, 503, 504) and wait < 8:
                continue
            r.raise_for_status()
            if r.status_code != 200:
                raise ValueError(f"Unexpected HTTP status {r.status_code}")
            item = dict(file=name, url=url, sha256=sha256(r.content).hexdigest(),
                        fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            p.write_bytes(r.content)
            meta.write_text(json.dumps(item))
            break
    receipt = json.loads(meta.read_text())
    assert receipt["url"] == url and receipt["file"] == name
    assert receipt["sha256"] == sha256(p.read_bytes()).hexdigest()
    if pin is not None:
        assert receipt["sha256"] == pin
    return receipt


def jobs(start):
    for row in pd.read_csv(Path(__file__).with_name("extra_inputs.csv")).itertuples():
        yield row.file, row.url, row.sha256
    pins = scan("sources").set_index("file", verify_integrity=True)
    for file in ["mfb.json", "te.json", "fxstreet.json", "fin_11-13.json", "fin_09-30.json",
                 "fin_08-14.json"] + [f"xau{y}.csv" for y in range(2008, 2027)]:
        r = pins.loc[file]
        yield file, r.url, r.sha256
    for pair in ["EURUSD", "GBPUSD"]:
        example = urlparse(pins.at[f"{pair}-2011-10.parquet", "url"])
        root = RAW + example.path.strip("/").rsplit("/", 1)[0]
        assert len(root.split("/")[-2]) == 40
        for m in pd.period_range(start, END, freq="M"):
            key = f"{pair}-{m}.parquet"
            url = f"{root}/OANDA_{pair}_{pair}_1_{m.start_time:%F}_to_{m.end_time:%F}.parquet"
            if key in pins.index:
                assert url == pins.at[key, "url"]
                pin = pins.at[key, "sha256"]
            else:
                pin = None
            yield key, url, pin


def prepare(start="2007-01-01"):
    verify()
    with ThreadPoolExecutor(max_workers=3) as executor:
        receipts = []
        for row in executor.map(fetch, jobs(start)):
            receipts.append(row)
            if len(receipts) % 50 == 0:
                print(f"Verified {len(receipts)} dated payloads", flush=True)
    manifest = pd.DataFrame(receipts).sort_values("file")
    published = OUT / "sources.csv"
    if published.exists():
        old = pd.read_csv(published).set_index("file").sort_index()
        new = manifest.set_index("file").sort_index()
        assert old[["url", "sha256"]].equals(new[["url", "sha256"]])
    else:
        manifest.to_csv(published, index=False)
    manifest.to_csv(FOLDER / "receipts.csv", index=False)


if __name__ == "__main__":
    prepare()
