"""Fresh dated public inputs for the BoJ scan. Keep raw files in work/t02 only."""
from __future__ import annotations

import csv
import json
import subprocess
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "t02"
C12 = ROOT / "work" / "c12"
CACHE = WORK / "cache"
FEIO = "https://www.mof.go.jp/english/policy/international_policy/reference/feio/"
INTERVENTIONS = FEIO + "foreign_exchange_intervention_operations.csv"
OCT = FEIO + "monthly/20261030e.html"
HTTP = "https://query1.finance.yahoo.com/v8/finance/chart/"
CFTC = "https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/"
BIS = ("https://stats.bis.org/api/v1/data/WS_CBPOL/D.JP/all"
       "?startPeriod=1998-01-01&endPeriod=2026-12-17&detail=dataonly&format=csv")
REPO = ("https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/"
        "8f095d323734ebbac62e6502c951b271276e5de6/history/jpy/trr_1m.csv")
QA = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm"
RECAP = ("https://raw.githubusercontent.com/Yourfate1312/financial-command-center/"
         "8e989a20bfa79f838152f673d6b3003aca5edc75/briefs/2026-12-17.md")
POLL_SHA = "c2ff8eccb7a883048cb7bd9835582006aeb635330f023ea07529a5a731fc3ace"
POLL_FILE = ("6d553285554f5de45bfb7c1c07be60120c4ebfc2/"
             "corpus/harvested-articles/active/" + POLL_SHA + ".jsonl")
POLL_PATH = "miztiik/yen-idhazh/" + POLL_FILE
POLL = "https://github.com/miztiik/yen-idhazh/blob/" + POLL_FILE + "#L35"
ALLOWED = {"www.mof.go.jp", "query1.finance.yahoo.com", "www.cftc.gov",
           "raw.githubusercontent.com", "stats.bis.org"}


def verify_c12():
    pin = "ba4d863e9534369c48c5da76053eee7df9c95d18"
    files = ("early_fx.py", "fx.py", "rates.py", "tff.py", "metrics.py", "neighbours.py",
             "tff_calendar.csv", "tff_inputs.csv", "fx_sources.csv", "early_sources.csv", "rates_pins.csv")
    for rel in ["events.csv"] + ["code/" + f for f in files]:
        raw = subprocess.check_output(["git", "show", f"{pin}:research/c12/{rel}"], cwd=ROOT)
        if raw != (C12 / rel).read_bytes():
            raise ValueError(f"Wrong C12 version for {rel}")


def inputs():
    with (C12 / "code" / "fx_sources.csv").open() as f:
        for row in csv.DictReader(f):
            if row["input"].startswith("OANDA_USDJPY_"):
                yield row["input"], row["url"], row["sha256"]
    with (C12 / "code" / "early_sources.csv").open() as f:
        for row in csv.DictReader(f):
            if row["input"].startswith("USDJPY_PS_M1_") and row["role"] == "panel":
                yield row["input"], row["url"], row["sha256"]
    with (C12 / "code" / "rates_pins.csv").open() as f:
        for row in csv.DictReader(f):
            if row["file"] in ("jgb.csv", "jgbcur.csv"):
                yield row["file"], row["url"], None
    yield "USDJPY.json", HTTP + "JPY=X?period1=1796169600&period2=1797552000&interval=1h", None
    yield "DXY.json", HTTP + "DX-Y.NYB?period1=1796169600&period2=1797552000&interval=1d", None
    yield "feio.csv", INTERVENTIONS, None
    yield "oct.html", OCT, None
    yield "qa.html", QA, None
    yield "poll10.jsonl", "https://raw.githubusercontent.com/" + POLL_PATH, POLL_SHA
    yield "recap17.md", RECAP, "9e53447f1228137c90e3e53b9612a69c9d1c43969dcbefb272d7cd4332d19ba3"
    yield "schedule.html", "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm", None
    yield "bisJP.csv", BIS, None
    yield "mesa_trr_1m.csv", REPO, "0278c6b805bc91441506a832acc38fe882e7d03bef61893d358de2d96d16ec03"
    with (C12 / "code" / "tff_inputs.csv").open() as f:
        for row in csv.DictReader(f):
            if row["file"] in {f"tff{y}.zip" for y in range(2021, 2027)}:
                yield row["file"], row["url"], None
    yield "cftc1412.htm", CFTC + "financial_lf121426.htm", None
    yield "cftc0812.htm", CFTC + "financial_lf120826.htm", None


def load(name, url, expected=None, offline=False):
    loc = urlsplit(url)
    assert loc.scheme == "https" and loc.hostname in ALLOWED and Path(name).name == name
    path = CACHE / name
    metadata = CACHE / (name + ".meta")
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        r = requests.get(url, headers={"User-Agent": "D04-public-markets-research/1.0"},
                         timeout=100, allow_redirects=False)
        if r.status_code != 200 or not r.content:
            raise ValueError(f"{url} HTTP {r.status_code}")
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        receipt = dict(name=name, url=url, fetched=stamp, sha256=sha256(r.content).hexdigest())
        metadata.write_text(json.dumps(receipt))
        path.write_bytes(r.content)
    meta = json.loads(metadata.read_text())
    assert meta["url"] == url and meta["sha256"] == sha256(path.read_bytes()).hexdigest()
    if expected:
        assert meta["sha256"] == expected, f"Source changed for {name}"
    return meta


def acquire(offline=False):
    CACHE.mkdir(exist_ok=True, parents=True)
    receipts = [load(*args, offline=offline) for args in inputs()]
    with (CACHE / "poll10.jsonl").open(encoding="utf-8") as f:
        poll = json.loads(next(v for i, v in enumerate(f, 1) if i == 35))
    assert poll["captured_at"].startswith("2026-12-10") and "Reuters poll" in poll["text"]
    assert "All 70 economists in a December 1-9 survey" in poll["text"]
    assert "47 of 65" in poll["text"] and "1.75 per cent by end-March" in poll["text"]
    (WORK / "receipts.json").write_text(json.dumps(receipts, indent=2))
    return receipts


if __name__ == "__main__":
    print("Read", len(acquire()), "inputs")
