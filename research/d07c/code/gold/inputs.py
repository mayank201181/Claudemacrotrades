"""D07/D07b materialization and additional allowlisted archives for the gold study."""
from __future__ import annotations

from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
from unittest.mock import patch
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

import common
import inputs_d07
import markets
import t11
from i03 import market_gold
from sources import CACHE, END, WORK

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "gold"
RAW = WORK / "gold"
FREEZE = "b6672fcad83aebd16b143b13898cedf0f615f4107d12bdc0c5de317d41370334"
SUPPLEMENT = "c98b7d9edf02a55299bac88f1b02046b8cd774c6345fed7979c757aa936afa89"
PREV = inputs_d07.ROOT / "i03"


def save(frame, name):
    """Use fixed gzip metadata so repeat runs compare byte for byte."""
    output = OUT / name
    options = {"method": "gzip", "mtime": 0, "compresslevel": 9} if name.endswith(".gz") else None
    frame.to_csv(output, index=False, lineterminator="\n", float_format="%.15g",
                 date_format="%Y-%m-%d", compression=options)


def digest(series):
    normalized = series.rename_axis("date").rename("value").to_csv(float_format="%.12g")
    return sha256(normalized.encode()).hexdigest()


def acquire():
    """Read only successful receipts. Never follow redirects or run downloaded headers."""
    assert sha256((OUT / "definitions.md").read_bytes()).hexdigest() == FREEZE
    assert sha256((OUT / "long_survey.md").read_bytes()).hexdigest() == SUPPLEMENT
    assert not RAW.is_relative_to(ROOT.parents[1]) and Path(os.environ["D07_WORK"]).resolve() == WORK
    RAW.mkdir(parents=True, exist_ok=True)
    sources = pd.read_csv(OUT / "sources.csv")
    assert sources.file.is_unique
    for rec in sources[sources.status.eq(200)].itertuples():
        url = urlsplit(rec.url)
        assert url.scheme == "https" and url.hostname in {"raw.githubusercontent.com", "query1.finance.yahoo.com"}
        assert Path(rec.file).name == rec.file
        target = RAW / rec.file
        if not target.exists():
            response = requests.get(rec.url, timeout=150, allow_redirects=False,
                                    headers={"User-Agent": "D07c-public-research/1.0"})
            if response.status_code != 200:
                raise RuntimeError(f"{rec.file}, HTTP {response.status_code}")
            target.write_bytes(response.content)
        # Yahoo can change metadata. Check the normalized panel instead of its metadata.
        if url.hostname == "raw.githubusercontent.com":
            assert sha256(target.read_bytes()).hexdigest() == rec.sha256, rec.file
    # The pin for this shared H.10 zip is checked by the common reconstruction.
    shutil.copyfile(CACHE / "h10.zip", RAW / "h10.zip")
    market_gold.RAW = RAW
    assert np.isclose(market_gold.round_trip(), 0.2414)


def silver_cost():
    config = pd.read_csv(RAW / "config", index_col="Instrument").loc["SILVER"]
    spread = pd.read_csv(RAW / "spreads", index_col="Instrument").at["SILVER", "SpreadCost"]
    assert (config.Currency, config.Pointsize, config.PerBlock, spread) == ("USD", 1000, 1.27, .004)
    return 4 * (spread + config.PerBlock / config.Pointsize)


def daily(filename, ticker):
    obj, = json.loads((RAW / filename).read_text())["chart"]["result"]
    assert obj["meta"]["symbol"] == ticker
    stamp = pd.to_datetime(obj["timestamp"], unit="s", utc=True)
    local = stamp.tz_convert(obj["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    close = pd.Series(obj["indicators"]["quote"][0]["close"], index=local).dropna().loc[:END]
    assert close.index.is_unique and close.index.is_monotonic_increasing and close.index[-1] == END
    assert (close > 0).all() and np.isfinite(close).all()
    return close.rename(ticker)


def audusd():
    with ExitStack() as stack:
        stack.enter_context(patch.object(markets, "CACHE", RAW))
        stack.enter_context(patch.object(markets.early_fx, "CACHE", RAW))
        result = markets.fx_price("AUDUSD", [])[0]
    ref = pd.read_csv(BytesIO(inputs_d07.d07("market_coverage.csv")), index_col="asset")
    assert digest(result) == ref.at["AUDUSD", "sha256"]
    return result


def load():
    acquire()
    panels = {k: common.price(k) for k in ["Gold", "US10R", "US10Y", "EURUSD", "USDJPY"]}
    hashes = pd.read_csv(inputs_d07.ROOT / "code" / "panels.csv", index_col=0)
    for key, values in panels.items():
        source = WORK / "prices" / f"{key}.csv"
        assert sha256(source.read_bytes()).hexdigest() == hashes.at[key, "sha256"]
        assert values.index.is_unique and values.index.is_monotonic_increasing
    with patch.object(t11, "RAW", RAW):
        _, spot, chain = t11.controls(sorted(RAW.glob("OANDA_XAUUSD*.parquet")), panels["Gold"])
    panels.update({"AUDUSD": audusd(), "LondonPM": market_gold.london_pm(), "XAUUSD": spot,
                   "SI": daily("silver.json", "SI=F"), "PHLX": daily("xau_miner.json", "^XAU"),
                   "GVZ": daily("gvz_y.json", "^GVZ")})
    stamp = pd.DataFrame([dict(panel=key, start=x.index[0], end=x.index[-1], n=len(x), sha256=digest(x))
                          for key, x in panels.items()])
    path = OUT / "panels.csv"
    if path.exists():
        expected = pd.read_csv(path, parse_dates=["start", "end"])
        pd.testing.assert_frame_equal(expected, stamp)
    else:
        save(stamp, "panels.csv")
    return panels, chain


if __name__ == "__main__":
    series, contracts = load()
    print((OUT / "panels.csv").read_text())
