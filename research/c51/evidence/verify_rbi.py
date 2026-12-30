"""Verify archived RBI transcriptions and their quoted terms without querying RBI.

Run with the evidence and programme CSV paths. Network traffic is confined to
the pinned public GitHub archive. To run offline, pass --cache with a folder of
previously retrieved markdown files named <sha256_body>.md.
"""

import csv
import re
import subprocess
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

ARCHIVE = (
    "https://raw.githubusercontent.com/imsovikde/rbi-regulatory-archive-1991-2026/"
    "689afedd821624316adec9a47562d81ef0db8176/data/"
)


def verified_text(row, cache=None):
    url = row["transcription"]
    digest = row["sha256_body"]
    if not url.startswith(ARCHIVE) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Unexpected archive path or digest")
    raw = (
        (cache / (digest + ".md")).read_bytes()
        if cache
        else subprocess.check_output(["curl", "-fsS", "--retry", "2", "--max-time", "50", url])
    )
    before, meta, body = raw.split(b"---\n", 2)
    if before or row["pdf"].encode() not in meta or sha256(body).hexdigest() != digest:
        raise ValueError("RBI source mismatch for " + row["notice"])
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>|\||---|\*", " ", body.decode()))


def verify(evidence, programmes, cache=None):
    with evidence.open(encoding="utf-8", newline="") as src:
        rows = list(csv.DictReader(src))
    with ThreadPoolExecutor(max_workers=3) as pool:
        bodies = dict(zip((r["notice"] for r in rows), pool.map(lambda r: verified_text(r, cache), rows)))
    if not rows or len(bodies) != len(rows):
        raise ValueError("Missing or duplicate RBI evidence")
    checked = 0
    with programmes.open(encoding="utf-8", newline="") as src:
        for row in csv.DictReader(src):
            if row["currency"] != "INR":
                continue
            # Explicit editorial labels on two reordered auction tables are not quotations.
            text = row["sentence"].split(" [Auction table, reordered")[0]
            if not text or any(s not in bodies[row["source"]] for s in text.split(" […] ")):
                raise ValueError("Quote not found for " + row["id"])
            checked += 1
    if not checked:
        raise ValueError("No INR programmes checked")
    return len(bodies), checked


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("programmes", type=Path)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    print(verify(args.evidence, args.programmes, args.cache))
