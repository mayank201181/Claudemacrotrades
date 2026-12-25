"""Public HTTP only. Keep raw inputs and source receipts outside the checkout."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import requests

ROOT = Path(os.environ["D02B_ROOT"]).resolve()
RAW = ROOT / "raw"
RAW.mkdir(exist_ok=True, parents=True)
UTC = dt.timezone.utc
START = "2002-01-01"
END = "2026-12-15"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
HOSTS = {"query1.finance.yahoo.com", "raw.githubusercontent.com"}


def stamp(day):
    return int(dt.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def get(key, url, headers=None):
    if urlsplit(url).scheme != "https" or urlsplit(url).hostname not in HOSTS:
        raise ValueError(url)
    path = RAW / key
    receipt = RAW / (key + ".receipt.json")
    if receipt.exists():
        meta = json.loads(receipt.read_text())
        if meta["url"] != url:
            raise ValueError(f"URL change for {key}")
        if meta["status"] != 200:
            return None
        data = path.read_bytes()
        if sha(data) != meta["sha256"]:
            raise ValueError(f"Input changed for {key}")
        return data
    r = requests.get(url, headers=headers, timeout=60, allow_redirects=False)
    rec = dict(url=url, status=r.status_code, retrieved_utc=dt.datetime.now(UTC).isoformat(),
               sha256=sha(r.content), size=len(r.content))
    print(key, rec["status"], rec["size"], flush=True)
    if r.status_code == 200:
        path.write_bytes(r.content)
    receipt.write_text(json.dumps(rec, indent=2) + "\n")
    return r.content if r.status_code == 200 else None


def yahoo():
    for ticker, label in [("KRW=X", "fx"), ("^KS11", "eq")]:
        for interval in ("1d", "60m"):
            args = dict(interval=interval)
            if interval == "1d":
                args.update(period1=stamp(START), period2=stamp("2026-12-16"))
            else:
                args.update(range="730d")
            url = YAHOO + quote(ticker, safe="") + "?" + urlencode(args)
            raw = get(f"y_{label}_{interval}", url, {"User-Agent": "Mozilla/5.0"})
            if raw is None:
                raise RuntimeError(f"Yahoo unavailable for {label}/{interval}. Stop here.")
            doc = json.loads(raw)["chart"]["result"][0]
            assert doc["meta"]["symbol"] == ticker
            ts = doc["timestamp"]
            print(label, interval, len(ts), *(dt.datetime.fromtimestamp(v, UTC) for v in
                                             (ts[0], ts[-1])), doc["meta"]["exchangeTimezoneName"])
            time.sleep(1)


ARCHIVES = {
    "bok": (
        "https://raw.githubusercontent.com/ryon-z/useful/bac4378b1e624b9a1d15a1c6bd2b684cbfcc31be/data/usdkrw.json",
        "8bfe8ef9164402d73dc67e5e96ebe449626906a502433512814f76fa092bdc30",
    ),
    "bok_late": (
        "https://raw.githubusercontent.com/djadbwls08-gif/korea-won-dashboard/c97af100b76e0981690926805e48014d55029cc3/data/raw.json",
        "bfb0fc1ec0eb57c75080fd8c75812c35181a256f9a91b4c10e33b3c6093184ed",
    ),
    "kospi": (
        "https://raw.githubusercontent.com/JangJiwoong0520/market-info/67b099c598cbc1734aed879e016282b2791b7f5c/docs/data/kospi.json",
        "f704bd45e4fc23d134eedf0ef77db2bfffc2e91a01d6c3143d22f7feae9717c8",
    ),
    "krx_last": (
        "https://raw.githubusercontent.com/james-brand/korea-market-data/7006dd1053a37c3cc0e4957185d9daf2fe3d1bb9/data/korea-sectors-latest.json",
        "8f60755e918083387008d2bb8909ea3a2fd4b0ab2e755db4e50bc5cc85a29d64",
    ),
}


def archive(key):
    url, digest = ARCHIVES[key]
    data = get(key, url)
    if data is None or sha(data) != digest:
        raise ValueError(f"Missing or changed archive {key}")
    return json.loads(data)


def receipts():
    return {p.name.split(".")[0]: json.loads(p.read_text())
            for p in sorted(RAW.glob("*.receipt.json"))}


if __name__ == "__main__":
    yahoo()
    for key in ARCHIVES:
        archive(key)
