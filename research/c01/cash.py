"""Exchange index and front contract bars. VIX and DXY are conditioning inputs only."""
from __future__ import annotations

from pathlib import Path
from hashlib import sha256
import argparse
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from technicals import data, feeds

START = pd.Timestamp("2000-01-01")
NOW = pd.Timestamp("2026-12-14T14:50:24Z")
INDICES = "SPX NDX SX5E DAX N225 HSI KOSPI ASX200".split()
COMMODITIES = "WTI COPPER GOLD_FUT".split()
MARKETS = ["DXY", "VIX"]
SYMBOLS = INDICES + COMMODITIES + MARKETS


def exchange(root, symbol, mode, log):
    expected = data.clock(symbol, NOW)[0]
    source = "Yahoo Finance " + feeds.yahoo_ticker(symbol) + " exchange OHLC"
    row = dict(asset=symbol, first="", last="", rows=0, status="unavailable",
               source=source, reason="", expected=str(expected.date()), bar_type="ohlc")
    try:
        if mode == "fetch":
            feeds.fetch_yahoo(symbol, root, NOW, "backfill", False)
        frame, _ = feeds.yahoo_frame(symbol, root, False)
        bars = data.clean(frame.loc[START:expected], symbol, log)
        if bars.empty:
            raise ValueError("no eligible bars")
        bars.to_csv(root / "bars" / (symbol + ".csv"))
        row.update(first=str(bars.index.min().date()), last=str(bars.index.max().date()),
                   rows=len(bars), status="fresh" if bars.index[-1] == expected else "stale")
        if row["status"] == "stale":
            row["reason"] = f"lag {(expected - bars.index[-1]).days} calendar days vs expected"
    except Exception as exc:
        row["reason"] = str(exc)
    print(row, flush=True)
    return row


def main(root, mode):
    (root / "bars").mkdir(exist_ok=True, parents=True)
    log = []
    rows = [exchange(root, symbol, mode, log) for symbol in SYMBOLS]
    pd.DataFrame(rows).to_csv(root / "coverage.csv", index=False)
    pd.DataFrame(log, columns=["asset", "date", "action", "reason"]).to_csv(
        root / "cleaning_log.csv", index=False)
    files = []
    for f in sorted((root / "raw").rglob("*.gz")):
        url = f.with_suffix("").with_suffix(".url").read_text().strip()
        files.append(dict(path=f.relative_to(root), sha256=sha256(f.read_bytes()).hexdigest(), url=url))
    pd.DataFrame(files, columns=["path","sha256","url"]).to_csv(root / "sources.csv", index=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--mode", choices=["fetch", "replay"], required=True)
    main(**vars(p.parse_args()))
