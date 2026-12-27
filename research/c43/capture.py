"""Fetch the public, dated source bodies for C43. No return or outcome calculations.

Use from the checkout root, with C43_WORK pointing outside the checkout.
Only the price-free manifests may be exported. Git blobs are addressed by commit.
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

import exchange_calendars as xc
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = Path(os.getenv("C43_WORK", "/workspace/scratch/c43")).resolve()
if WORK == ROOT or ROOT in WORK.parents:
    raise ValueError("Keep all input prices outside the checkout")
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
CUT = "2026-12-25"
TASK = "astra_tasks/C43_asian_index_vol_2026-12-27.md"
TASK_HASH = "ebe4b020dbceadc9435781b562d322330c05241ac0fffd62b88205182c5e1df3"
MAIN = "9f754c6833c9bcc7757b4d2305b2474f30efedec"
C31 = "bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c"
C28 = "094c4b9e114c2d076da24462e370964c656d7b98"
C24 = "9565b1ed99593c02856414964d0bfcf63778697b"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
RAW = "https://raw.githubusercontent.com/"
PROJECT = "mayank201181/Claudemacrotrades"
CFE = "https://cdn.cboe.com/"
CODES = "FGHJKMNQUVXZ"
HOSTS = {
    "raw.githubusercontent.com",
    "cdn.cboe.com",
    "www.bis.org",
    "indexes.nikkei.co.jp",
    "query1.finance.yahoo.com",
    "www.twse.com.tw",
    "www.rba.gov.au",
    "www.federalreserve.gov",
}
LAST = {}
LEDGER = {}


def sha(body):
    return hashlib.sha256(body).hexdigest()


def blob(rev, path):
    """Only data or code at the recorded revision, never the local working branch."""
    result = subprocess.run(["git", "cat-file", "blob", f"{rev}:{path}"], capture_output=True, cwd=ROOT)
    url = f"{RAW}{PROJECT}/{rev}/{path}"
    if result.returncode:
        return get("git/" + rev + "/" + path, url)
    body = result.stdout
    LEDGER[url] = dict(file=path, url=url, sha256=sha(body), bytes=len(body), utc="git:" + rev, status=200)
    return body


def get(name, url, *, absent=False):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS:
        raise ValueError(url)
    path = (WORK / "raw" / name).resolve()
    if WORK / "raw" not in path.parents:
        raise ValueError(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    receipt = path.with_name(path.name + ".meta")
    if path.exists() and receipt.exists():
        raw = path.read_bytes()
        meta = json.loads(receipt.read_text())
        if sha(raw) != meta["sha256"] or meta["url"] != url:
            raise ValueError(f"Cache disagreement for {name}")
    else:
        if os.getenv("C43_OFFLINE"):
            raise FileNotFoundError(name)
        host = parts.hostname
        for i in range(4):
            spacing = 1.15 if host.startswith("query") else 0.45
            time.sleep(max(0, LAST.get(host, 0) + spacing - time.monotonic()))
            LAST[host] = time.monotonic()
            try:
                r = requests.get(
                    url, timeout=75, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=False
                )
            except requests.RequestException:
                if i == 3:
                    raise
                time.sleep(2**i)
                continue
            if r.status_code == 429:
                time.sleep(int(r.headers.get("Retry-After", 60)))
            elif r.status_code < 500:
                break
            else:
                time.sleep(2**i)
        if r.status_code != 200 and not (absent and r.status_code in {403, 404}):
            raise ValueError(f"{name} HTTP {r.status_code}")
        raw = r.content if r.status_code == 200 else b""
        meta = dict(
            file=name,
            url=url,
            sha256=sha(raw),
            bytes=len(raw),
            utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            status=r.status_code,
        )
        temp = path.with_name(path.name + ".new")
        temp.write_bytes(raw)
        temp.replace(path)
        receipt.write_text(json.dumps(meta))
    LEDGER[url] = meta
    if meta["status"] != 200 and not absent:
        raise ValueError(name)
    return raw


def c28_sources():
    book = blob(C28, "research/c28/factor_sources.csv").decode()
    return {r["file"]: r["url"] for r in csv.DictReader(io.StringIO(book))}


def index_files():
    mirror = c28_sources()
    wanted = (
        "bis/x2409.xlsx bis/x2412.xlsx n225vi.csv n225factsheet.pdf "
        "vkospi.csv vkospi_check.csv vhsi.csv asia_status.json tw_official.csv "
        "tw_official_notes.txt vixtwn.csv vixtwn_source.txt tw_replica.csv tw_replica_notes.txt VIX.csv VXN.csv cb_2003-09-22.html"
    ).split()
    urls = {k: mirror[k] for k in wanted}
    urls.update(
        {
            "K200.csv": RAW
            + "thebigone9414/stock/f8c82a313bd2f9e9202eaecc5bff8067cc2f71bb/engine_v3/k200.csv",
            "K200_KRX.csv": RAW
            + "PJH-02/Future_Trading/ea2507445427647e947a1565568207c7b115310a/woohyun/data/"
            + quote("KRX_KOSPI200_주가_2010_2026.csv"),
            "K200_check.csv": RAW
            + "ailever/openapi/8f7df95748000770ae006c382147ecaed56c8208/forecast/stock/krx/KS200.csv",
            "KRX.csv": RAW
            + "Green-grape/RegimeDecisionTest/498fcfe78f77f6b4a3aedc7b95116eb451383cb6/raw_data/VKOSPIData.csv",
            "tw.csv": RAW
            + "wenchiehlee-money/VIX/af2c9b7704e1936fd0bf09cb234499142a82dfd8/taiwan_vix_historical.csv",
            "tw_reader.txt": RAW
            + "wenchiehlee-money/VIX/af2c9b7704e1936fd0bf09cb234499142a82dfd8/collect_vix_data.py",
            "sse.csv": RAW + "A-cyan/iVIX/24bfd756ae27f909de3c9e29a0afd11c22183cbe/iVIX/ivixx.csv",
            "sse_notes.md": RAW + "A-cyan/iVIX/24bfd756ae27f909de3c9e29a0afd11c22183cbe/README.md",
            "v2tx.json": RAW
            + "konmetz111/economic-dashboard/506f740453905a0fe905ef20ac6bcaff7c29e0b5/data/series/vstoxx.json",
            "v2tx_check.csv": RAW
            + "Ethan964/shocks/dfad024703c318d5b740b902628c27c7173e18c0/notebooks/h_v2tx.csv",
            "SSE_stop.md": RAW
            + "Zuixi/stock-bot/39d06426df72ff553276a8f40ed7da3c0b7cf8d0/docs/design/data-source.md",
            "SSE_pub.csv": RAW + "nkuguanrui/ivx/0c8f575767c970358283959be922a81eea50ae1d/true_ivx.csv",
            "SSE_pub.md": RAW + "nkuguanrui/ivx/0c8f575767c970358283959be922a81eea50ae1d/README.md",
            "qvix.csv": RAW
            + "huxiaopingseu/Taming-Long-Memory-and-Jump-Overshoot/45642a4cd9ae06597f05de07d0a7a06c64db58b6/data/50etf_qvix.csv",
            "qvix_check.csv": RAW
            + "fatduck007/a-share-vix/e1bcc836e60f9dc7d5605d2f7797dcdead7f8c77/data/qvix_history.csv",
            "qvix_method.md": RAW
            + "fatduck007/a-share-vix/e1bcc836e60f9dc7d5605d2f7797dcdead7f8c77/README.md",
            "v2x_curve.csv": RAW
            + "pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/V2X.csv",
            "in_budgets.csv": RAW
            + "akshitaaa11/arth-drishti/0f8daadb3bbefbe4516937b499aa7aaff180cacc/config/budget_events.csv",
            "in_events.ipynb": RAW
            + "JATINDHURVE/nifty-volatility-forecast/7f14dc9b1966c0d807d02125558f0f3c4d3d2ec8/notebooks/01_data_and_volatility_forecast.ipynb",
            "FVS.csv": RAW
            + "romanlykhnenko/valuation_volatility_derivatives/0ea6f8ecaef31200c86c49f6d3eaf54a72d36569/Data/vstoxx_futures.csv",
            "vx_rules.pdf": CFE + "resources/regulation/rule_book/cfe-rule-book.pdf",
            "vx_rescale.pdf": CFE + "resources/regulation/circulars/general/CFE-IC-2007-003.pdf",
            "n225.html": "https://indexes.nikkei.co.jp/en/nkave/index/profile?idx=nk225vi",
        }
    )
    return {name: get(name, url) for name, url in urls.items()}


def cash_yahoo(ticker):
    """Use the C13 shared Yahoo reader, preserving the actual compressed response hash."""
    import gzip
    from types import SimpleNamespace

    from research.c13.prices import yahoo

    ctx = SimpleNamespace(cache=WORK / "c13", as_of=CUT, missing=set())
    f = yahoo(ctx, ticker, volume=True)
    if f.empty:
        raise ValueError(ctx.missing)
    name = quote(ticker, safe="") + "-1d.json.gz"
    path = ctx.cache / "yahoo" / CUT / name
    body = gzip.decompress(path.read_bytes())
    doc = json.loads(body)["chart"]["result"][0]
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + quote(ticker, safe="")
        + "?interval=1d&period1=946684800&period2="
        + str(int(pd.Timestamp(CUT, tz="UTC").timestamp()) + 86400)
    )
    LEDGER[url] = dict(
        file=name,
        url=url,
        bytes=len(body),
        sha256=sha(body),
        status=200,
        utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
    )
    return f, doc


def vx_expiries(start=2004, end=2027):
    """CFE rule 1202(b). Good Friday or a Wednesday holiday advances the expiry."""
    us = xc.get_calendar("XNYS", start=f"{start}-01-01", end=f"{end + 1}-02-28")
    for y in range(start, end + 1):
        for m in range(1, 13):
            if (y, m) < (2004, 5) or (y, m) > (2027, 2):
                continue
            nxt = date(y + int(m == 12), m % 12 + 1, 1)
            fri = nxt + timedelta(days=14 + (calendar.FRIDAY - nxt.weekday()) % 7)
            wed = fri - timedelta(days=30)
            if not us.is_session(wed) or not us.is_session(fri):
                wed = (
                    us.previous_session(wed)
                    if us.is_session(wed)
                    else us.date_to_session(wed, direction="previous")
                )
                wed = wed.date()
            yield wed


def vx_files():
    for exp in vx_expiries():
        key = exp.isoformat()
        code = CODES[exp.month - 1] + key[2:4]
        new = CFE + f"data/us/futures/market_statistics/historical_data/VX/VX_{key}.csv"
        old = CFE + f"resources/futures/archive/volume-and-price/CFE_{code}_VX.csv"
        url = old if exp.year < 2013 else new
        data = get("vx/" + key + ".csv", url, absent=True)
        if exp.year == 2013:
            early = get("vx/" + key + "_old.csv", old, absent=True)
            if early:
                yield exp, early, "archive"
        if data:
            yield exp, data, "archive" if exp.year < 2013 else "daily"


def capture():
    if sha(blob(MAIN, TASK)) != TASK_HASH:
        raise ValueError("Unexpected task")
    index_files()
    for ticker in ("^AXVI", "^HSIL", "^INDIAVIX", "^NSEI", "510050.SS", "^VIX", "^VXN"):
        cash_yahoo(ticker)
    print("Captured volatility archives", flush=True)
    for d, raw, kind in vx_files():
        print(d, len(raw), kind, flush=True)


if __name__ == "__main__":
    capture()
