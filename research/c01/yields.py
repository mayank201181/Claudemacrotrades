"""C01 rates. Keep Cboe Treasury yields separate from the official closing panels.

Run as a single-purpose process so the Hybrid transport override stays local.
Only the files under --root/raw are needed to rebuild with --mode replay.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hybrid import official_yields, transport
from technicals import data, feeds

START = pd.Timestamp("2000-01-01")
NOW = pd.Timestamp("2026-12-14T14:50:24Z")
ASSETS = ("US2Y", "US10Y", "DE10Y", "JP10Y", "UK10Y", "AU10Y")
FIXINGS = {
    "US2Y": "US Treasury 2Y par curve, indicative bid around 15:30 New York, usually posted by 18:00",
    "JP10Y": "MOF 10Y JGB 15:00 Tokyo, published next business day around 09:30",
    "AU10Y": "RBA F2 FCMYGBAG10D closing assessment, Friday 14:00 Sydney through two business days earlier",
    "UK10Y": "BoE IUDMNPY nominal 10Y par yield, curve publication target next business day by noon London",
}
PERMITTED = {
    "home.treasury.gov",
    "www.mof.go.jp",
    "www.rba.gov.au",
    "www.bankofengland.co.uk",
}


class Archive:
    """Map Hybrid's official URLs to immutable response bytes and receipts."""

    def __init__(self, root, mode):
        self.root, self.mode = root, mode
        self.seen = {}
        self.errors = []

    def request(self, url, *, timeout=30, **kwargs):
        host = urlsplit(url).hostname
        if host not in PERMITTED:
            raise AssertionError(f"Unexpected sovereign endpoint {host}")
        key = sha256(url.encode()).hexdigest()
        raw = self.root / "raw" / "fixings" / key
        meta = raw.with_suffix(".json")
        if self.mode == "fetch" and not raw.exists():
            raw.parent.mkdir(exist_ok=True, parents=True)
            r = requests.get(
                url, headers={"User-Agent": transport.UA}, timeout=timeout, allow_redirects=False
            )
            if r.status_code != 200:
                raise RuntimeError(f"Unexpected status {r.status_code} from {host}")
            if r.content.lstrip().lower().startswith((b"<!doctype", b"<html")):
                raise RuntimeError(f"HTML reply from {host}")
            raw.write_bytes(r.content)
            receipt = {
                "path": str(raw.relative_to(self.root)),
                "sha256": sha256(r.content).hexdigest(),
                "url": url,
                "fetched_utc": datetime.now(timezone.utc).isoformat(),
            }
            meta.write_text(json.dumps(receipt, sort_keys=True) + "\n")
        receipt = json.loads(meta.read_text())
        body = raw.read_bytes()
        if (
            receipt["url"] != url
            or receipt["sha256"] != sha256(body).hexdigest()
            or receipt["path"] != str(raw.relative_to(self.root))
        ):
            raise AssertionError(f"Source receipt mismatch on {url}")
        self.seen[url] = receipt
        return body

    def get(self, url, **kwargs):
        # Official adapters can swallow errors on optional history. Make any missing
        # source or bad digest fatal on replay, even when an adapter has a fallback.
        try:
            return self.request(url, **kwargs)
        except Exception as exc:
            self.errors.append((url, type(exc).__name__))
            raise

    def official(self, asset):
        last = data.clock(asset, NOW)[0].date()
        with patch.object(transport, "get_bytes", self.get):
            obs, metadata = official_yields.observed(asset, START.date(), last)
        if self.errors:
            raise RuntimeError(f"Incomplete official archive {self.errors}")
        if not obs:
            raise ValueError(f"Missing observations for {asset}")
        series = pd.Series(obs, name="close", dtype=float).mul(100)
        series.index = pd.to_datetime(series.index)
        series = series.loc[np.isfinite(series) & (series.index.weekday < 5)].sort_index()
        if series.index.has_duplicates:
            raise ValueError(f"Duplicate official dates in {asset}")
        return series.rename_axis("date"), metadata

    def tnx(self, log):
        # Scope the added Yahoo ticker to this process, leaving A49 untouched.
        symbol = "US10Y"
        folder = self.root / "raw" / "yahoo_day" / symbol
        with patch.dict(feeds.YAHOO, {symbol: "^TNX"}):
            if self.mode == "fetch":
                feeds.fetch_yahoo(symbol, self.root, NOW, "backfill", hourly=False)
            (raw,) = folder.glob("*.json.gz")
            stem = raw.with_suffix("")
            url = stem.with_suffix(".url").read_text().strip()
            fetched = int(stem.with_suffix(".fetched").read_text().strip())
            meta = stem.with_suffix(".receipt")
            receipt = {
                "path": str(raw.relative_to(self.root)),
                "sha256": sha256(raw.read_bytes()).hexdigest(),
                "url": url,
                "fetched_utc": datetime.fromtimestamp(fetched, timezone.utc).isoformat(),
            }
            if self.mode == "fetch" and not meta.exists():
                meta.write_text(json.dumps(receipt, sort_keys=True) + "\n")
            if receipt != json.loads(meta.read_text()):
                raise ValueError("Cboe source receipt mismatch")
            self.seen[url] = receipt
            frame, zone = feeds.yahoo_frame(symbol, self.root, hourly=False)
        if zone != "America/Chicago":
            raise ValueError("Unexpected Cboe quote timezone")
        target = data.clock(symbol, NOW)[0]
        bars = data.clean(frame.loc[START:target].mul(100), symbol, log)
        # Verify scale against the separately published cash curve. The two
        # timestamps and ten-year instruments differ, so exact equality is wrong.
        par, _ = self.official("US10Y")
        diffs = (bars.close - par).abs().dropna()
        in_sample = diffs.loc[:"2014-12-31"]
        if in_sample.empty or in_sample.median() > 10:
            raise ValueError("US10Y identity or yield scale failed the official check")
        # A quality flag must not retroactively select trading dates.
        data.record(log, symbol, diffs.index[diffs.gt(25)], "flag", "close_vs_par_gt_25bp")
        return bars


def main(root: Path, mode: str, out: Path | None = None):
    out = out or root
    (out / "bars").mkdir(exist_ok=True, parents=True)
    archive = Archive(root, mode)
    log = []
    rows = []
    prior = pd.read_csv(Path(__file__).resolve().parents[2] / "technicals" / "coverage.csv")
    prior = prior.set_index("asset")
    inv = feeds.assets()
    for asset in ASSETS:
        expected = data.clock(asset, NOW)[0]
        reason = [
            "Investing.com source_blocked (not queried)",
            "Stooq upstream timeout in source checks",
        ]
        source = ""
        bars = pd.DataFrame(columns=feeds.OHLC, index=pd.DatetimeIndex([], name="date"))
        if asset == "US10Y":
            bars = archive.tnx(log)
            source = "Yahoo Finance Cboe ^TNX 10-year Treasury yield index, unadjusted OHLC"
            kind = "ohlc"
        elif asset in FIXINGS:
            close, meta = archive.official(asset)
            bars = close.to_frame().reindex(columns=feeds.OHLC)
            source = FIXINGS[asset]
            if asset == "UK10Y" and meta.get("observation_sources"):
                source += " with BoE spot-implied 10Y par extension after IUDMNPY"
            reason.append("current states only, no observed open or range")
            kind = "close-only"
        else:
            if asset != "DE10Y":
                raise ValueError("Missing rate adapter " + asset)
            kind = "unavailable"
            reason.append("no verified daily Bund close, Bundesbank noon reference excluded by A49")
        n = len(bars)
        if n:
            if bars.index[0] < START or bars.index[-1] > expected:
                raise AssertionError("Sovereign observation outside requested window")
            if bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
                raise AssertionError("Sovereign dates out of order")
            if kind == "ohlc" and not np.isfinite(bars).all().all():
                raise AssertionError("Missing native OHLC")
            if kind == "close-only" and bars[["open", "high", "low"]].notna().any().any():
                raise AssertionError("Range found on closing fixing")
            data.atomic_csv(bars, out / "bars" / f"{asset}.csv", index=True)
        gap = (expected - bars.index[-1]).days if n else None
        if gap:
            reason.append(f"stale by {gap} calendar days vs last expected weekday close")
        first = str(bars.index[0].date()) if n else ""
        last = str(bars.index[-1].date()) if n else ""
        category, name = inv[asset]
        row = {
            "asset": asset,
            "asset_class": category,
            "name": name,
            "source": source,
            "first": first,
            "last": last,
            "rows": n,
            "status": ("stale" if gap else "fresh") if n else "unavailable",
            "reason": " | ".join(reason),
            "expected": str(expected.date()),
            "instrument_type": "yield",
            "unit": "bp",
            "bar_type": kind,
            "state_first": first,
            "state_last": last,
            "state_rows": n,
            "a49_first": prior.at[asset, "first"],
            "a49_bar_type": prior.at[asset, "bar_type"],
        }
        rows.append(row)
    coverage = pd.DataFrame(rows)
    data.atomic_csv(coverage, out / "coverage.csv")
    data.atomic_csv(
        pd.DataFrame(log, columns=["asset", "date", "action", "reason"]), out / "cleaning_log.csv"
    )
    data.atomic_csv(pd.DataFrame(archive.seen.values()).sort_values("path"), out / "sources.csv")
    print(coverage[["asset", "bar_type", "rows", "first", "last", "status"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--mode", choices=["fetch", "replay"], required=True)
    parser.add_argument("--out", type=Path)
    main(**vars(parser.parse_args()))
