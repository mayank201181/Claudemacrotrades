"""Public data replay. Only scratch is populated until export_audit().

Use pinned C33 readers. Their parent directories for Git and public audits
are separate. No C33 event returns, ranks or simulated results are loaded.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote

import pandas as pd

from config import (ASOF, AUDIT, CACHE, CLASS, FILES, FOCUS, MARKET, MINUTES, PINS, REPO,
                    SOURCES, WEB, csv, git, read, source, verify_task)

READERS = CACHE / "readers/research/c33"
SYMBOL = {"SPX": "^GSPC", "NDX": "^NDX", "US5Y": "^FVX", "US10Y": "^TNX", "GOLD": "GC=F",
          **{m: m + "=X" for m in FOCUS if CLASS[m] == "FX"}}
OTHER = {
    "ff.csv": "https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv",
    "H15.zip": "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip",
    "ZQ=F.json": "https://query1.finance.yahoo.com/v8/finance/chart/ZQ=F?interval=1d&period1=915148800&period2=1798243200",
    "ZQZ26.CBT.json": "https://query1.finance.yahoo.com/v8/finance/chart/ZQZ26.CBT?interval=1d&period1=915148800&period2=1798243200",
    "ZQF27.CBT.json": "https://query1.finance.yahoo.com/v8/finance/chart/ZQF27.CBT?interval=1d&period1=915148800&period2=1798243200",
}
for m, symbol in SYMBOL.items():
    for step, query in [(5, "interval=5m&period1=1793318400&period2=1798156800"), (60, "interval=1h&range=729d")]:
        OTHER[f"{m}_{step}.json"] = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol, safe="") + "?" + query


def stage():
    verify_task()
    READERS.mkdir(parents=True, exist_ok=True)
    os.environ["C33_WORK"] = str(MARKET)
    for script in ("acquire", "intraday_inputs", "more_inputs"):
        (READERS / (script + ".py")).write_bytes(git("c33", script + ".py"))
    sys.path[:0] = [str(READERS), str(REPO)]
    import acquire
    acquire.ROOT = REPO
    assert acquire.WORK == MARKET and acquire.DATA == AUDIT
    assert (acquire.C18, acquire.C23, acquire.C24) == tuple(PINS[n] for n in ("c18", "c23", "c24"))
    return acquire


def prefetch():
    """Warm caches only. No event sorting, daily returns, estimates or tests."""
    a = stage()
    a.prefetch()
    io, options = a.stage()
    import intraday_inputs as intr
    import options_cot
    assert intr.C21 == PINS["c21"]
    SOURCES.mkdir(exist_ok=True)
    pins = intr.pin_map()
    expected = read("c33", "sources/intraday_sources.csv").set_index("url").sha256
    urls = {m + ".zip": f"https://codeload.github.com/bunqii/OANDA_{m}_{m}/zip/{pins[m]}" for m in MINUTES}
    urls["SPX_1min.csv"] = next(u for u in expected.index if u.endswith("SPX_1min.csv"))

    def download(key):
        intr.retrieve(key, urls[key], expected[urls[key]])

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(download, urls))
    # CFTC archive, including the C23 and C24 notice and release clocks.
    cot = options.Inputs()
    for row in read("c33", "sources/options_receipts.csv").itertuples():
        if row.url.startswith(options_cot.CFTC):
            cot.get(row.input, row.url, row.use)

    def extra(item):
        key, url = item
        data = io.fetch.get(url, timeout=150)
        if key == "ff.csv":
            assert hashlib.sha256(data).hexdigest() == read("c21", "tables/sources.csv").set_index("file").loc[key, "sha256"]
        (SOURCES / key).write_bytes(data)
        return dict(file=key, **io.fetch.RECEIPTS[url])

    with ThreadPoolExecutor(3) as pool:
        receipts = list(pool.map(extra, OTHER.items()))
    pd.DataFrame(receipts).to_csv(CACHE / "extra_receipts.csv", index=False)


def assemble(offline):
    a = stage()
    a.daily(offline)
    a.cot(offline)
    import more_inputs
    assert more_inputs.C28 == PINS["c28"]
    if offline:
        from unittest.mock import patch
        with patch("requests.sessions.Session.request", side_effect=RuntimeError("missing range archive")):
            more_inputs.auxiliary_cash()
    else:
        more_inputs.auxiliary_cash()
    export_audit()


def export_audit():
    def table(name):
        return pd.read_csv(AUDIT / (name + ".csv"))

    clocks = table("market_clocks")
    specs = read("c33", "markets.csv").set_index("market")
    assert set(specs.index) == set(CLASS)
    cov = table("coverage")
    cov = cov[cov.market.isin(CLASS)].set_index("market")
    cov["class"] = cov.index.map(CLASS)
    cov = cov.join(specs[["floor", "round_trip", "units", "cost_basis", "source_context", "cost_grid"]])
    cov["aux_ohlc_dates"] = [len(set().union(*[set(pd.read_parquet(p).index)
        for p in (MARKET / "auxiliary").glob(m + "*.parquet")])) for m in cov.index]
    cov["ohlc_including_separate_ranges"] = cov.n_ohlc + cov.aux_ohlc_dates
    cov["same_as_C33"] = cov.tape_sha256 == specs.tape_sha256.reindex(cov.index)
    for season in ("january", "july"):
        clocks[season + "_order"] = clocks[season + "_utc"].rank(method="dense").astype(int)
    cov = cov.join(clocks.set_index("market").drop(columns=["zone", "last_age_hours"]))
    cov["stale_calendar_days"] = (ASOF.tz_localize(None).normalize() - pd.to_datetime(cov.last_observation_by_snapshot)).dt.days
    csv(cov.reset_index(), "markets.csv")
    for k in ("roll_days", "roll_checks", "fx_scope", "fx_asof", "fx_clock", "partial_ranges", "market_checks",
              "market_segments", "market_receipts", "options_receipts", "cot_releases",
              "yield_ranges", "range_sources"):
        t = table(k)
        if "market" in t:
            t = t[t.market.isin(CLASS)]
        csv(t, k + ".csv" if k == "roll_days" else "audit/" + k + ".csv")
    receipts = pd.read_csv(CACHE / "extra_receipts.csv").rename(columns={"utc": "retrieved_utc"}).to_dict("records")
    for path in sorted((MARKET / "intraday_raw").glob("*.json")):
        entry = json.loads(path.read_text())
        if hashlib.sha256(path.with_suffix("").read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("intraday response changed")
        receipts.append(dict(file=path.stem, **entry))
    for p, files in FILES.items():
        for f in files:
            receipts.append(dict(file=p + "/" + f, url=WEB + PINS[p] + "/" + source(p, f),
                                 retrieved_utc=datetime.now(timezone.utc).isoformat(),
                                 sha256=hashlib.sha256(git(p, f)).hexdigest()))
    extra = pd.DataFrame(receipts).drop(columns="bytes", errors="ignore")
    csv(extra, "audit/release_and_hour_sources.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["prefetch", "assemble"])
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    if args.action == "prefetch":
        if args.offline:
            ap.error("prefetch requires public access")
        prefetch()
    else:
        assemble(args.offline)
