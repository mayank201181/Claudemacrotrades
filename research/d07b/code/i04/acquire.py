"""Fetch the frozen D07 Korean panel outside the checkout. No source code is executed."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

OUT = Path("i04")
CACHE = Path(os.environ["D07_WORK"]).resolve() / "i04" / "raw" if "D07_WORK" in os.environ else None
D07 = "f580dbf56997dcdec98ad019a99623f5df4f688e"
FREEZE = "f89fbb95081369caed3101b9466c378390c80861"
ALLOWED = {"raw.githubusercontent.com", "query1.finance.yahoo.com", "www.federalreserve.gov"}


def git_blob(rev: str, path: str) -> bytes:
    return subprocess.check_output(["git", "cat-file", "blob", f"{rev}:{path}"])


def frozen() -> None:
    if not __debug__:
        raise RuntimeError("Assertions are required for frozen-source checks")
    task = Path("../../astra_tasks/D07b_confirm_2026-12-21.md").read_bytes()
    assert hashlib.sha256(task).hexdigest() == "9d07e79f286265c5e8ed5ea7f9fad69a53d8efe74d276f3210156e74a666f665"
    for name in ("rules.md", "prior_research.csv", "search.csv"):
        assert git_blob(FREEZE, "research/d07b/i04/" + name) == (OUT / name).read_bytes()


def fetch(*, offline: bool = False) -> None:
    frozen()
    if CACHE is None or CACHE.is_relative_to(Path("../..").resolve()):
        raise ValueError("Set D07_WORK to the shared scratch directory outside the repository")
    inventory = git_blob(D07, "research/d07/code/t03_sources.csv").decode()
    CACHE.mkdir(exist_ok=True, parents=True)
    receipts = []
    for row in csv.DictReader(io.StringIO(inventory)):
        url, file = row["url"], row["file"]
        endpoint = urlsplit(url)
        assert endpoint.scheme == "https" and endpoint.hostname in ALLOWED
        assert Path(file).name == file
        target = CACHE / file
        meta = CACHE / (file + ".meta")
        if not target.exists():
            if offline:
                raise FileNotFoundError(target)
            reply = requests.get(url, timeout=90, allow_redirects=False,
                                 headers={"User-Agent": "D07b-public-research/1.0"})
            if reply.status_code != 200:
                raise RuntimeError(f"{file} HTTP {reply.status_code}. Restore the original dated cache.")
            target.write_bytes(reply.content)
            meta.write_text(json.dumps(dict(url=url, sha256=hashlib.sha256(reply.content).hexdigest(),
                                            fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))))
        receipt = json.loads(meta.read_text())
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        assert digest == receipt["sha256"] and url == receipt["url"]
        if endpoint.hostname == "raw.githubusercontent.com":
            assert digest == row["sha256"], file
        receipts.append(dict(file=file, url=url, as_of_utc=row["as_of_utc"],
                             fetched_utc=receipt["fetched_utc"], sha256=digest,
                             d07_identical=digest == row["sha256"], series=row["series"]))
    # The method documents are never run. D07's live-quote hash and H.10 checks run in study.py.
    assert all(key in (CACHE / "update.txt").read_text() for key in (
        '"foreign": ["9000", "9001"]', "kr_investors_krx.csv", '("KRX", "NXT")', "거래대금(백만원)", "1e8, 2"))
    assert all(key in (CACHE / "collect.txt").read_text() for key in ("010195000", "0030000", "802Y001"))
    if offline:
        with (OUT / "sources.csv").open() as saved:
            records = list(csv.DictReader(saved))
        for row in receipts:
            before, = [r for r in records if r["file"] == row["file"]]
            assert all(before[key] == row[key] for key in ("url", "sha256", "as_of_utc"))
    else:
        with (OUT / "sources.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, list(receipts[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(receipts)


if __name__ == "__main__":
    from positioning import current_tape
    fetch()
    current_tape(CACHE, OUT)
