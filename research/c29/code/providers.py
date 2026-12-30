"""Public downloads only. All source responses, including prices, stay outside git."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, urlencode
import gzip
import json
import os
import subprocess
import sys
import threading

import pandas as pd

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
WORK = Path(os.environ.get("C29_WORK", "/workspace/scratch/c29")).resolve()
if WORK == REPO or REPO in WORK.parents:
    raise ValueError("Set C29_WORK outside the repository")
WORK.mkdir(parents=True, exist_ok=True)
os.environ["C23_WORK"] = str(WORK)
sys.path.insert(0, str(REPO))
C23 = "b4c4555ac7683de6496729f564091696234231bc"
C18 = "5ebdd803ee0c5f39d6aea6764f5180e471320acc"
C20 = "0f2aefc744891f269ef71faa49b48a39a5ffa1ae"
INPUT = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
MESA = (
    "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/"
    "0226f784ff4a1f5522657039e4cc2472c3cce04e/"
)
ASOF = "2026-12-24"  # last completed, non-Christmas FX date
NY = "America/New_York"
CUTOFF = "2026-12-26T16:04:38Z"
G10 = "EUR JPY GBP CHF AUD NZD CAD SEK NOK".split()
FX = G10 + "CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR".split()
OANDA = G10 + ["THB", "SGD", "CNH", "MXN", "ZAR"]
EQ = "SPX NDX RTY SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI BOVESPA".split()
FUT = "BRENT WTI NATGAS TTF GOLD_FUT SILVER_FUT COPPER".split()
BIS = "https://data.bis.org/static/bulk/WS_DER_OTC_TOV_csv_col.zip"
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D..EUR.SP00.A?startPeriod=2000-01-01&endPeriod=2026-12-24&format=csvdata"
BROKERS = {
    "MXN": "bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c",
    "ZAR": "03b2ab93582b9fd395e7335fe1068962b21bf928",
}


def gitfile(commit, name):
    return subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=REPO)


# Reuse the actual pinned public loaders. No catalogue or private data branch is read.
def prior():
    folder = WORK / "pinned" / "research" / "c23" / "code"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ["source_fetch.py", "source_segments.py", "sources.py"]:
        path = folder / name
        raw = gitfile(C23, "research/c23/code/" + name)
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
    sys.path.insert(0, str(folder))
    import source_fetch
    import sources

    return source_fetch, sources


fetch, c23 = prior()
from analogs import rates, reference
from research.c13 import prices as c13
from technicals.feeds import YAHOO

get = fetch.get
TICK = YAHOO | {
    "TOPIX": "^TOPX",
    "JCI": "^JKSE",
    "TTF": "TTF=F",
    "CAC": "^FCHI",
    "SMI": "^SSMI",
    "DJI": "^DJI",
    "TSX": "^GSPTSE",
    "STOXX600": "^STOXX",
    "OMX": "^OMX",
    "VIX": "^VIX",
}
TICK.update(
    {
        "IBEX": "^IBEX",
        "AEX": "^AEX",
        "MXX": "^MXX",
        "NZ50": "^NZ50",
        "BFX": "^BFX",
        "KLSE": "^KLSE",
        "AORD": "^AORD",
        "VXN": "^VXN",
    }
)
EXTRA = [
    "CAC",
    "SMI",
    "DJI",
    "TSX",
    "STOXX600",
    "OMX",
    "IBEX",
    "AEX",
    "MXX",
    "NZ50",
    "BFX",
    "KLSE",
    "AORD",
    "VXN",
]
TARGETS = EQ + FUT + ["VIX"] + EXTRA
CTX = SimpleNamespace(cache=WORK, as_of=ASOF, missing=set())
EXTRAS = {}
LOCK = threading.Lock()


def pair(ccy):
    return ccy + "USD" if ccy in ("EUR", "GBP", "AUD", "NZD") else "USD" + ccy


def c13frame(ticker, interval):
    data = c13.yahoo(CTX, ticker, interval, volume=True)
    fn = WORK / "yahoo" / ASOF / (quote(ticker, safe="") + "-" + interval + ".json.gz")
    if fn.exists():
        raw = gzip.decompress(fn.read_bytes())
        params = {"interval": interval}
        if interval == "1h":
            params["range"] = "729d"
        else:
            params.update(
                period1=946684800, period2=int(pd.Timestamp(ASOF, tz="UTC").timestamp()) + 86400
            )
        url = (
            "https://query1.finance.yahoo.com/v8/finance/chart/"
            + quote(ticker, safe="")
            + "?"
            + urlencode(params)
        )
        EXTRAS[url] = dict(
            url=url,
            utc=datetime.fromtimestamp(fn.stat().st_mtime, timezone.utc).isoformat(),
            sha256=sha256(raw).hexdigest(),
            status=json.loads(raw).get("status", 200),
        )
    return data


def oanda_paths():
    table = pd.read_csv(BytesIO(gitfile(C18, "research/c18/tables/sources.csv")))
    for r in table[table.file.str.startswith("OANDA_")].itertuples():
        yield r.file.split("_")[1].replace("USD", ""), r.url, r.sha256
    for c, rev in BROKERS.items():
        name = f"OANDA_{pair(c)}_{pair(c)}"
        for year in (2000, 2010, 2020):
            f = f"{name}_D_{year}-01-01_to_{year + 9}-12-31.parquet"
            yield c, f"https://raw.githubusercontent.com/bunqii/{name}/{rev}/D/{f}", None


def broker_rows():
    for ccy, url, digest in oanda_paths():
        raw = get(url)
        if digest and sha256(raw).hexdigest() != digest:
            raise ValueError("C18 OANDA digest mismatch")
        yield ccy, pd.read_parquet(BytesIO(raw)), url


def spread_url(ccy, side="BID"):
    # Calendar 2018 only, fixed before inspecting any spreads.
    symbol = pair(ccy)
    options = dict(
        path="chart/json3",
        instrument=symbol[:3] + "/" + symbol[3:],
        # The server silently defaults unknown side strings to bid.
        offer_side={"BID": "B", "ASK": "A"}[side],
        interval="1HOUR",
        time_direction="P",
        last_update=1546300800000,
        limit=9000,
        splits="true",
        stocks="true",
        jsonp="a45",
    )
    return fetch.DUKA + urlencode(options)


def spread_body(ccy, side):
    url = spread_url(ccy, side)
    doc = get(url, headers={"Referer": "https://freeserv.dukascopy.com/"}).strip()
    if not doc.startswith(b"a45(") or not doc.endswith(b");"):
        raise ValueError("No hourly chart for " + ccy)
    return json.loads(doc[4:-2]) or []


def queue():
    for c in FX:
        yield "yahoo1", "hourly " + c, lambda c=c: len(c13frame(pair(c) + "=X", "1h"))
        yield (
            "diagnostic",
            "daily " + c,
            lambda c=c: len(fetch.yahoo(pair(c) + "=X").get("timestamp", [])),
        )
    for market in TARGETS:
        yield "yahoo1", market, lambda market=market: len(c13frame(TICK[market], "1d"))
    for c in OANDA:
        for side in ("BID", "ASK"):
            yield "duka", side + " " + c, lambda c=c, side=side: len(spread_body(c, side))
    for c in FX:
        if c not in {"THB", "MYR", "TWD", "IDR", "KRW", "PHP", "INR", "BRL"}:
            yield "duka", "hourly " + c, lambda c=c: sum(len(p) for p in fetch.dukascopy(pair(c)))
    for ccy, url, digest in oanda_paths():
        yield "public", "OANDA " + ccy, lambda url=url: len(get(url))
    yield "ecb", "ECB", lambda: len(get(ECB, timeout=150))
    for k, url in [("VIX", CBOE), ("BIS", BIS), ("H10", reference.H10), ("H15", rates.FED)]:
        yield "other", k, lambda url=url: len(get(url, timeout=100))


def receipts():
    rows = {**{k: dict(v, status=200) for k, v in fetch.RECEIPTS.items()}, **EXTRAS}
    return pd.DataFrame(rows.values()).sort_values("url")


def prefetch():
    groups = {}
    for category, title, call in queue():
        # Shared Yahoo rate limit for daily alignment checks and raw downloads.
        groups.setdefault("yahoo" if category in ("yahoo1", "diagnostic") else category, []).append(
            (title, call)
        )

    def process(jobs):
        for label, fn in jobs:
            try:
                print(label, fn(), flush=True)
            except Exception as exc:
                print("UNAVAILABLE", label, str(exc)[:130], flush=True)

    with ThreadPoolExecutor(len(groups)) as pool:
        list(pool.map(process, groups.values()))
    receipts().to_csv(WORK / "prefetch.csv", index=False)


def early_inputs():
    """D10b/C18 public minute archives and compression dictionary, pinned by receipt."""
    folder = WORK / "early"
    folder.mkdir(parents=True, exist_ok=True)
    table = pd.read_csv(BytesIO(gitfile(C18, "research/c18/tables/sources.csv")))
    for item in table.itertuples():
        if item.file == "qhs_USDJPY.qhs4" or not (
            item.file.startswith("qhs_") or "_PS_M1_" in item.file
        ):
            continue
        if (
            not item.url.startswith("https://raw.githubusercontent.com/")
            or Path(item.file).name != item.file
        ):
            raise ValueError("Unexpected archive")
        raw = get(item.url, timeout=150)
        if sha256(raw).hexdigest() != item.sha256:
            raise ValueError("C18 minute digest mismatch")
        path = folder / item.file
        if not path.exists() or sha256(path.read_bytes()).hexdigest() != item.sha256:
            path.write_bytes(raw)
    return folder
