"""ECB SDMX data requests, using only the ECB public endpoint. External cache is immutable."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from urllib.parse import urlencode

import requests

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
CACHE = Path(os.environ["C06_G4_CACHE"]) / "euro"
HOST = "https://data-api.ecb.europa.eu/service/"
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_BTS,/"
IND = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_INDSERV,/"
CACHE.mkdir(exist_ok=True, parents=True)


def get(path, **params):
    url = HOST + path + ("?" + urlencode(params) if params else "")
    assert path.split("/",1)[0] in ("data", "dataflow", "datastructure", "codelist")
    return fetch(url)


def fetch(url):
    assert url.startswith((HOST, OECD, IND))
    tag = sha256(url.encode()).hexdigest()
    artifact, receipt = CACHE/f"{tag}.bin", CACHE/f"{tag}.json"
    if receipt.exists():
        meta = json.loads(receipt.read_text())
    else:
        r = requests.get(url, allow_redirects=False, timeout=60)
        payload = r.content
        meta = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "url":url, "http":r.status_code, "size":len(payload), "sha256":sha256(payload).hexdigest()}
        artifact.write_bytes(payload)
        receipt.write_text(json.dumps(meta))
    data = artifact.read_bytes()
    assert meta["url"] == url and sha256(data).hexdigest() == meta["sha256"]
    if meta["http"] != 200:
        raise ValueError(f"{meta['http']} {url}")
    return data, meta


def table(flow, key, **params):
    data, meta = get(f"data/{flow}/{key}", format="csvdata", **params)
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")))), meta
