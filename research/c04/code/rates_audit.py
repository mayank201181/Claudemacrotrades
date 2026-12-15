"""Source and clock tests. No outcome logic or network on replay."""
from __future__ import annotations
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import html
import json
import re
import unicodedata

import pandas as pd
import numpy as np

import rates_source as rates


def _official(root, key, codec="utf-8"):
    path = root / "probe" / key
    item = json.loads(path.with_suffix(".json").read_text())
    body = path.read_bytes()
    assert item["status"] == 200 and item["sha256"] == sha256(body).hexdigest()
    text = html.unescape(re.sub("<.*?>", " ", body.decode(codec)))
    return " ".join(unicodedata.normalize("NFKC", text).split())


def clock_evidence(raw):
    """Check fixed dates against the archived official announcements."""
    launch = _official(raw, "p220226")
    change = _official(raw, "p230729", "cp932")
    def date(t, field):
        # Era calendar conversion. These notices all use the Heisei era.
        year = 1988 + int(re.search(r"平成(\d+)年", t).group(1))
        month, day = re.search(field, t).groups()
        return pd.Timestamp(year, int(month), int(day))
    assert date(launch, r"本年(\d+)月(\d+)日") == rates.JP_LAUNCH
    assert date(change, r"(\d+)月(\d+)日以降は午前") == rates.JP_NEW_TIME
    assert "翌営業日午前11時" in launch and "午前9時30分" in change
    assert "データを追加" in _official(raw, "p220623")
    uk = _official(raw, "uk_methods")
    vintage = re.search("described in an article in the November ([0-9]{4})", uk)
    assert int(vintage[1]) + 1 == rates.UK_START.year and "all data have been re-estimated" in uk
    policy = _official(raw, "uk_qa")
    assert "noon on the following business day" in policy
    assert "Friday 18 December" in policy and "4 January 2027" in policy
    assert "Fridays, for daily yields up to 2 business days earlier 2.00 pm" in _official(raw, "au_schedule")
    assert "3:30 PM" in _official(raw, "us_schedule")
    print("Official launch dates, clocks and backfill notices verified")


def audit(raw, target, cutoff, evidence=False):
    if evidence:
        clock_evidence(raw)
    sources = pd.read_csv(target / "sources_rates.csv")
    for r in sources.itertuples():
        assert sha256((raw / r.path).read_bytes()).hexdigest() == r.sha256
    table = pd.read_csv(target / "coverage_rates.csv").set_index("asset")
    assert table.index.is_unique and set(table.index) == set(rates.NAMES)
    prices = {}
    for name, row in table.iterrows():
        bars = pd.read_csv(target / "bars" / f"{name}.csv", float_precision="round_trip",
                           parse_dates=["date", "cut_utc", "available_utc"], index_col="date")
        assert len(bars) == row.n
        if name.startswith("DE"):
            assert bars.empty
            continue
        assert bars.index.is_unique and bars.index.is_monotonic_increasing and bars.index.weekday.max() < 5
        assert bars.available_utc.is_monotonic_increasing and bars.cut_utc.is_monotonic_increasing
        assert (bars.cut_utc <= bars.available_utc).all() and (bars.available_utc <= cutoff).all()
        assert np.isfinite(bars.close).all()
        if name == "US10Y":
            assert bars[["open", "high", "low"]].notna().all().all()
            assert (bars.high > bars.low).all() and (bars.high >= bars[["open","close"]].max(axis=1)).all()
            assert (bars.low <= bars[["open","close"]].min(axis=1)).all()
            wick = (bars.high > bars[["open","close"]].max(axis=1)) | (bars.low < bars[["open","close"]].min(axis=1))
            assert wick.groupby(bars.index.year).mean().min() > 0.5
            print(f"Cboe direct yield OHLC, {len(bars):,} sessions, {wick.sum():,} genuine wicks")
        else:
            assert bars[["open", "high", "low"]].isna().all().all()
        local = bars.available_utc.dt.tz_convert(rates.ZONE[name[:2]]).dt.tz_localize(None)
        if name[:2] in ("JP", "UK", "AU"):
            assert (local.dt.normalize() > bars.index).all()
        if name.startswith("JP"):
            assert bars.index[0] >= rates.JP_LAUNCH
            assert (local[local < rates.JP_NEW_TIME].dt.hour == 11).all()
            assert (local[local >= rates.JP_NEW_TIME].dt.hour == 10).all()
        if name == "AU10Y":
            assert ((local.dt.normalize() - bars.index).dt.days >= 2).all()
        prices[name] = bars.close
    assert (prices["US10Y_PAR"] - prices["US2Y"]).dropna().equals(prices["US2Y10Y"])
    print("All quote and availability checks passed. Slope uses simultaneous official observations.")
    with TemporaryDirectory(dir=raw.parent) as tmp:
        twin = Path(tmp)
        with patch("socket.socket.connect", side_effect=AssertionError("HTTP during replay")):
            rates.build(raw, twin, cutoff, fetch=False)
        files = sorted(p.relative_to(twin) for p in twin.rglob("*.csv"))
        for p in files:
            assert (twin / p).read_bytes() == (target / p).read_bytes(), p
        checksum = sha256(b"".join((twin / p).read_bytes() for p in files)).hexdigest()
        print(f"Independent offline rebuild matched {len(files)} files, SHA256 {checksum}")
        # Redirect one raw path to an isolated malformed response. Never mutate the archive.
        bad = rates.Archive(twin / cutoff.strftime("%Y%m%dT%H%M%SZ"), "replay")
        src = sources.iloc[0]
        destination = twin / src.path
        destination.parent.mkdir(exist_ok=True, parents=True)
        destination.write_bytes((raw / src.path).read_bytes() + b"!")
        destination.with_suffix(".json").write_bytes((raw / src.path).with_suffix(".json").read_bytes())
        try:
            bad.get(src.url)
        except ValueError as e:
            assert "digest mismatch" in str(e)
            print("Rejected altered response")
        else:
            raise AssertionError("Accepted corrupt sovereign response")


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--evidence", action="store_true")
    audit(**vars(p.parse_args()))
