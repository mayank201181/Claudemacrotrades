"""Audit only the price inputs. No signal or forward return is evaluated here."""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.c01 import yields


def audit(root):
    paths = [
        *sorted((root / "bars").glob("*.csv")),
        root / "coverage.csv",
        root / "cleaning_log.csv",
        root / "sources.csv",
    ]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        clean = Path(tmp)
        shutil.copytree(root / "raw", clean / "raw")
        with patch("socket.socket.connect", side_effect=AssertionError("HTTP during replay")):
            yields.main(clean, "replay")
            for a in paths:
                b = clean / a.relative_to(root)
                if a.read_bytes() != b.read_bytes():
                    raise ValueError(f"Failed raw replay for {a.name}")
            digest = sha256(b"".join(a.read_bytes() for a in paths)).hexdigest()
            print(f"{len(paths)} outputs match exactly, aggregate SHA256 {digest}")
            ledger = pd.read_csv(clean / "sources.csv")
            for row in ledger.itertuples():
                if sha256((clean / row.path).read_bytes()).hexdigest() != row.sha256:
                    raise ValueError(f"Failed raw checksum for {row.path}")
            (receipt,) = [r for r in ledger.itertuples() if "yahoo" in r.path]
            source = clean / receipt.path
            meta = json.loads(gzip.decompress(source.read_bytes()))["chart"]["result"][0]["meta"]
            if meta["instrumentType"] != "INDEX" or meta["symbol"] != "^TNX" or meta["isCMEFuture"]:
                raise AssertionError("Wrong instrument or a futures quote")
            print(
                "Native ^TNX trading window in New York local time",
                {
                    key: pd.Timestamp(meta["currentTradingPeriod"]["regular"][key], unit="s", tz="UTC")
                    .tz_convert("America/New_York")
                    .strftime("%H:%M")
                    for key in ("start", "end")
                },
            )
            frame = pd.read_csv(clean / "bars" / "US10Y.csv", index_col="date", parse_dates=True)
            wick = (frame.high > frame[["open", "close"]].max(axis=1)) | (
                frame.low < frame[["open", "close"]].min(axis=1)
            )
            print(
                "Annual minimum fraction with an observed wick",
                wick.groupby(frame.index.year).mean().min(),
            )
            par = yields.Archive(clean, "replay").official("US10Y")[0]
            dev = (frame.close - par).abs().dropna()
            print(
                "Absolute gap to Treasury par yield in bp",
                len(dev),
                dev.quantile([0.5, 0.95, 1]).to_dict(),
            )
            print("Cleaning actions", dict(Counter(pd.read_csv(clean / "cleaning_log.csv").reason)))
            source.write_bytes(source.read_bytes() + b"X")
            try:
                yields.Archive(clean, "replay").tnx([])
            except ValueError as exc:
                if "receipt mismatch" not in str(exc):
                    raise
                print("Changed raw byte rejected")
            else:
                raise AssertionError("Accepted a corrupted price source")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    audit(parser.parse_args().root)
