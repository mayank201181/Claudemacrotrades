"""Fetch pinned public inputs or validate the local originals without network access.

TWSE was subsequently blocked. Reuse the dated calendar difference ledger, never retry
that host here. The separate NSDL archive uses its public Git LFS pointer in india.py.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

import requests

import india
from kgrid import OUT
from panels import RAW

ALLOWED = {"raw.githubusercontent.com", "query1.finance.yahoo.com", "codeload.github.com"}


def quote_hash(data: bytes) -> str:
    """Ignore rolling Yahoo metadata. Retain exact local zone, epochs and closing marks."""
    bar = json.loads(data)["chart"]["result"][0]
    payload = (bar["meta"]["exchangeTimezoneName"], bar["timestamp"], bar["indicators"]["quote"][0]["close"])
    return sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def verify(row, data):
    url = urlsplit(row["url"])
    assert url.scheme == "https" and url.hostname in ALLOWED
    if row["quote_sha256"]:
        assert url.hostname == "query1.finance.yahoo.com"
        assert quote_hash(data) == row["quote_sha256"], row["file"]
    else:
        assert sha256(data).hexdigest() == row["sha256"], row["file"]


def acquire(*, offline=False):
    if not __debug__:
        raise RuntimeError("Run Python without -O so input checks are active")
    assert sha256((OUT / "freeze.md").read_bytes()).hexdigest() == (
        "76aeec9a7edee1fc7e6d4f1831a33a52d222332298ce0444dee5ea10ce44082d")
    RAW.mkdir(parents=True, exist_ok=True)
    with (OUT / "sources.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            file = row["file"]
            endpoint = urlsplit(row["url"])
            assert Path(file).name == file and endpoint.scheme == "https" and endpoint.hostname in ALLOWED
            target = RAW / file
            if not target.exists():
                if offline:
                    raise FileNotFoundError(target)
                reply = requests.get(row["url"], timeout=100, allow_redirects=False,
                                     headers={"User-Agent": "Public-D07c-research/1.0"})
                if reply.status_code != 200:
                    raise RuntimeError(f"{file} unavailable (HTTP {reply.status_code}). Restore the dated cache.")
                verify(row, reply.content)
                target.write_bytes(reply.content)
            verify(row, target.read_bytes())
    if offline and not india.PATH.exists():
        raise FileNotFoundError(india.PATH)
    india.acquire()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    acquire(**vars(parser.parse_args()))
